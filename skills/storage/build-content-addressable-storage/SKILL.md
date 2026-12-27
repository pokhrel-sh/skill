---
name: build-content-addressable-storage
description: Store immutable blobs under the hash of their content with atomic writes, verified reads and garbage collection that does not delete live data. Use when building an artifact store, build cache, media store or Git-like repository, when blobs vanish during cleanup, when concurrent uploads corrupt objects, or when identical files should be stored once.
license: MIT
metadata:
  subcategory: systems
  technologies: sha-256, blake3, filesystem, s3
  stage: implement
  level: senior
  environment: any
  tools: none
  outputs: blob store api, reference model, garbage collector, integrity checker
  related: implement-chunk-level-deduplication, design-object-storage-keys-and-lifecycles, write-crash-consistent-files, detect-and-repair-bit-rot, reduce-build-cache-storage
  version: '1.0'
  provenance: original
---

# Build content-addressable storage

End state: a blob is either absent or complete and correct, identical content is stored once, and garbage collection cannot race with a writer.

## Workflow

1. **Fix the address format** and include the algorithm, as in `sha256:9f86...`. Changing the hash later is then an addition rather than a migration. SHA-256 has hardware support on most servers; BLAKE3 is faster on large inputs and allows verified partial reads.
2. **Hash the original bytes, not the stored form.** If compression or encryption is applied, keep it as metadata beside the address, or a codec upgrade changes every identity.
3. **Write to a temporary name while hashing, then publish.** On a file system: write in the same volume, `fsync`, rename to `ab/cd/abcd...`, `fsync` the directory. On S3: upload with a checksum header and `If-None-Match: *` for the final key.
4. **Verify a client's claimed digest on the server** before the blob becomes visible. Otherwise one bad upload poisons that address for everyone who later "already has it".
5. **Separate blobs from references.** Names, tags, owners and access rights live in a database that points at digests. Blobs know nothing about their users.
6. **Collect garbage with mark and sweep plus a grace period**: list roots, walk references, and delete only blobs that are unreachable *and* older than the longest possible upload-to-reference interval. A day or more is a common start.
7. **Close the re-upload race.** When a writer finds that a blob already exists and skips uploading, it must refresh the blob's age (touch, or a lease row) *before* committing its reference. Skipping this is the bug that deletes freshly reused data.
8. **Delete in two steps**: move to a trash prefix, wait, then remove. Reads that miss may restore from the trash and raise an alert, which reveals marking bugs while they are still harmless.

## Pitfalls

- **Reference counts drift.** A crash between the blob operation and the counter update leaks or, worse, frees early. If you keep counts for speed, rebuild them regularly from the references.
- **Existence is information.** With deduplication across tenants, an "already uploaded" reply tells a user that someone else has the file, and knowing a digest may grant access to it. Require proof of possession, or scope addresses per tenant.
- **Small blobs waste space and calls.** Below a few kilobytes, block rounding and per-object overhead exceed the content. Pack them into larger immutable files with an index.
- **One flat directory** with millions of entries makes listings and backups crawl. Two hexadecimal levels give 65,536 directories.
- **Hard-linking blobs into workspaces** lets a tool edit the store through the link. Make blobs read-only and prefer reflinks. ext4 also limits an inode to 65,000 links.
- **Hashing structured data without a type prefix.** A list of chunk hashes and a file holding the same bytes would share an address. Prefix type and length, as Git does.

## Verify

- Kill writers at random during 10,000 uploads. Rehashing every published blob gives its own name.
- Run the collector in a loop against clients that upload, reference, dereference and re-upload the same content. No reference ever points to a missing blob.
- Flip one byte in a stored blob: the read fails or repairs, and does not return the content.
- Compare the sum of referenced sizes with bytes on disk, and explain the ratio.

## References

- [OCI distribution specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md)
- [Git objects](https://git-scm.com/book/en/v2/Git-Internals-Git-Objects)
- [BLAKE3 specification](https://github.com/BLAKE3-team/BLAKE3-specs/blob/master/blake3.pdf)
