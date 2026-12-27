---
name: detect-and-repair-bit-rot
description: Detect silent data corruption with checksums and scrubs, tell it apart from legitimate edits, and repair from a verified good copy. Use when an old photo or archive no longer opens, zpool status shows CKSUM errors, md mismatch_cnt is not zero, a backup may have copied damage, or long-term storage has no integrity checking.
license: MIT
metadata:
  subcategory: systems
  technologies: zfs, btrfs, sha-256, par2, mdadm
  stage: operate
  level: mid
  environment: linux, macos, nas
  tools: sha256sum, zpool, btrfs, smartctl, par2
  outputs: checksum manifest, scrub schedule, corruption report, repaired files
  related: build-incremental-backups-with-restic-or-borg, verify-backups-by-restoring, build-content-addressable-storage, find-duplicate-files-safely, move-large-datasets-between-stores
  version: '1.0'
  provenance: original
---

# Detect and repair bit rot

End state: corruption anywhere in the archive is noticed within one scrub interval, while an intact copy still exists, and repairs never overwrite the only good version.

## Workflow

1. **Stop propagation first.** If damage is suspected, pause backup rotation and mirroring jobs. A mirror copies corrupted files faithfully, and retention then deletes the last good version.
2. **Learn what your storage already checks.**

   | Layer | Data checksums | Can repair |
   |---|---|---|
   | ZFS | Yes | With mirror, RAID-Z or `copies=2` |
   | Btrfs | Yes, except files with `nodatacow` | With RAID1 or DUP data profiles |
   | ext4, XFS, APFS | Metadata only | No |
   | md RAID 1, 5, 6 | No, only consistency between members | Rewrites parity without knowing which side is right |
   | restic, Borg, Git | Yes, on their own objects | Only from another copy |

3. **Create a manifest where the file system gives none**: `find . -type f -print0 | xargs -0 sha256sum > ../manifest.sha256`. Keep a copy on another device, and record size and modification time as well.
4. **Scrub on a schedule**: `zpool scrub POOL` or `btrfs scrub start MOUNT` monthly, or `sha256sum -c --quiet manifest.sha256`. The interval must be shorter than the time you keep old backups.
5. **Classify every mismatch.** Hash changed and modification time changed: probably an edit, so confirm and update the manifest. Hash changed while size and time did not: treat it as corruption.
6. **Locate the fault before repairing.** Hash the file twice after dropping caches. Different results on repeated reads mean memory, cable or controller trouble, and writing anything in that state causes more damage. Check `smartctl -a`, kernel logs and a memory test.
7. **Repair by restoring to a new name**, verify it against the manifest, and then swap. Keep the damaged file: for images and video, partial recovery sometimes combines both copies.
8. **Add parity for archives that rarely change**: `par2 create -r10 archive.par2 FILES` allows recovery of about 10% damaged blocks without a second full copy.

## Pitfalls

- **First manifest taken after the damage** certifies corrupted files as correct. Validate content once with a format-aware tool, such as `ffmpeg -v error -i F -f null -`, `unzip -t` or a raw decoder.
- **Verification served from the page cache** reads memory rather than the disk. Remount, or drop caches between writing and checking.
- **`rsync` without `--checksum` skips a rotted file** because size and time match, which protects the backup by luck. With `--checksum` it overwrites the good copy with the bad one. Decide the direction on purpose.
- **Scrubbing a pool without redundancy** finds errors and cannot fix them. `zpool status -v` lists affected files for you to restore.
- **`echo repair` on md arrays** makes the members agree and may spread the wrong block. Run `check` first, and compare files with your manifest.
- **Clearing error counters** before saving the output loses the evidence of a failing drive.

## Verify

- Copy a test file, flip one byte with `dd conv=notrunc` while keeping its modification time, and run the check. It is reported.
- Restore that file by the documented steps and compare its hash with the manifest.
- The scheduler alerts when a scrub has *not* run in the last interval, and not only when it finds errors.
- Every top-level folder appears in a manifest or lies on a checksumming file system with redundancy.

## References

- [zpool-scrub](https://openzfs.github.io/openzfs-docs/man/master/8/zpool-scrub.8.html)
- [Btrfs scrub](https://btrfs.readthedocs.io/en/latest/btrfs-scrub.html)
- [md(4): scrubbing and mismatches](https://man7.org/linux/man-pages/man4/md.4.html)
