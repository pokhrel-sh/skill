---
name: debug-aws-access-denied
description: Find which AWS policy denied a request and fix it at the right layer. Use on AccessDenied, AccessDeniedException, UnauthorizedOperation, "is not authorized to perform", "with an explicit deny" or S3 403 errors, including cross-account, KMS, SCP and VPC endpoint cases. Not for designing roles; see design-aws-iam-least-privilege.
license: MIT
metadata:
  subcategory: aws
  technologies: aws, iam, kms
  stage: debug
  level: mid
  environment: aws account
  tools: aws cli, cloudtrail
  outputs: denying policy identified, minimal policy fix
  related: design-aws-iam-least-privilege, secure-and-optimize-s3-buckets, structure-aws-multi-account-organizations
  version: '1.0'
  provenance: original
---

# Debug AWS access denied

End state: you can name the policy that denied the call, and the fix is one statement in that policy instead of a broader grant elsewhere.

## Workflow

1. **Confirm who is calling.** Run `aws sts get-caller-identity` in the failing environment. Stale `AWS_*` variables, a different profile or the node's role in place of the pod's role explain a large share of cases.
2. **Read the whole message.** Its wording selects the layer:

   | Message ends with | Look at |
   |---|---|
   | `because no identity-based policy allows` | The role's own policies |
   | `because no resource-based policy allows` | Bucket, key, queue or secret policy, typically cross-account |
   | `because no permissions boundary allows` / `no session policy allows` | The boundary, or the `Policy` argument of AssumeRole |
   | `with an explicit deny in a ... policy` | A `Deny`. Adding allows cannot help |
   | `no service control policy allows` | The organization. An account administrator cannot fix it |

   For explicit denies the message may include the policy ARN. No ARN means an inline policy.
3. **Decode EC2-style blobs**: `aws sts decode-authorization-message --encoded-message "$MSG" --query DecodedMessage --output text`. It lists the matched statements and the condition values. The caller needs `sts:DecodeAuthorizationMessage`.
4. **Pull the CloudTrail event** and read `userIdentity`, `errorMessage`, `requestParameters` and `vpcEndpointId`. The failing call may not be the one you made: a service acting for you appears with its own `invokedBy`.
5. **Check both sides when accounts differ.** Cross-account access needs an allow in the caller's identity policy *and* in the resource policy. In one account, either is enough, except that KMS key policies and role trust policies must always allow.
6. **Compare condition keys with real values.** `aws:SourceIp` is absent when a call arrives through a VPC endpoint. `aws:RequestedRegion` is us-east-1 for global services.
7. **Reproduce with the CLI as the same role**, change one statement, retry.

## Pitfalls

- **KMS hides behind other services.** Reading an SSE-KMS object needs `kms:Decrypt`; writing needs `kms:GenerateDataKey`, and a multipart upload needs both. The S3 policy looks perfect because it is.
- **An IAM allow on a KMS key does nothing** if the key policy lacks the statement that hands control to IAM for the account.
- **S3 returns 403 for a missing key** to callers without `s3:ListBucket`. Check that the object exists before editing policies.
- **ARN shape errors look like missing permissions.** `s3:ListBucket` applies to `arn:aws:s3:::name`, object actions to `arn:aws:s3:::name/*`.
- **The policy simulator is not the live system.** It shows only whether an SCP denies, without the statement, and outside the console it ignores resource policies you do not supply.
- **Recreating a role breaks trust that names it.** The policy stores the old role's unique ID, visible as a principal beginning with `AROA`. Save the policy again with the ARN.
- **IAM is eventually consistent.** Retry for a minute after an edit, before making a second change that hides which one worked.

## Verify

- The original call succeeds from the original environment, not merely from your admin shell.
- A neighbouring call that should remain forbidden still fails.
- The diff touches the layer named in the error. If it adds `*` anywhere, go back to the second step.

## References

- [Troubleshoot access denied messages](https://docs.aws.amazon.com/IAM/latest/UserGuide/troubleshoot_access-denied.html)
- [Policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic_policy-eval-denyallow.html)
- [Troubleshoot S3 403 errors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-403-errors.html)
- [Default KMS key policy](https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-default.html)
