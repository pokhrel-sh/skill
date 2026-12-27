---
name: choose-archive-formats
description: Choose between ZIP, tar with zstd or gzip, 7z, SquashFS and similar by access pattern, metadata, streaming and recipient, and create archives that extract safely. Use when an archive loses permissions or symlinks, reading one file means unpacking everything, builds are not reproducible, Mac archives contain ._ files, or extraction must handle untrusted input.
license: MIT
metadata:
  subcategory: formats
  technologies: zip, tar, 7z, squashfs
  stage: design
  level: junior
  environment: any
  tools: tar, zip, bsdtar, mksquashfs
  outputs: format decision, creation command, extraction safety rules, verification
  related: choose-lossless-compression, prevent-path-traversal, secure-file-uploads, move-large-datasets-between-stores, vendor-or-fork-dependencies-responsibly
  version: '1.0'
  provenance: original
---

# Choose archive formats

End state: a format whose access pattern and metadata fit the use, an archive the recipient has opened on their system, and originals kept until contents are compared.

## Decisions

| Need | Use | Because |
|---|---|---|
| Send to anyone, any OS | ZIP with Deflate | Opens natively everywhere; newer methods inside ZIP often do not |
| Read single members from object storage | ZIP | The central directory at the end allows two range requests and no full scan |
| Stream through a pipe, preserve Unix metadata | `tar` with zstd | No seek required; owner, mode, links, sparse files |
| Best ratio over many similar small files | Solid 7z or tar with a long window | Shares history between members, at the cost of random access and damage isolation |
| Mount and use without extracting | SquashFS | Read-only, random access, deduplicated |
| Long-term preservation | Uncompressed or gzip tar plus a checksum manifest | Simplest to parse decades later |

## Workflow

1. **List what must survive**: permissions, symlinks, hard links, extended attributes, sub-second times, non-ASCII names, files above 4 GiB. Test those cases with a tiny sample before packing terabytes.
2. **Create with explicit options.** For a reproducible archive with GNU tar:

   ```bash
   tar --format=posix --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner \
       --pax-option=exthdr.name=%d/PaxHeaders/%f,delete=atime,delete=ctime \
       -cf - "$DIR" | zstd -10 -o out.tar.zst
   ```

   With gzip add `gzip -n`, since it otherwise embeds a timestamp.
3. **Use one top-level directory** named after the content and version, so extraction does not scatter files in the current folder.
4. **Write a manifest of SHA-256 sums inside and beside the archive.** Container checksums differ: ZIP has CRC-32 for each member, while plain tar protects only headers.
5. **Split by meaning, not by bytes**, when size limits apply. Independent archives by date or prefix can be retried and extracted alone; raw byte splits need every part.

## Pitfalls

- **ZIP timestamps** in the base format are local time with two-second resolution, so incremental tools think files changed after a round trip.
- **ZIP64 is needed** beyond 65,535 entries or 4 GiB. Old extractors silently show a truncated list. Check the recipient's tool when crossing that boundary.
- **Garbled names** from tools that do not set the UTF-8 flag. Create on the platform with the stricter tool and check on the other.
- **macOS adds AppleDouble `._` entries.** Set `COPYFILE_DISABLE=1` and pass `--no-xattrs` when making tar files for Linux users.
- **Extraction can write outside the target**, through `../`, absolute names, or a symlink followed by a file beneath it. In Python use `tarfile.extractall(path, filter="data")`, which became the default only in 3.14, and cap total size and entry count.
- **Two parsers, two answers.** ZIP local headers and the central directory can disagree, so a scanner may approve content that the extractor never shows. Validate the extracted result.
- **One flipped bit in a solid or gzip stream** loses everything after it. Keep a second copy or parity files for archives that matter.

## Verify

- Extract into an empty directory on the recipient's OS and compare it with the source: `rsync -rlpt --checksum --dry-run --itemize-changes SRC/ OUT/` prints nothing.
- Create the archive twice from a fresh checkout and compare the hashes, if you claim it is reproducible.
- Run the extractor on a crafted archive with `../evil`, an absolute path and a symlink escape. Nothing appears outside the target.
- Delete the source only after the comparison, and while another copy exists.

## References

- [ZIP file format specification](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT)
- [GNU tar: reproducibility](https://www.gnu.org/software/tar/manual/html_node/Reproducibility.html)
- [Python tarfile extraction filters](https://docs.python.org/3/library/tarfile.html#extraction-filters)
- [SquashFS documentation](https://docs.kernel.org/filesystems/squashfs.html)
