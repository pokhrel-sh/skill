---
name: manage-toolchain-versions
description: Pin compilers, runtimes and package managers once per repository and make laptops, editors, CI and Docker agree. Use when CI uses a different Node or Go than developers, when corepack is missing on Node 25 or later, when Go downloads another toolchain unexpectedly, or when .nvmrc, .tool-versions and Dockerfiles disagree.
license: MIT
metadata:
  subcategory: environments
  technologies: mise, node.js, python, go, rust, java
  stage: maintain
  level: mid
  environment: any
  tools: mise, uv, rustup, gradle
  outputs: single version source, drift check, upgrade routine
  related: build-nix-development-environments, configure-dev-containers, design-one-command-local-setup, automate-dependency-updates, make-builds-reproducible
  version: '1.0'
  provenance: original
---

# Manage toolchain versions

End state: each tool's version is written in one file, everything else reads that file or is checked against it, and an upgrade is a one-line pull request.

## Discover

List every place that states a version, then see which ones disagree:

```bash
git grep -nE 'node-version|python-version|go-version|FROM (node|python|golang|rust|eclipse-temurin)|"(engines|packageManager|devEngines)"|^toolchain |requires-python' 
git ls-files | grep -E '(^|/)(\.nvmrc|\.node-version|\.python-version|\.tool-versions|mise\.toml|rust-toolchain(\.toml)?|go\.mod)$'
```

## Decisions

| Ecosystem | Source of truth | Behaviour to know |
|---|---|---|
| Rust | `rust-toolchain.toml` | `rustup` honours it automatically, components and targets included |
| Go | `go` and `toolchain` lines in `go.mod` | A newer line makes Go download that toolchain. Set `GOTOOLCHAIN=local` in CI images to fail instead |
| Python | `.python-version` for the interpreter in use; `requires-python` for the supported range | `uv` reads both and installs the interpreter |
| JVM | Gradle toolchain block | Separate from the JVM that runs Gradle itself |
| Node | `.node-version` or `mise.toml`, plus `packageManager` | Corepack ships with Node 14.19 to 24 and is not included from 25 |
| Several of these | `mise.toml` with a committed `mise.lock` | The lock records exact versions, URLs and checksums where available |

For one language, use its native file. Adopt mise or a similar manager at two or more languages, or when CLIs such as `terraform` must match too.

## Workflow

1. **Pick the file and delete the duplicates.** Where a duplicate cannot go, such as `FROM node:24.x` in a Dockerfile, add a CI step that compares it with the source.
2. **Pin to the patch level** for compilers and runtimes, or keep a range in the config and the exact version in a lock. A bare major gives two developers different builds in the same week.
3. **Point CI at the file**: `node-version-file` in `actions/setup-node`, `go-version-file` in `actions/setup-go`, or `mise install --locked` for everything.
4. **Pin the package manager as well.** Set `packageManager` to an exact version. pnpm and Yarn can switch themselves to it. For npm, add `devEngines.packageManager`, whose `onFail` defaults to `error`. If images relied on `corepack enable`, install the manager explicitly before moving to Node 25 or later.
5. **Make non-interactive shells work.** Shell activation hooks do not run for IDEs, cron, Git hooks started from a GUI, or `docker exec`. Use shims on `PATH` or `mise exec -- COMMAND` there.
6. **Automate upgrades** through the dependency bot, one pull request per tool, with the full test matrix.

## Pitfalls

- **`engines` in package.json does not switch anything.** npm only warns unless `engine-strict` is set.
- **Global installs shadow the pinned tool.** `which -a node` shows the order; Homebrew's copy often wins inside editor terminals.
- **Untrusted config.** mise asks before trusting a new `mise.toml` that can run code. In CI, trust the exact path instead of disabling the prompt globally.
- **Libraries need two numbers**: the version you develop on, and the oldest you support. Test the second in a matrix, or its claim is fiction.
- **End-of-life runtimes** stay pinned because the pin works. Put the date in the file as a comment.

## Verify

- Add a job that prints `node -v`, `go version` and the rest from CI, the built Docker image and the documented local setup, and fails if they differ.
- Change the source file by one patch version on a branch. CI, container and local shell should all follow with no other edit.
- Open the project from the desktop launcher, not a terminal, and check the version in the IDE's run configuration.

## References

- [mise lockfile](https://mise.jdx.dev/dev-tools/mise-lock.html)
- [Go toolchains](https://go.dev/doc/toolchain)
- [Corepack](https://github.com/nodejs/corepack#readme)
- [rustup overrides and toolchain file](https://rust-lang.github.io/rustup/overrides.html#the-toolchain-file)
