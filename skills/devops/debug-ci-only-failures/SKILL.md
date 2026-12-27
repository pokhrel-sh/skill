---
name: debug-ci-only-failures
description: Find why a build or test fails in CI but passes locally by diffing commit, environment, resources and timing in a fixed order. Use when someone says "works on my machine", a job exits 137 or 143 on the runner only, snapshots or locales differ, or a file is found locally but not in CI. Not for tests that fail at random everywhere; see fix-flaky-tests.
license: MIT
metadata:
  subcategory: ci
  technologies: github-actions, gitlab-ci, docker
  stage: debug
  level: mid
  environment: ci
  tools: gh, docker, git
  outputs: local reproduction, root cause, guard against recurrence
  related: fix-flaky-tests, debug-heisenbugs-and-intermittent-failures, reduce-bugs-to-minimal-reproductions, debug-crashing-containers, design-github-actions-workflows
  version: '1.0'
  provenance: original
---

# Debug CI-only failures

End state: the failure reproduces on demand outside the pipeline, one difference is proven to cause it, and that difference is removed or asserted.

## Workflow

1. **Establish whether it is deterministic.** Re-run the same commit twice. Mixed results send you to timing and flakiness work, not to environment comparison.
2. **Test the same commit.** On a pull request GitHub builds the merge of your head and the base, not your branch. Reproduce it with:

   ```bash
   git fetch origin "pull/$PR/merge" && git checkout --detach FETCH_HEAD
   git clean -ndx
   ```

   The dry-run clean lists untracked and ignored files your laptop depends on. That alone explains many "missing module" failures.
3. **Do a clean clone build** in a new directory with an empty `HOME`: `env -i HOME="$(mktemp -d)" PATH="$PATH" bash -lc './ci/test.sh'`. This removes personal config, global packages and credentials.
4. **Run in the CI image** with the runner's limits: `docker run --rm -it --cpus=2 --memory=4g -v "$PWD":/w -w /w IMAGE bash`. For hosted runners without an image, read the version list linked in the "Set up job" log group.
5. **Compare environments as data.** Print `env | cut -d= -f1 | sort`, tool versions, `nproc`, `ulimit -n`, `locale`, `date +%Z`, `umask` and `df -h` in both places, then diff.
6. **Bisect the difference**: change one item at a time towards CI until the local run fails.
7. **Only then attach to the runner.** `gh run rerun "$RUN_ID" --failed --debug` turns on step debug logs. An interactive tmate session exposes the job's secrets to whoever has the URL, so restrict it to the actor and never use it in a deploy job.

## Decisions

| Symptom | Look at first |
|---|---|
| Module or import not found, file exists | Filename case: macOS and Windows match any case, Linux does not. `git ls-files` shows the stored name |
| Exit 137, no stack trace | Memory. Workers default to the CPU count seen by the runtime, which can be the host's |
| Exit 143 | Something sent SIGTERM: job timeout, or a newer run cancelled this one |
| `git describe` or changed-file detection wrong | Shallow clone, depth 1 by default in `actions/checkout`, 20 in GitLab |
| Off by one day or hour | Runners use UTC |
| Sorting or number format differs | `LANG` is unset or `C.UTF-8` on minimal images |
| Prompt never appears, process hangs | No TTY; the tool waits on stdin |
| Service refuses connection | Service hostname differs: `localhost` for jobs on the runner, the service label for jobs in a container |

## Pitfalls

- **`CI=true` changes tool behaviour.** Jest stops writing new snapshots with `--ci`, some bundlers promote warnings to errors, and `pnpm install` freezes the lockfile. Export `CI=true` locally before suspecting anything exotic.
- **`act` is not the hosted runner.** Its default images lack most preinstalled tools, so a pass or failure there proves little about the real environment.
- **Raising a timeout until it passes** converts a resource problem into a slow, intermittent one.
- **A restored cache can be the culprit.** Run once with a changed cache key before blaming the code.

## Verify

- Applying the single identified difference locally makes the test fail, and reverting it makes it pass.
- The fixed commit passes three consecutive CI runs, one of them with caches bypassed.
- A guard now exists: a pinned version, an explicit `TZ` or worker count, a case-conflict check, or a clean-clone job.

## References

- [Enable debug logging](https://docs.github.com/en/actions/how-tos/monitor-workflows/enable-debug-logging)
- [Hosted runner images and installed software](https://github.com/actions/runner-images)
- [Debugging CI/CD pipelines in GitLab](https://docs.gitlab.com/ci/debugging/)
