---
name: detect-and-reconcile-infrastructure-drift
description: Detect differences between Terraform code, state and real infrastructure, find who caused them and decide which side wins. Use when a plan shows unexpected changes, after an emergency console fix, when autoscaling or another tool fights Terraform, or when setting up scheduled drift checks. Not for resources never managed; see import-existing-infrastructure-into-terraform.
license: MIT
metadata:
  subcategory: terraform
  technologies: terraform
  stage: operate
  level: mid
  environment: any
  tools: terraform, jq, cloud audit logs
  outputs: scheduled drift job, triage decisions, reconciled configuration
  related: import-existing-infrastructure-into-terraform, manage-terraform-state-safely, operate-argo-cd-applications, audit-cloud-security-posture
  version: '1.0'
  provenance: original
---

# Detect and reconcile infrastructure drift

End state: unplanned changes surface within a day with an owner, and each one ends in code or is reverted. None is hidden by habit.

## Workflow

1. **Separate the two questions.** An ordinary plan mixes "reality changed" with "code was merged but not applied". Ask only the first:

   ```bash
   terraform plan -refresh-only -detailed-exitcode -lock=false -out=drift.bin
   code=$?
   if [ "$code" -eq 2 ]; then
     terraform show -json drift.bin | jq -r '.resource_drift[]? | [.address, (.change.actions | join(","))] | @tsv'
   fi
   ```

   Exit code 0 means no drift, 2 means drift, and 1 means the check itself failed. Alert on 1 as well, or an expired credential looks like a clean estate.
2. **Schedule it per root configuration** with a read-only role. `-lock=false` is acceptable here because nothing is written, and it stops the check from blocking deployments.
3. **Attribute the change** in the cloud audit log by resource ID and time: a person, a service or another pipeline. The cause decides the fix.
4. **Choose a side.**

   | What happened | Action |
   |---|---|
   | Emergency fix that should stay | Put it in code, then confirm an empty plan |
   | Unauthorised or accidental edit | Apply the existing code, after checking what depends on the edit |
   | A controller owns the attribute (autoscaler, managed rotation) | `ignore_changes` on that attribute only, with a comment naming the controller |
   | The provider or API normalises a value | Write the normalised form in code |
   | Resource deleted outside Terraform | Find out why before recreating it |

5. **Reduce the source.** Make production console access read-only by default and give a time-limited role for emergencies. Its use can open the reconciliation ticket.

## Pitfalls

- **Drift detection sees managed resources only.** A new open security group created by hand is invisible to every plan. Cover unmanaged resources with the provider's inventory or a posture scanner.
- **`terraform apply -refresh-only` does not fix drift. It accepts it into state.** The next ordinary plan still proposes to revert reality if the code disagrees.
- **Normal plan output is selective.** Terraform prints outside changes only when they affect the plan. Use the JSON `resource_drift` list for the full set.
- **`-refresh=false` and `-minimal-refresh` hide drift by design.** They are fine for quick pull request plans, wrong for this job.
- **`ignore_changes = all` turns the resource into a create-once object.** Later code edits do nothing, silently.
- **An unattended apply as "auto-remediation" can undo a live incident fix** at the worst moment. Notify first, and suspend the job during incidents.
- **Unreadable attributes never drift.** Write-only values and passwords can change without any signal.

## Verify

- Edit a tag by hand in a non-production account. The next run reports exactly that address.
- Revoke the job's credentials. You receive a failure alert, not silence.
- Track the age of the oldest unresolved drift, not the count. A stable backlog means people have learned to ignore the report.

## References

- [terraform plan modes and options](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [JSON output format](https://developer.hashicorp.com/terraform/internals/json-format)
