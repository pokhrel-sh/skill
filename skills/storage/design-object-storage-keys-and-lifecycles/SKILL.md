---
name: design-object-storage-keys-and-lifecycles
description: Lay out object keys, versioning and lifecycle rules in S3-style stores so listing, access control, expiry and cost work without rewriting objects. Use when starting a bucket, when lifecycle rules cannot target what you want to expire, when S3 returns 503 Slow Down on one prefix, when storage grows although objects are deleted, or when "renaming a folder" takes hours. Not for bucket security review; see secure-and-optimize-s3-buckets.
license: MIT
metadata:
  subcategory: systems
  technologies: aws s3, gcs, azure blob
  stage: design
  level: mid
  environment: cloud
  tools: aws cli, s3 inventory
  outputs: key schema, lifecycle configuration, versioning policy, cost check
  related: secure-and-optimize-s3-buckets, tier-cold-data-to-cheap-storage, design-multi-tenant-isolation, build-content-addressable-storage, design-data-retention-and-archival
  version: '1.0'
  provenance: original
---

# Design object storage keys and lifecycles

End state: each retention, access and listing question maps to a key prefix, nothing accumulates unseen, and no routine operation requires renaming objects.

## Workflow

1. **List the operations before choosing a layout**: who lists what, what expires together, what one tenant's deletion covers, and which policy applies. There is no rename, only copy and delete for each object, so the prefix order is close to permanent.
2. **Put the retention class first, then the owner, then time or ID:**

   ```text
   tmp/TENANT_ID/2026/03/14/UUID.csv
   originals/TENANT_ID/ASSET_ID/v1/source.tif
   derived/TENANT_ID/ASSET_ID/thumb-400.webp
   ```

   Lifecycle filters match prefixes, tags and sizes, not patterns in the middle of a key. `TENANT_ID/tmp/...` would need one rule per tenant, against a limit of 1,000 rules.
3. **Keep derived data apart from originals.** Derived objects can expire or use cheaper redundancy because they can be rebuilt.
4. **Make keys immutable** with an ID or a content hash instead of overwriting `latest.json`. Where overwriting is intended, use conditional requests: `If-None-Match: *` to create only, `If-Match` with the ETag to replace the version you read.
5. **Write lifecycle rules with the bucket, not after the bill.** This is a reasonable base for a versioned bucket:

   ```json
   {
     "Rules": [
       {"ID": "tmp", "Status": "Enabled", "Filter": {"Prefix": "tmp/"}, "Expiration": {"Days": 7}},
       {"ID": "hygiene", "Status": "Enabled", "Filter": {"Prefix": ""},
        "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7},
        "NoncurrentVersionExpiration": {"NoncurrentDays": 30, "NewerNoncurrentVersions": 3},
        "Expiration": {"ExpiredObjectDeleteMarker": true}}
     ]
   }
   ```

   `put-bucket-lifecycle-configuration` replaces the whole configuration, so read the current one first.
6. **Keep searchable metadata in a database.** Use listing for repair and audits. Listings return 1,000 keys per call in key order.

## Pitfalls

- **Deleting in a versioned bucket adds a delete marker** and frees nothing until noncurrent versions expire. Growth with a flat object count usually comes from this or from abandoned multipart uploads, which ordinary listings do not show.
- **Request limits apply per prefix**, at least 3,500 writes and 5,500 reads per second, and partitions split gradually under load. Purely date-ordered keys send all writes to one place. Add a short hash segment after the retention class when you expect more, and ramp up instead of launching at peak.
- **Personal data in keys** (emails, names) ends up in access logs, inventories and URLs, and cannot be corrected without a copy.
- **Empty segments and leading slashes**: `/a//b` and `a/b` are different objects, and some tools quietly normalise them.
- **Public or guessable sequential IDs** allow enumeration as soon as one policy is too loose.
- **Minimum charges.** Expiring objects early from infrequent-access or archive classes still bills the minimum period.

## Verify

- `aws s3api list-multipart-uploads --bucket "$BUCKET"` returns nothing older than the abort window.
- Compare total bytes with noncurrent and incomplete bytes in Storage Lens or an inventory report. The remainder matches the application's own accounting.
- Test each rule with sample objects in a scratch bucket, and read the `x-amz-expiration` header on a real object to see which rule applies.
- Rehearse deleting a test tenant by prefix, including old versions, and measure how long it takes.

## References

- [S3 lifecycle configuration elements](https://docs.aws.amazon.com/AmazonS3/latest/userguide/intro-lifecycle-rules.html)
- [Optimizing S3 performance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html)
- [Conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)
