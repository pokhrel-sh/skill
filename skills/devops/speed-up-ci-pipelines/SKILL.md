---
name: speed-up-ci-pipelines
description: Cut CI wall-clock time by measuring queue, setup and critical-path time, then fixing caches, sharding and job graphs in that order. Use when builds take too long, developers wait on pull request checks, cache hit rates are low, or CI minutes cost too much. Not for making individual tests faster; see speed-up-slow-test-suites.
license: MIT
metadata:
  subcategory: ci
  technologies: github-actions, gitlab-ci, docker
  stage: optimize
  level: mid
  environment: ci
  tools: gh, jq
  outputs: timing baseline, optimised pipeline, before and after comparison
  related: speed-up-slow-test-suites, configure-remote-build-caching, write-efficient-dockerfiles, reduce-incremental-build-times, design-github-actions-workflows
  version: '1.0'
  provenance: original
---

# Speed up CI pipelines

End state: the slowest chain of dependent jobs is shorter by a measured amount, and the saving holds on cold caches as well as warm ones.

## Discover

Pull a baseline from at least 30 successful runs. One run says nothing, because runner variance is large.

```bash
gh run list --workflow ci.yml --status success --limit 50 \
  --json databaseId,createdAt,startedAt,updatedAt > runs.json
gh run view "$RUN_ID" --json jobs --jq '.jobs[]
  | [.name, ((.completedAt|fromdate) - (.startedAt|fromdate))] | @tsv' | sort -k2 -n
```

Write down four numbers: queue time, setup time (checkout, toolchain, dependency install), critical path, and total billed minutes. They have different fixes, and only the critical path is what a developer waits for.

## Workflow

1. **Queue time first.** If runs wait for runners, faster jobs do not help. Cancel superseded PR runs, then raise concurrency or runner count.
2. **Shorten the critical path, not the biggest job.** Remove `needs:` edges that only express habit. Lint does not have to finish before tests start.
3. **Fix dependency caching.** Key on the lockfile hash and give a prefix fallback. Cache the package manager's download store rather than the installed tree when install scripts or native modules are involved.
4. **Shard the longest test job** by recorded durations, not file count, and stop once setup time exceeds roughly a third of each shard.
5. **Skip unaffected work** using the build graph (Bazel, Nx, Turborepo, Gradle), with a full run on the default branch as the safety net.
6. **Then buy hardware.** A larger runner pays off for compile-bound jobs and does nothing for jobs waiting on the network. Check CPU use during the job before upgrading.

## Decisions

| Observation | Action |
|---|---|
| Restore plus save takes longer than the install it replaces | Delete that cache |
| Hit rate is low although the lockfile rarely changes | Look for eviction: GitHub removes entries unused for 7 days and evicts beyond the repository limit (10 GB by default) |
| Docker layers rebuild every time | `cache-to: type=gha,mode=max`; the default `min` stores only the final stage |
| Many jobs of 20 to 40 seconds | Merge them: each pays for setup, and hosted-runner billing rounds up per job |

## Pitfalls

- **A cache key is write-once.** A static key such as `deps-v1` freezes its first content, and a run that restores it never updates it, so installs drift slower for months.
- **Caches written by a PR are invisible to other PRs.** They are scoped to the merge ref. Unless a default-branch workflow also saves the cache, every new PR starts cold.
- **Two images sharing one BuildKit `gha` scope overwrite each other**, which looks like random misses. Set `scope=` per image and platform.
- **`fetch-depth: 0` on a large repository** can cost more than the build. Try `filter: blob:none` when only history is needed.
- **Retrying flaky tests automatically** hides time inside a green job; count retries in the baseline.

## Verify

- Compare medians and 90th percentiles over 30 or more runs before and after, using the same event type.
- Delete the caches with `gh cache delete --all` in a quiet period and record the cold time. It must stay acceptable, because the first run after each lockfile bump pays it.
- Introduce a deliberate failure in a module the skip logic considers affected, and check it is still caught.

## References

- [Dependency caching reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)
- [BuildKit GitHub Actions cache backend](https://docs.docker.com/build/cache/backends/gha/)
- [Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
