---
name: design-ransomware-resistant-backups
description: Design backups that an attacker holding production administrator rights cannot delete, encrypt or quietly poison, and that can be restored into a clean environment. Use when planning ransomware recovery, when backup credentials live on the servers they protect, when evaluating S3 Object Lock, append-only repositories or offline copies, or when an insurer or auditor asks for immutability.
license: MIT
metadata:
  subcategory: backup
  technologies: s3 object lock, restic, borgbackup
  stage: design
  level: senior
  environment: any
  tools: aws cli, restic, borg
  outputs: threat model, immutable copy, separated credentials, clean-room restore plan and drill
  related: build-incremental-backups-with-restic-or-borg, verify-backups-by-restoring, design-cloud-backup-strategy, exercise-disaster-recovery, design-aws-iam-least-privilege
  version: '1.0'
  provenance: original
---

# Design ransomware-resistant backups

End state: at least one copy that no production identity can alter during a retention window longer than your likely detection time, and a rehearsed way to restore without bringing the intruder back.

## Workflow

1. **Assume the attacker has your strongest production credentials** and weeks of access. For each backup copy ask who can delete it, shorten its retention, destroy its key, or stop new backups without anyone noticing. Any answer that includes a production administrator marks a copy that will be lost.
2. **Separate the control plane.** Use a different cloud account or an unjoined backup server, its own identities with hardware MFA, no shared single sign-on, and no management agent controlled from production.
3. **Let sources add but never remove.** Production receives write-only rights. Pruning runs from a separate trusted host.
   - restic: `rest-server --append-only`.
   - Borg 1.x: a forced command, `borg serve --append-only --restrict-to-repository PATH`, for each SSH key.
   - S3: allow `PutObject` only, and enforce immutability in the bucket.
4. **Turn on immutability**, starting in governance mode:

   ```bash
   aws s3api put-object-lock-configuration --bucket "$BUCKET" --object-lock-configuration \
     '{"ObjectLockEnabled":"Enabled","Rule":{"DefaultRetention":{"Mode":"GOVERNANCE","Days":30}}}'
   ```

   Test cost, pruning and restore, then move to compliance mode. In compliance mode not even the root user can delete a version before its date, so a wrong duration is billed until it ends.
5. **Set the window from detection time, not habit.** If intruders could go unnoticed for 45 days, a 14-day lock protects only encrypted data. Keep daily points for the locked window and monthly points beyond it.
6. **Protect the keys.** A copy encrypted with a KMS key that production can schedule for deletion is not immutable. Hold the key in the backup account, and store repository passphrases offline.
7. **Watch for poisoning**: alert on sudden growth in changed data, falling compression ratios, backups that stop, and any denied delete call.
8. **Write the clean-room procedure**: an isolated network, rebuilt identity systems first, known-good installation media, scan and patch before reconnecting, and an order of restoration agreed with the business.

## Pitfalls

- **Object Lock protects versions, not names.** A plain delete returns success and adds a delete marker, so the bucket appears empty. Recovery means removing markers or reading by version ID, which should be scripted in advance.
- **Governance mode with a broad admin policy** is a formality: anyone holding `s3:BypassGovernanceRetention` can remove the data.
- **Append-only plus count-based retention can be tricked.** An attacker adds many junk snapshots, and your trusted prune then drops the real ones under `--keep-weekly 3`. In append-only repositories use `--keep-within`, and review the snapshot list before pruning.
- **Borg append-only is undone by the next `compact`** from a trusted client. Inspect the transaction log before running it after any suspicion.
- **Replication is not backup.** Encrypted files and deletions replicate within seconds.
- **Backing up the malware too.** The newest point is often infected; choose restore points from the intrusion timeline rather than from the calendar.

## Verify

- With production administrator credentials, try to delete an object version, shorten its retention, disable the job and delete the key. Every attempt is refused and raises an alert.
- Restore the directory service and one critical application into an isolated network, using only offline secrets and printed instructions. Record hours, not opinions.
- Simulate the marker case: delete all current objects in a test bucket and recover them by script.
- Ask someone outside the infrastructure team to find the runbook while the company network and chat are "down".

## References

- [S3 Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)
- [restic append-only security considerations](https://restic.readthedocs.io/en/stable/060_forget.html#security-considerations-in-append-only-mode)
- [Borg append-only mode](https://borgbackup.readthedocs.io/en/stable/usage/notes.html#append-only-mode-forbid-compaction)
- [CISA StopRansomware guide](https://www.cisa.gov/stopransomware/ransomware-guide)
