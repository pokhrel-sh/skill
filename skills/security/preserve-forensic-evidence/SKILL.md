---
name: preserve-forensic-evidence
description: Capture memory, disks, logs and container state from a suspected compromised system so it stays trustworthy and usable later. Use when a host may be breached and someone wants to reboot, reimage or terminate it, legal asks for a hold, an autoscaling group is about to replace the instance, or evidence must be handed to an outside firm. Not for working out what happened; see investigate-security-incidents.
license: MIT
metadata:
  subcategory: operations
  technologies: linux, aws, kubernetes
  stage: operate
  level: senior
  environment: linux, cloud, kubernetes
  tools: avml, aws cli, sha256sum
  outputs: evidence images, hash manifest, chain-of-custody record, retention hold
  related: investigate-security-incidents, design-tamper-evident-audit-trails, design-data-retention-and-archival, audit-cloud-security-posture, harden-container-runtime
  version: '1.0'
  provenance: original
---

# Preserve forensic evidence

End state: volatile and stored evidence exists in a restricted account, each item has a hash and a custody entry, and the original was altered as little as the capture allows.

## Workflow

1. **Stop automation that destroys things.** Detach the instance from its autoscaling group, enable termination protection, pause node upgrades and log-expiry jobs. This comes first because it runs on a timer.
2. **Record before touching**: time in UTC and the host's clock offset, who is present, instance metadata, tags, network configuration, running tasks.
3. **Collect in order of volatility**: memory, then network connections and processes, then disk, then remote logs. RFC 3227 sets out the sequence.
4. **Capture memory first and write it elsewhere.** On Linux, Microsoft's AVML needs no kernel module build:

   ```bash
   ./avml --compress /mnt/evidence/HOST.lime.compressed
   sha256sum /mnt/evidence/HOST.lime.compressed | tee -a /mnt/evidence/manifest.txt
   ```

   Use a statically linked tool from trusted media, since the host's own binaries may lie.
5. **Isolate the network** once memory is safe, or before if data is leaving.
6. **Snapshot every volume together** so they are consistent with one another:

   ```bash
   aws ec2 create-snapshots \
     --instance-specification InstanceId="$ID" \
     --description "case $CASE" \
     --tag-specifications "ResourceType=snapshot,Tags=[{Key=case,Value=$CASE}]"
   ```

7. **Copy to a dedicated evidence account** with object lock or snapshot lock and a small reader group. Analyse copies, mounted read-only.
8. **Write custody entries**: item, hash, collector, time, method, location, every later transfer.

## Decisions

- Encryption keys, injected code or fileless malware suspected: memory is the priority even at the cost of minutes more exposure.
- Container suspected: the filesystem layer dies with the pod. Cordon the node, label the pod out of its Service, and use the kubelet checkpoint API if enabled, or image the node.
- Criminal case or litigation likely: stop after step 2 and get counsel and a qualified examiner. Admissibility rules depend on the jurisdiction.
- Managed service with no host access: evidence is logs only; extend retention and export today.

## Pitfalls

- **Stopping an instance** loses memory and instance-store volumes. EBS snapshots contain neither.
- **Replacing a security group does not cut established sessions.** Tracked connections persist until idle timeout; use a network ACL, or a rule arrangement that makes the flow untracked, for an immediate break.
- **Running antivirus, package updates or `find` across the disk** rewrites access times and may delete the sample.
- **A snapshot encrypted with the AWS-managed key cannot be shared** to another account. Re-encrypt a copy with a customer-managed key.
- **Deleted binaries still running** can be recovered from `/proc/PID/exe`, only while the process lives.
- **Interactive logins with admin credentials** hand them to the intruder. Use single-use access.
- **Logs expire quietly.** CloudWatch groups, load-balancer buckets and SaaS audit logs each have their own clock.

## Verify

- Recompute hashes in the evidence account and match them with the manifest.
- Mount a copy of each disk read-only, and parse the memory image far enough to list processes, before anyone releases the host.
- A person outside the team follows the custody record from collection to present location without a gap.

## References

- [RFC 3227 evidence collection](https://www.rfc-editor.org/rfc/rfc3227)
- [NIST SP 800-86](https://csrc.nist.gov/pubs/sp/800/86/final)
- [AVML](https://github.com/microsoft/avml)
- [EC2 security group connection tracking](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html)
