---
name: reduce-build-cache-storage
description: Cap and prune compiler, package, Docker and CI caches while protecting hit rate. Use when a build host fills up with Docker layers, GitHub Actions evicts caches constantly at the 10 GB limit, a Bazel disk cache or cargo target directory grows without end, or nobody knows whether a cache still speeds anything up. Not for release binaries; see set-artifact-retention-policies.
license: MIT
metadata:
  subcategory: retention
  technologies: docker, buildkit, github actions, bazel, ccache, cargo, gradle
  stage: optimize
  level: mid
  environment: ci, developer workstation
  tools: docker, gh, ccache, bazel
  outputs: cache inventory with hit rates, size caps, key fixes, monitoring
  related: speed-up-ci-pipelines, set-artifact-retention-policies, write-efficient-dockerfiles, audit-disk-usage-and-reclaim-space, shrink-rust-build-times-and-binaries
  version: '1.0'
  provenance: original
---

# Reduce build cache storage

End state: each cache has a size limit and a measured benefit, caches that do not pay for themselves are gone, and warm build time is no worse than before.

## Workflow

1. **Inventory size, hit rate and time saved.** Compare a cold build with a warm one for each cache. Restoring 3 GB that saves 40 seconds of compilation but needs 50 seconds to download is a loss.

   ```bash
   docker system df -v
   docker buildx du
   ccache --show-stats
   gh cache list --sort size_in_bytes --order desc --limit 30
   ```

2. **Fix keys before adding limits.** Most growth in CI comes from keys that change on every commit, so each run stores an almost identical copy. Key on the lock file and toolchain version, use restore prefixes, and save only from the default branch. Pull request caches are readable by that pull request alone, so they crowd out shared entries.
3. **Set the tool's own cap.**

   | Tool | Setting |
   |---|---|
   | BuildKit, custom builder | `reservedSpace`, `maxUsedSpace` and `minFreeSpace` in `buildkitd.toml` GC policy |
   | Docker Engine default builder | `builder.gc` in `daemon.json` |
   | Bazel disk cache | `--disk_cache_gc_max_size` and `--disk_cache_gc_max_age`, which are off by default |
   | ccache | `max_size` |
   | Cargo | Global cache is cleaned automatically since 1.88; `target/` never is |
   | pnpm | `pnpm store prune` on a schedule |

4. **Shrink what goes in.** Leave out debug information in CI (`debug = "line-tables-only"` for Rust dev profiles), do not cache what the package mirror serves as fast, and compress with zstd.
5. **Prefer eviction by last use** to deletion by creation date. A base layer built months ago can be the most valuable entry.
6. **Alert on thrash.** When the eviction rate rises while hit rate falls, the cap is below the working set: raise it or split caches by job. Beyond 10 GB for each repository, GitHub bills for a raised limit.

## Pitfalls

- **`docker system prune -af` in cron** removes images used by jobs that start later and makes every morning cold. Use `docker builder prune --filter until=168h`, or the GC policy.
- **BuildKit `RUN --mount=type=cache` contents are not exported** by registry or GitHub cache backends. They help on persistent builders only, and on ephemeral runners such a cache is always empty.
- **`mode=max` exports every intermediate stage.** It can be several times larger than `mode=min`. Compare hit rates before keeping it.
- **Pruning while builds run** can invalidate layers in use or produce odd "not found" errors. Rely on the built-in collector, or drain the runner.
- **Shared caches writable by untrusted pull requests** enable poisoning. Restrict writes to trusted branches; smaller caches are a welcome side effect.
- **Deleting a cache to cure a wrong build** hides an incomplete key. Find the missing input first.

## Verify

- Median and 90th percentile duration of warm builds over a week, before and after, differ by less than your agreed margin.
- Disk use on a long-lived runner levels off below the cap after several days.
- Change only a source file, only the lock file, and only the compiler: each rebuilds what it should and reuses the rest.
- A cold build from empty caches still succeeds, on a schedule.

## References

- [Docker build garbage collection](https://docs.docker.com/build/cache/garbage-collection/)
- [GitHub Actions dependency caching reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)
- [Bazel remote and disk caching](https://bazel.build/remote/caching)
- [ccache manual](https://ccache.dev/manual/latest.html)
