---
name: make-builds-reproducible
description: Make the same source produce byte-identical artifacts by pinning inputs, removing timestamps and ordering differences, and testing with a second build. Use when two builds of one commit give different hashes, release binaries must be independently verified, image digests change on every CI run, or caches miss without source changes. Not for signing or provenance; see reach-slsa-build-levels.
license: MIT
metadata:
  subcategory: supply-chain
  technologies: buildkit, diffoscope
  stage: implement
  level: senior
  environment: ci
  tools: diffoscope, docker buildx, tar
  outputs: reproducible build configuration, rebuild check in CI
  related: reach-slsa-build-levels, write-efficient-dockerfiles, configure-remote-build-caching, build-nix-development-environments, adopt-bazel-incrementally
  version: '1.0'
  provenance: original
---

# Make builds reproducible

End state: anyone with the source and the recorded environment can rebuild the release and get the same digest, and CI reports it when that stops being true.

## Workflow

1. **Measure first.** Build twice in different directories, at different times and with different users, then compare:

   ```bash
   sha256sum a/app.tar.gz b/app.tar.gz
   diffoscope --html diff.html a/app.tar.gz b/app.tar.gz
   ```

   `diffoscope` unpacks nested archives and tells you *what* differs, which leads directly to the table.
2. **Pin all inputs**: base images by digest, toolchain version, lockfiles with hashes, OS packages from a dated snapshot mirror. `apt-get install` from a live mirror cannot be reproduced next month.
3. **Set one clock**: `export SOURCE_DATE_EPOCH="$(git log -1 --pretty=%ct)"`. Many tools respect it without further changes.
4. **Remove sources of variation** one at a time, rebuilding after each.
5. **For container images**, let BuildKit rewrite file times also:

   ```bash
   SOURCE_DATE_EPOCH="$(git log -1 --pretty=%ct)" docker buildx build \
     --provenance=false --no-cache \
     --output type=oci,dest=image.tar,rewrite-timestamp=true .
   ```

   `rewrite-timestamp` needs BuildKit 0.13 or later. Without it only the metadata is fixed, not files inside the layers.
6. **Record the environment** with the release (builder version, digests, command), since matching requires the same tools and not just the same source.

## Decisions: from symptom to fix

| Difference | Fix |
|---|---|
| Modification times in archives | `tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner` (GNU tar) |
| gzip header | `gzip -n` |
| Absolute build paths | Go `-trimpath`; GCC and Clang `-ffile-prefix-map=$PWD=.`; Rust `--remap-path-prefix` |
| Python `.pyc` files | `python -m compileall --invalidation-mode unchecked-hash` |
| Maven JAR entries | Property `project.build.outputTimestamp` |
| Gradle archives before version 9 | `preserveFileTimestamps = false` and `reproducibleFileOrder = true` |
| Order depends on the file system or a hash seed | Sort explicitly; set `LC_ALL=C` and `PYTHONHASHSEED=0` |
| Embedded signature | Compare before signing, or keep the signature detached |

## Pitfalls

- **Your own code embeds a timestamp.** Version strings with the build date, `__DATE__`, or the CI run number defeat everything else. Use the commit time and hash.
- **A cache hides the problem.** A second build with a warm cache returns the stored output and looks identical. Always compare with the cache disabled.
- **Changing the builder changes digests.** BuildKit moved image exports to OCI media types by default in its current compatibility version, so identical layers now get another manifest digest. Pin the BuildKit version, or its `compatibility-version`.
- **Default provenance alters the index digest** for each run because it contains build times. Compare the platform manifest or disable it during the check.
- **Parallel builds expose order bugs** only on machines with more cores. Vary the core count in the comparison.
- **Same digest is not the same as safe.** It proves that the binary corresponds to the source, not that the source is good.

## Verify

- A scheduled job rebuilds the latest release tag on a clean runner of a different size, and compares its digest with the published one.
- Shift the clock, path, locale, time zone and user in one of the two builds. The hashes still match. `reprotest` automates this on Debian.
- An engineer outside the team follows the published instructions and gets the same hash.

## References

- [SOURCE_DATE_EPOCH](https://reproducible-builds.org/docs/source-date-epoch/)
- [BuildKit reproducibility](https://github.com/moby/buildkit/blob/master/docs/build-repro.md)
- [Reproducible builds with GitHub Actions and Docker](https://docs.docker.com/build/ci/github-actions/reproducible-builds/)
- [diffoscope](https://diffoscope.org/)
