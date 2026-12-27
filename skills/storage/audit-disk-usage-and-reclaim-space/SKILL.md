---
name: audit-disk-usage-and-reclaim-space
description: Find what is really consuming a volume and free it in order of safety, with proof before each deletion. Use when a disk is nearly full without an outage yet, du and df disagree, deleting files frees nothing, or a laptop, build host or WSL disk keeps growing. Not for a live production outage; see diagnose-disk-full-incidents.
license: MIT
metadata:
  subcategory: auditing
  technologies: linux, macos, windows, docker
  stage: maintain
  level: junior
  environment: any
  tools: du, df, lsof, docker, tmutil
  outputs: usage breakdown, ranked reclaim plan, before and after measurement
  related: diagnose-disk-full-incidents, find-duplicate-files-safely, reduce-build-cache-storage, use-sparse-and-preallocated-files, reduce-log-storage-volume
  version: '1.0'
  provenance: original
---

# Audit disk usage and reclaim space

End state: at least 95% of used space is explained, regenerable data has been removed first, and anything irreplaceable was verified elsewhere before deletion.

## Workflow

1. **Establish what is full.** `df -h` for blocks and `df -i` for inodes. Exhausted inodes give "No space left on device" with gigabytes free, and the cause is millions of tiny files rather than a large one.
2. **Measure one file system at a time**: `sudo du -xh -d 2 "$MOUNT" | sort -h | tail -40`. Without `-x` you add up other mounts. Run it as root, or unreadable directories are quietly left out.
3. **Reconcile `du` with `df`.** A gap is the most informative result:

   | Gap explained by | Check |
   |---|---|
   | Deleted files still held open | `sudo lsof -nP +L1` |
   | Snapshots | `tmutil listlocalsnapshots /`, `btrfs subvolume list -s`, `zfs list -t snapshot` |
   | Files hidden under a mount point | Bind-mount the parent elsewhere and look inside |
   | Reserved blocks on ext4, 5% by default | `tune2fs -l DEVICE` |
   | Shared extents (clones, reflinks) | `du` counts them for each file, so it exceeds `df` |

4. **Classify findings before touching them**: regenerable (caches, build output, package downloads), replaceable with effort (container images, datasets with a source), and irreplaceable (databases, photos, volumes).
5. **Clean the first group with the owning tool**: `docker system df -v` and then `docker builder prune`, `journalctl --vacuum-size=500M`, `brew cleanup`, `pnpm store prune`. The tool keeps its index consistent, which `rm` in its directory does not.
6. **Stage the rest.** Copy to another *volume*, compare checksums, wait out an agreed period, then delete. Moving to a trash folder on the same file system frees nothing.
7. **Stop the regrowth**: a size cap, rotation or scheduled prune for each large item. Without it the same audit returns in a month.

## Pitfalls

- **Deleting a log that a process still writes.** The name disappears and the space does not. Restart the process, make it reopen the file, or truncate with `: > "$LOG"` instead.
- **`docker system prune --volumes` or `-a` by habit.** Volumes hold databases. List with `docker volume ls` and look at each before removing any.
- **macOS free space is several numbers.** Finder counts purgeable space as available, `df` does not. Local Time Machine snapshots pin deleted files until they expire, usually within a day; thin them with `tmutil thinlocalsnapshots / BYTES 4`.
- **Virtual disks never shrink themselves.** Deleting inside WSL, Docker Desktop or a VM leaves the host file at its peak size. Trim inside, then compact the image from outside while it is stopped.
- **Apparent size versus allocated size.** A sparse 100 GB image may occupy 3 GB. Compare `du -h` with `du -h --apparent-size` (`-A` on BSD and macOS).
- **Emptying `/tmp` or `/var/lib` by pattern** breaks running software. Sockets and lock files live there.

## Verify

- `df` before and after matches the sum of what you removed; explain any difference with the table above.
- Restart the services that owned the data and run one build or request through each.
- Restore one file from the staged copy to show that the safety copy is readable.
- Look again after a week: the growth per day is known and below the capacity you planned.

## References

- [GNU du](https://www.gnu.org/software/coreutils/manual/html_node/du-invocation.html)
- [Docker: prune unused objects](https://docs.docker.com/engine/manage-resources/pruning/)
- [About Time Machine local snapshots](https://support.apple.com/en-us/102154)
