---
name: sunset-repositories-and-packages
description: Retire a repository, library or published package without breaking dependants or leaving hijackable names, tokens and domains behind. Use when a project is abandoned or replaced, when choosing between deprecate, yank, unpublish and archive on npm, PyPI, crates.io or Go, or when archiving old repositories in bulk. Not for retiring a running HTTP API or service.
license: MIT
metadata:
  subcategory: maintenance
  technologies: npm, pypi, go, cargo, github
  stage: maintain
  level: mid
  environment: any
  tools: npm, gh, go, cargo
  outputs: deprecation notice, migration note, access revocation checklist, archived repository
  related: publish-packages-to-npm-and-pypi, manage-open-source-project-governance, split-or-merge-repositories, evaluate-third-party-dependencies, defend-against-malicious-packages
  version: '1.0'
  provenance: original
---

# Sunset repositories and packages

End state: existing builds keep working, anyone who installs or visits is told what to use instead, and no credential, name or domain tied to the project can be taken over.

## Discover

- Internal users: organisation-wide code search for the package name, plus lockfiles, Dockerfiles and CI `uses:` lines.
- External users: registry download counts and dependants. Mirrors and CI inflate downloads, so compare versions; steady installs of one old version are usually a pinned build.
- Everything attached: scheduled workflows, webhooks, deploy keys, documentation domain, container images, trusted publishers.

## Decisions

| Registry | Tells users | Hides a bad release | Remove entirely |
|---|---|---|---|
| npm | `npm deprecate NAME "message"`, shown at install; a fully deprecated package leaves search | Deprecate that version | Unpublish within 72 hours if nothing depends on it. Later only with no dependants, under 300 weekly downloads and a single owner |
| PyPI | Archive the project in its settings. It blocks uploads; installs continue | Yank: skipped unless pinned with `==` | Deletion frees the name for others, so avoid it |
| Go | `// Deprecated:` comment above `module` in `go.mod` | `retract` directive | Not possible; the module proxy keeps copies |
| crates.io | README and description | `cargo yank`: existing lockfiles still work | Rarely available |

Prefer transfer over closure if a trusted maintainer exists. Never hand a popular name to a stranger who offers.

## Workflow

1. **Choose the end state and date**: security fixes only until a date, then archived. Name the replacement, including "none, here is how to do without it".
2. **Write the migration note** with a before and after for the three most used calls.
3. **Ship a final release** that carries the notice in the README and metadata. Go's `Deprecated:` and `retract` take effect only from a *newly tagged higher version*, and package pages show the README of the latest release, so this step comes before archiving.
4. **Deprecate in the registry** with a message that has the replacement and a URL. Keep it in one line.
5. **Tidy the tracker while you still can.** Comment on and close issues and pull requests, because archiving makes everything read-only.
6. **Remove the ability to publish**: delete trusted publishers, revoke tokens, deploy keys, webhooks and CI secrets, and trim the registry owners to a monitored organisation account.
7. **Archive the repository** (`gh repo archive OWNER/REPO`), with the notice as the first line of the README and in the description.

## Pitfalls

- **Letting the domain lapse.** Whoever buys it receives password-reset mail for maintainer accounts at that domain, and serves pages your docs link to. Move the accounts first, and keep the domain for years.
- **DNS pointing at released hosting.** A CNAME to a deleted Pages site or bucket can be claimed by others. Delete the record before the site.
- **Reusing the old repository name.** GitHub redirects after a rename or transfer until a new repository takes that name; then old clones and `uses:` references get the new content.
- **A postinstall banner or a deliberately failing release** breaks strangers' builds. Use the registry's own message.
- **Unpublishing to "clean up".** You cannot undo it, the version number is spent, and dependants fail immediately.
- **Internal packages deleted from the private registry.** An unclaimed public package with that name becomes a dependency confusion target. Reserve the scope.

## Verify

- In an empty project, install the package on npm and check that the warning names the replacement; run `go list -m -u -json MODULE` for Go and look for `Deprecated`.
- Rebuild an old consumer from its lockfile with a cleared cache.
- Attempt a publish with the former CI workflow. It must be refused.
- Six months later, check downloads and code search again before deleting any internal copy.

## References

- [npm unpublish policy](https://docs.npmjs.com/policies/unpublish)
- [PyPI project archival](https://blog.pypi.org/posts/2025-01-30-archival/)
- [Go modules: deprecation and retract](https://go.dev/ref/mod#go-mod-file-module-deprecation)
- [GitHub: archiving repositories](https://docs.github.com/en/repositories/archiving-a-github-repository/archiving-repositories)
