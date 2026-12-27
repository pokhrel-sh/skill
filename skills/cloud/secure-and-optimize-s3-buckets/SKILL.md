---
name: secure-and-optimize-s3-buckets
description: Lock down Amazon S3 buckets and cut their cost and latency with access controls, encryption, lifecycle rules and key design. Use when auditing public or cross-account access, when storage cost grows without explanation, on 503 Slow Down errors, or when KMS charges from S3 are high. Not for backup vaults; see design-cloud-backup-strategy.
license: MIT
metadata:
  subcategory: aws
  technologies: aws, s3, kms
  stage: operate
  level: mid
  environment: aws
  tools: aws cli, s3 storage lens
  outputs: bucket policy, lifecycle configuration, encryption settings
  related: design-cloud-backup-strategy, debug-aws-access-denied, reduce-cloud-costs-systematically, implement-resumable-file-uploads
  version: '1.0'
  provenance: original
---

# Secure and optimize S3 buckets

End state: public access is impossible by account setting, every bucket has a lifecycle rule that covers versions and failed uploads, and encryption costs match the need.

## Discover

- `aws s3control get-public-access-block --account-id "$ACCT"` for the account, then the same per bucket. An organization-level policy can enforce it for all accounts.
- Compare `BucketSizeBytes` with the sum of current objects. The gap is noncurrent versions and incomplete multipart uploads, neither of which an ordinary listing shows.
- S3 Storage Lens ranks buckets by noncurrent and incomplete-upload bytes without scanning them yourself.

## Workflow

1. **Turn on Block Public Access at account level** and keep Object Ownership at "bucket owner enforced", which disables ACLs. New buckets have both already; old ones often do not.
2. **Write the bucket policy as denies**: deny when `aws:SecureTransport` is false, and deny principals whose `aws:PrincipalOrgID` is not yours, exempting AWS services with `aws:PrincipalIsAWSService`.
3. **Pick encryption by who must be kept out.** SSE-S3 is the default and enough for most data. Use SSE-KMS with a customer-managed key when you need a separate key permission or a decryption audit trail.
4. **With SSE-KMS, enable S3 Bucket Keys** to cut KMS calls. First change any policy that uses the object ARN as encryption context to the bucket ARN, or reads fail. Existing objects keep their old setting until they are copied.
5. **Apply one lifecycle rule everywhere**:

   ```json
   {
     "Rules": [{
       "ID": "hygiene",
       "Status": "Enabled",
       "Filter": {},
       "NoncurrentVersionExpiration": {"NoncurrentDays": 30},
       "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7},
       "Expiration": {"ExpiredObjectDeleteMarker": true}
     }]
   }
   ```

6. **Transition by object size and access pattern.** Objects below 128 KB are not transitioned by default, since the per-object request charge can exceed the saving. Pack small files into archives first. Use Intelligent-Tiering when access is unpredictable.
7. **Spread load over prefixes.** Each partitioned prefix supports at least 3,500 writes and 11,000 reads per second, and splitting happens gradually. Ramp up a bulk job and retry 503 with backoff.

## Pitfalls

- **Versioning without noncurrent expiry stores every deleted file forever.** A `DELETE` only adds a marker.
- **`put-bucket-lifecycle-configuration` replaces the whole configuration.** Fetch the current rules and merge, or you silently drop somebody's retention rule.
- **Presigned URLs die with the credentials that signed them.** One signed by a role session stops working when the session ends, even with a seven-day expiry.
- **403 can mean "not found".** Without `s3:ListBucket`, S3 hides missing keys behind AccessDenied.
- **Cold classes bill a minimum duration** and a retrieval fee. Archiving something you delete next month costs more than leaving it.
- **SSE-C is disabled on new buckets** since April 2026. Re-enable it only for a workload that already depends on it.
- **Deleted bucket names can be claimed by others.** Pin calls with `--expected-bucket-owner`, and keep retired names if clients still refer to them.

## Verify

- From an unauthenticated shell, `curl -sI "https://$BUCKET.s3.amazonaws.com/$KEY"` returns 403.
- IAM Access Analyzer lists no unexpected external access findings for the bucket.
- Two days after the lifecycle change, noncurrent bytes fall in Storage Lens. Rules run daily and asynchronously, so an immediate check proves nothing.
- Read an old and a new object as the application role after an encryption change.

## References

- [Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)
- [S3 Bucket Keys](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html)
- [Lifecycle transition considerations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html)
- [S3 performance design patterns](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html)
