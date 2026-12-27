---
name: remove-dead-code-safely
description: Prove code is unreachable with static analysis plus production evidence, then delete it in reversible steps including flags, dependencies and tables. Use when unused exports, old endpoints or finished feature flags pile up, a tool reports hundreds of unused symbols, or nobody dares to delete a module. Not for merging near-identical implementations; see consolidate-duplicated-functionality.
license: MIT
metadata:
  subcategory: refactoring
  technologies: typescript, python, go, java, rust
  stage: maintain
  level: mid
  environment: any
  tools: knip, vulture, deadcode, git
  outputs: evidence per candidate, deletion pull requests, deferred data drops
  related: consolidate-duplicated-functionality, manage-feature-flag-lifecycle, onboard-to-unfamiliar-codebase, sunset-repositories-and-packages
  version: '1.0'
  provenance: original
---

# Remove dead code safely

End state: each deletion is backed by a static result and a runtime observation, and one revert restores it.

## Workflow

1. **List candidates statically**, starting from what production runs:

   ```bash
   npx knip --production                      # ignores code used only by tests
   vulture src --min-confidence 80            # unused functions score only 60, so lower this to see them
   go run golang.org/x/tools/cmd/deadcode@latest ./...
   ```

   For Go, `deadcode -whylive=example.com/app/pkg.Func ./...` prints the call path that keeps a function alive. Without `-test`, helpers used only by tests are reported, which is usually what you want to know.
2. **Discount dynamic entry points**: dependency injection, reflection, decorators and plugin registries, serialisation names, template calls, cron definitions, queue message types, SQL that calls functions, and strings assembled at runtime. Search for the bare name in every file type, including YAML and infrastructure code.
3. **Collect runtime evidence** where callers may be outside the repository. Add a counter at the entry, tagged with the caller, and wait for a full business cycle. A quarter-end job or yearly tax export needs more than two weeks of silence.
4. **Rehearse the removal.** For an endpoint, return 410 for short announced windows and see who complains. For an internal function, throw in staging.
5. **Delete in layers**, one pull request each: callers and routes, implementation, tests, configuration, dependency, then data. Rerun the tool after each, because removal exposes the next layer.
6. **Drop data last and separately.** Rename the table, wait, back it up, then drop. This is the only step that `git revert` cannot undo.

## Decisions

| Evidence | Action |
|---|---|
| Unreachable statically, module private, no dynamic loading | Delete now |
| Exported from a published package | Deprecate, remove in the next major |
| Zero traffic over a full cycle | Rehearse, then delete |
| Zero traffic, but it is a failure path (fallback, restore, rollback) | Not dead. Test it instead |
| Flag at 100% for a release or more | Remove flag and losing branch together |
| Tool and team disagree | Add the counter and set a date |

## Pitfalls

- **Tests keep corpses alive.** Coverage shows 95% on a function whose only caller is its test. Analyse the production graph.
- **Import side effects.** A module with no used exports may register a handler or polyfill when imported. Check for top-level calls before removing the import.
- **Rolling deploys and queues.** Old message types and old clients exist after the producer is gone. Keep the consumer until the queue, its retries and its dead-letter queue are empty; for mobile, until the last supported version is retired.
- **Commented-out code** is not a backup. Git is; mention the removal commit in the ticket instead.
- **One giant cleanup** cannot be reverted for a single mistake. Prefer many small deletions.
- **Generated and vendored directories** flood reports; exclude them first.

## Verify

- Build and run every deployable, not just the unit tests; include the worker, CLI and migration images.
- Compare the route table or bean list before and after; the difference must equal the intended list.
- After deploy, watch 404 and 410 rates, unknown-message counts and class-loading errors for one cycle.
- Dependency count or artefact size fell, if you expected it to.

## References

- [Knip production mode](https://knip.dev/features/production-mode)
- [Go deadcode command](https://pkg.go.dev/golang.org/x/tools/cmd/deadcode)
- [Vulture: confidence and whitelists](https://github.com/jendrikseipp/vulture)
