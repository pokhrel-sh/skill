---
name: tag-and-allocate-cloud-spend
description: Attribute cloud costs to teams, products and tenants with enforced tags, account structure and shared-cost rules. Use when a large share of spend is unallocated, when tags exist but do not show in cost reports, when setting up showback or chargeback, or when a Kubernetes cluster bill must be divided. Not for lowering spend; see reduce-cloud-costs-systematically.
license: MIT
metadata:
  subcategory: operations
  technologies: aws, gcp, azure, finops, focus
  stage: operate
  level: mid
  environment: cloud
  tools: billing export, terraform, sql
  outputs: tag dictionary, enforcement policies, allocation report
  related: reduce-cloud-costs-systematically, structure-aws-multi-account-organizations, plan-commitment-and-spot-purchases, test-terraform-with-plan-policies
  version: '1.0'
  provenance: original
---

# Tag and allocate cloud spend

End state: at least 90% of spend has an owner without manual work, the rest is split by a written rule, and the total matches the invoice.

## Workflow

1. **Allocate by account, project or subscription first.** It covers everything, including untaggable charges, and cannot be forgotten. Use tags only for divisions within one.
2. **Define few keys**: `owner`, `service`, `environment`, `cost-center`. Fix the case and allowed values. `Env`, `env` and `environment` become three columns in every report, and AWS keys are case-sensitive.
3. **Apply them in one place**: `default_tags` in the AWS provider, `default_labels` in the Google provider, tag inheritance in Azure.
4. **Activate or enable them for billing.** This step is what people miss:

   | Cloud | What makes tags appear in cost data |
   |---|---|
   | AWS | Activate each key in the management account; allow about a day. Request a backfill for up to 12 months |
   | Azure | Turn on tag inheritance; it changes usage records for the current month in 8-24 hours, not the resources |
   | Google Cloud | Labels flow to the BigQuery export for services that support them; enable the export now, because history is limited |

5. **Enforce at creation.** On AWS, deny create calls when the request tag is missing:

   ```json
   {
     "Version": "2012-10-17",
     "Statement": [{
       "Sid": "RequireOwner",
       "Effect": "Deny",
       "Action": "ec2:RunInstances",
       "Resource": "arn:aws:ec2:*:*:instance/*",
       "Condition": {"Null": {"aws:RequestTag/owner": "true"}}
     }]
   }
   ```

   In Azure use a `modify` policy that copies the tag from the resource group. Check in CI as well, since a failed plan is cheaper than a failed apply.
6. **Split shared costs by a rule people accept.** Use a measured driver where one exists (requests, storage, CPU requests); otherwise share in proportion to direct spend. Write it down and review it yearly.
7. **Divide container platforms** by the greater of request and use per workload, and show idle capacity as its own line owned by the platform team. AWS split cost allocation data and GKE cost allocation provide the inputs.
8. **Report amortised cost**, so that a team is not charged a whole year of commitment in one month. A FOCUS-format export gives the same column names across providers.

## Pitfalls

- **An AWS tag policy does not catch missing tags.** It checks the values of tags that are present. Untagged resources are not evaluated, so compliance looks perfect.
- **Tags on resources apply from now on.** Backfill applies activation status to history; it cannot invent a tag the resource did not have at that time.
- **Resources created by other resources lose tags**: volumes and snapshots from instances, load balancers from Kubernetes. Turn on propagation in each launch template and controller.
- **Some charges have no tag** (support, tax, part of data transfer). Report them as their own row instead of hiding them.
- **Tags are not secret.** They appear in billing exports and logs, so keep customer names and personal data out.
- **Chargeback before the data is trusted** starts arguments about accuracy. Publish showback for a quarter first.

## Verify

- Sum of allocated + shared + unallocated equals the invoice for the closed month, to the cent before rounding.
- Create an untagged instance as an ordinary developer. It is refused.
- Ask two teams to check their own figure against what they know they run.
- Plot unallocated percentage weekly, and alert when it rises.

## References

- [AWS cost allocation tags](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/cost-alloc-tags.html)
- [Backfill cost allocation tags](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/cost-allocation-backfill.html)
- [Azure tag inheritance](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/enable-tag-inheritance)
- [FOCUS specification](https://focus.finops.org/focus-specification/)
