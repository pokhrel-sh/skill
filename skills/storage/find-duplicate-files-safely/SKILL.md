---
name: find-duplicate-files-safely
description: Find byte-identical files across folders and drives, and remove copies only after preserving a verified original. Use when a photo library, download folder or NAS holds several copies of the same files, when merging old backups, or when considering hard links or reflinks to save space. Includes a read-only Python report script. Not for resized or re-encoded images; see build-perceptual-hash-matching.
license: MIT
metadata:
  subcategory: auditing
  technologies: python, linux, macos, windows
  stage: maintain
  level: junior
  environment: any
  tools: python3, sha256sum
  outputs: duplicate report, keep and remove decision list, verified quarantine
  related: audit-disk-usage-and-reclaim-space, build-perceptual-hash-matching, build-content-addressable-storage, detect-and-repair-bit-rot
  version: '1.0'
  provenance: original
---

# Find duplicate files safely

End state: a report of true duplicates that no tool acted on, a human-approved list of what to keep, and removed copies held in quarantine until a verified backup exists.

## Workflow

1. **Confirm a backup exists and is not one of the folders being cleaned.** Two copies on two drives may be the user's only backup. Removing one is a loss of redundancy, not a saving, so ask what each location is for before scanning.
2. **Run the bundled scanner.** It only reads, and prints to stdout.

   ```bash
   python3 scripts/find_duplicates.py "$DIR_A" "$DIR_B" --min-size 100K
   python3 scripts/find_duplicates.py "$DIR_A" "$DIR_B" --json > duplicates.json
   ```

   It groups by size, then by a hash of the first and last 64 KiB, then by full SHA-256, so most files are never read completely. Symlinks are not followed, and names sharing an inode are printed with `=` because deleting one frees nothing. Exit status 1 means that some files were skipped; read stderr before trusting the totals.
3. **Choose survivors by rule, not by position in the list.** Reasonable order: the copy inside a managed library or repository, the path carrying meaning (`2019/Iceland` over `Downloads (2)`), the oldest modification time, the volume with redundancy. Write the rule down and generate the keep and remove list from the JSON.
4. **Check what differs outside the bytes.** Identical content can have different names, dates, tags, permissions or sidecar files such as `.xmp`. Copy anything valuable to the survivor first.
5. **Quarantine, do not delete.** Move candidates into a dated folder with their relative paths kept, plus a manifest of hash, old path and survivor path. Immediately before each move, hash both files again: either may have changed since the scan.
6. **Delete the quarantine later**, after the owner has used the cleaned folders and a fresh backup of the survivors has been restored successfully.

## Decisions

| Situation | Action |
|---|---|
| Same volume on APFS, XFS or Btrfs, both paths needed | Replace with a reflink (`cp -c` on macOS, `cp --reflink=always` on Linux): later edits stay independent |
| Same volume, content never modified | A hard link is possible, but editing one name in place changes all of them |
| Different volumes | Keep both if one is the backup |
| Inside an app library, `node_modules`, `.git` or a package | Leave it alone. The application tracks those paths |

## Pitfalls

- **Cloud placeholders.** Hashing an online-only iCloud or OneDrive file downloads it and can fill the disk. The scanner detects the usual flags and skips such files; other sync tools may not set them.
- **Overstated savings.** APFS copies made in Finder are often clones already, and snapshots keep deleted blocks. Treat the reported figure as an upper bound.
- **Matching by name and size alone** treats a corrupted copy as a duplicate, and the good one may be deleted. Files of equal size that hash differently deserve a look, since one may be damaged.
- **Zero-byte files** all match each other and often act as markers (`.gitkeep`, `__init__.py`). They are ignored by default.
- **Case-insensitive or Unicode-normalising volumes** can merge distinct names when you move files between systems. Use no-overwrite moves (`mv -n`).

## Verify

- Every hash in the quarantine manifest still exists at its survivor path; recompute it from disk instead of reading the old report.
- Before and after counts reconcile: files kept plus files quarantined equals files scanned.
- Open a sample of survivors in the application that uses them, including the largest and the oldest.
- A second scan of the cleaned folders reports only groups you chose to keep.

## References

- [Python hashlib](https://docs.python.org/3/library/hashlib.html)
- [GNU cp and reflinks](https://www.gnu.org/software/coreutils/manual/html_node/cp-invocation.html)
- [About Apple File System](https://developer.apple.com/documentation/foundation/about-apple-file-system)
