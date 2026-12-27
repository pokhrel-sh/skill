---
name: test-terraform-with-plan-policies
description: Test Terraform in CI with static checks, plan-based policies, terraform test and mocks, so unsafe changes stop before apply. Use when adding policy as code, when reviewers miss destroys in long plans, when choosing between Conftest/OPA, Checkov and Terraform Policy, or when tests create real resources and leave them behind.
license: MIT
metadata:
  subcategory: terraform
  technologies: terraform, opa, conftest, checkov
  stage: test
  level: senior
  environment: ci
  tools: terraform, conftest, tflint
  outputs: ci plan pipeline, policy rules with tests, module tests
  related: structure-terraform-modules, detect-and-reconcile-infrastructure-drift, secure-github-actions, audit-cloud-security-posture
  version: '1.0'
  provenance: original
---

# Test Terraform with plan policies

End state: each check runs at the cheapest layer that can catch the fault, the plan that was reviewed is the one applied, and policies have tests of their own.

## Decisions

| Layer | Catches | Cost |
|---|---|---|
| `fmt -check`, `validate`, TFLint | Syntax, bad types, invalid instance sizes | Seconds, no credentials |
| Checkov or Trivy on source | Known insecure settings | Seconds; blind to values from variables and modules |
| Policy on plan JSON | Resolved values, destroys, your own rules | Needs a real plan |
| `terraform test` with `command = plan` or mocks | Module logic | Seconds |
| `terraform test` with apply | What the API really accepts | Minutes and money |

Conftest works with any version and any CI. Terraform Policy, written in HCL, is generally available from Terraform 1.17 through `-policies`; consider it when the team does not want to learn Rego.

## Workflow

1. **Plan once and keep the file**: `terraform plan -out=tf.plan`, then `terraform show -json tf.plan > plan.json`.
2. **Write rules on `resource_changes`**, looking at actions as well as values:

   ```rego
   package main

   import rego.v1

   protected := {"aws_db_instance", "aws_rds_cluster", "aws_s3_bucket"}

   deny contains msg if {
     some rc in input.resource_changes
     rc.type in protected
     "delete" in rc.change.actions
     msg := sprintf("%s would be destroyed", [rc.address])
   }
   ```

   A replacement is a list with both `delete` and `create`, so testing for the exact list `["delete"]` misses it.
3. **Handle unknown values.** An attribute computed at apply is absent from `change.after` and true in `change.after_unknown`. Fail or warn on it explicitly; otherwise the rule passes on missing data.
4. **Test the policies** with `conftest verify` and one saved plan for each allowed and denied case.
5. **Provide an exception path**, such as a dated allowlist file reviewed by the policy owner. Without one, people disable the whole job.
6. **Apply that exact `tf.plan`** after approval. If state has moved on, Terraform refuses the stale plan, which is the behaviour you want.

## Pitfalls

- **Conftest evaluates only `package main` by default.** Rules in other packages are skipped and the job reports success. Pass `--all-namespaces`, and keep one case in CI that must fail.
- **Plan JSON contains secrets in clear text**, even for sensitive attributes. Do not upload it as a public artifact or paste it in pull requests.
- **`terraform plan` runs code.** Providers and `external` data sources execute with the job's credentials, so a fork's pull request can steal them. Plan untrusted changes without credentials or after approval.
- **Mocked computed values are random strings.** An ARN-shaped assertion fails and a dependent provider may reject the value. Supply `mock_resource` defaults.
- **Interrupted apply tests leave resources.** Run them in a dedicated account, tag everything with the run ID and sweep it nightly.
- **A plan approves intent, not effect.** Quotas, organization policies and name conflicts appear only at apply.

## Verify

- Open a pull request that replaces a database. The job fails and names the address.
- Delete a policy file. The canary case that must fail turns the pipeline red.
- `terraform test` in the module directory passes without cloud credentials when mocks are used.
- Compare the hash of the reviewed plan with the applied one.

## References

- [Terraform tests](https://developer.hashicorp.com/terraform/language/tests)
- [Test mocking](https://developer.hashicorp.com/terraform/language/tests/mocking)
- [OPA with Terraform](https://www.openpolicyagent.org/docs/terraform)
- [Terraform policy](https://developer.hashicorp.com/terraform/policy)
