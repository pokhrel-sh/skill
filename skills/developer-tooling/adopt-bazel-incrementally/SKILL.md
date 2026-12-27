---
name: adopt-bazel-incrementally
description: Introduce Bazel to an existing codebase one subtree at a time with bzlmod, generated BUILD files and a parallel old build. Use when deciding whether Bazel is worth it, when a WORKSPACE file stops working on Bazel 9, when cc_library or java_library is "not defined", or when adding a BUILD file makes a glob lose files. Not for cache servers; see configure-remote-build-caching.
license: MIT
metadata:
  subcategory: monorepo
  technologies: bazel, starlark, go, java, c++
  stage: migrate
  level: staff
  environment: any
  tools: bazel, bazelisk, gazelle
  outputs: MODULE.bazel, migrated subtree, adoption decision with exit criteria
  related: configure-remote-build-caching, structure-javascript-monorepos, reduce-incremental-build-times, make-builds-reproducible, split-or-merge-repositories
  version: '1.0'
  provenance: original
---

# Adopt Bazel incrementally

End state: one valuable subtree builds and tests under Bazel in CI, the rest is untouched, and there is a measured reason to continue or stop.

## Decisions

| Signal | Lean |
|---|---|
| Several languages with generated code crossing between them | Bazel |
| CI is slow because everything reruns, and the graph is wide | Bazel, or a lighter affected-task runner if it is all JavaScript or all Gradle |
| One language whose native tool already caches well | Stay |
| Nobody can own the build for a year | Stay; an unowned Bazel setup is worse than what you have |

## Workflow

1. **Start on bzlmod and a current LTS.** Bazel 9 removed the WORKSPACE code entirely, and Bazel 7's support ends in December 2026. Pin the version in `.bazelversion` and let Bazelisk fetch it.
2. **Pick the first subtree** near the leaves of the dependency graph, with slow tests, frequent changes and a willing team. Avoid the frontend bundle and mobile apps as pilots; their rulesets need the most work.
3. **Declare dependencies** in `MODULE.bazel`, taking versions from the Bazel Central Registry. Reuse the existing lockfiles through each ruleset's extension (`go_deps`, `pip`, `maven`, `npm`), so that both builds resolve the same third-party versions.

   ```text
   module(name = "acme")
   bazel_dep(name = "rules_go", version = "VERSION")
   bazel_dep(name = "gazelle", version = "VERSION")
   go_deps = use_extension("@gazelle//:extensions.bzl", "go_deps")
   go_deps.from_file(go_mod = "//:go.mod")
   ```

4. **Generate BUILD files** with Gazelle or the ruleset's equivalent, and fail CI when they are stale. Hand-maintained dependency lists are what makes teams revolt.
5. **Run both builds in CI**, and compare test counts and artefact contents, not only colour. The old build stays authoritative until the subtree has been stable for a fixed period you chose in advance.
6. **Switch developers last**, once IDE import, debugging and single-test runs work. Then delete the old build files of that subtree, or they will diverge.
7. **Lock down**: commit `MODULE.bazel.lock` and run CI with `--lockfile_mode=error`.

## Pitfalls

- **Adding a BUILD file in a subdirectory shrinks the parent.** `glob()` does not cross package boundaries, so those files vanish from the parent target without an error. Export them from the new package.
- **`name 'cc_library' is not defined` on Bazel 9.** Built-in language rules moved out and automatic loading is off. Add `load("@rules_cc//cc:defs.bzl", "cc_library")`; `buildifier --lint=fix` can insert many of these.
- **It passes in Bazel on macOS and fails on Linux.** Sandboxing differs by platform, so undeclared inputs slip through. Treat Linux CI as the judge.
- **Tests that write to the source tree, use the network or rely on the working directory** break under sandboxing. Use `TEST_TMPDIR` and runfiles. Tag true exceptions with `requires-network` rather than disabling the sandbox.
- **Wrapping the old build in one `genrule`** gives a single uncacheable node and none of the benefit.
- **`bazel clean` as a habit** hides missing dependencies. If it fixes a build, there is an undeclared input to find.

## Verify

- `bazel test //SUBTREE/... ` twice: the second run reports every test as `(cached)`.
- Change one leaf file. `bazel query 'rdeps(//..., //path:target)'` should match the set that rebuilt.
- Build from a clone at a different path, and compare output digests.
- Compare median pull-request time for the subtree over two weeks against the old build, with the hours spent. Continue only if it clears the threshold you set at the start.

## Rollback

While both builds run, leaving means deleting the Bazel files and one CI job. After step 6 it means restoring the old build from history, so do not remove it for several subtrees at once.

## References

- [Bzlmod migration guide](https://bazel.build/external/migration)
- [Bazel 9 release notes](https://blog.bazel.build/2026/01/20/bazel-9.html)
- [Bazel release support matrix](https://bazel.build/release)
- [Gazelle](https://github.com/bazel-contrib/bazel-gazelle)
