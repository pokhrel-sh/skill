---
name: configure-remote-build-caching
description: Set up a shared build cache for Bazel, Gradle, Turborepo or Nx that has a high hit rate and cannot be poisoned by a pull request. Use when CI rebuilds what main already built, when hit rate is near zero across machines, when a cached result is wrong, or when reviewing CVE-2025-36852 in an S3 or GCS cache. Not for shrinking stored cache size; see reduce-build-cache-storage.
license: MIT
metadata:
  subcategory: monorepo
  technologies: bazel, gradle, turborepo, nx, github actions
  stage: optimize
  level: senior
  environment: ci
  tools: bazel, gradle, turbo
  outputs: cache configuration, write-access policy, hit rate baseline and report
  related: adopt-bazel-incrementally, structure-javascript-monorepos, manage-gradle-build-performance, reduce-build-cache-storage, speed-up-ci-pipelines
  version: '1.0'
  provenance: original
---

# Configure remote build caching

End state: results built by trusted CI are reused everywhere, untrusted code can read but never write what others consume, and you can explain any miss.

## Workflow

1. **Prove the build is cacheable locally first.** Build, clean, and build again with a local disk cache. If that does not hit, a remote one only adds network time.
2. **Measure a baseline**: hit rate, cold and warm duration, and bytes transferred. A cache pays off when computing an action takes longer than fetching its output, so many tiny actions over a slow link can lose.
3. **Decide who writes.** Only jobs on protected branches get write credentials. Pull-request jobs and laptops read.
4. **Enforce it at the server**, with separate credentials. A client flag can be removed by the same pull request that wants to write.

   ```text
   # .bazelrc
   build --remote_cache=grpcs://CACHE_HOST
   build --remote_upload_local_results=false
   build:trusted-ci --remote_upload_local_results=true
   ```

   In Gradle, set `push = false` on the remote cache and enable it only when the trusted job's credential is present.
5. **Put the toolchain in the key.** Compiler version, OS, architecture and libc must be declared inputs. An undeclared system compiler gives an Ubuntu 24.04 machine objects built on 22.04.
6. **Keep the cache optional.** Set a short timeout and confirm that an unreachable cache degrades to a local build.

## Decisions

| Tool | Notes |
|---|---|
| Bazel | `--remote_download_outputs` defaults to `toplevel`, so intermediate files are not on disk. Use `all` only for jobs that need them |
| Turborepo | `remoteCache.signature: true` with `TURBO_REMOTE_CACHE_SIGNATURE_KEY` rejects artefacts altered in storage. It does not help if a pull-request job holds the key |
| Nx | The bucket packages (`@nx/s3-cache`, `gcs`, `azure`, `shared-fs`) are deprecated since May 2026 for a design flaw. Nx recommends its hosted service or no remote cache; a self-built server makes the threat model yours |
| GitHub Actions cache | Scoped by branch: a pull request reads the base branch's entries, but its own are invisible to main. Useful isolation, with a shared size quota |

## Pitfalls

- **Encryption, checksums and signatures do not stop poisoning.** The attacker's job computes the correct key for main's inputs and uploads a malicious result, which is then signed and stored properly. Only write separation helps.
- **Zero hits between CI and laptops** usually means different absolute paths, `PATH`, locale or OS. Different architectures should miss.
- **A timestamp or commit SHA stamped into a library** invalidates everything downstream on each commit. Stamp only the final binary.
- **A failing test that passes on rerun gets cached as a pass.** Flaky tests become invisible until the key changes. Rerun suites uncached on a schedule.
- **An undeclared environment variable** produces a *wrong* hit, which is worse than a miss: staging URLs in a production bundle.

## Verify

- For a surprising miss in Bazel, build on both machines with `--execution_log_compact_file=FILE`, convert the logs as the debugging guide describes, and diff the first action whose inputs differ. In Turborepo compare `--summarize` output; in Gradle compare build scans.
- From a pull-request job, try to upload with its credentials. The server must refuse.
- Block the cache host and run a build. It should finish correctly, only slower.
- Weekly, build the release artefact with caching disabled and compare its digest with the cached build.

## Rollback

If a bad entry is suspected, change the cache namespace or key salt so that nothing old is read, rebuild from trusted CI, then investigate. Deleting single entries is unreliable while writers are still active.

## References

- [Bazel remote caching](https://bazel.build/remote/caching)
- [Debugging Bazel remote cache hits](https://bazel.build/remote/cache-remote)
- [Turborepo remote caching](https://turborepo.dev/docs/core-concepts/remote-caching)
- [CVE-2025-36852](https://nvd.nist.gov/vuln/detail/CVE-2025-36852)
