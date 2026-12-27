---
name: split-or-merge-repositories
description: Decide whether code belongs in one repository or several using co-change data, then move it with history intact. Use when one feature needs four coordinated pull requests, when a team wants its own repo, when importing a repository into a monorepo, or when extracted history might expose secrets. Not for package layout inside a JavaScript monorepo; see structure-javascript-monorepos.
license: MIT
metadata:
  subcategory: monorepo
  technologies: git, github
  stage: migrate
  level: senior
  environment: any
  tools: git, git filter-repo, gitleaks
  outputs: co-change analysis, decision record, migrated repository with history
  related: structure-javascript-monorepos, adopt-bazel-incrementally, remove-leaked-secrets-from-repositories, sunset-repositories-and-packages, choose-git-branching-strategy
  version: '1.0'
  provenance: original
---

# Split or merge repositories

End state: a decision backed by how the code actually changes, and a move after which blame, tags and CI still work and the old location points to the new one.

## Decisions

Measure before arguing. Over the last six months, count the changes that needed linked pull requests across repositories, or, inside one repository, the share of commits touching both halves.

| Evidence | Direction |
|---|---|
| Frequent coordinated changes, version bumps that only carry internal code | Merge |
| Few shared commits, separate owners, separate release dates | Split is safe |
| Different access rules: open source against private, regulated against not | Split; read access is per repository on common hosts |
| Builds are slow, or CI runs everything | Neither. Fix affected-only builds first |
| A team wants autonomy | Try code ownership rules and separate pipelines before splitting |

A split turns every internal interface into a versioned contract. If nobody will publish, version and support it, do not split.

## Workflow

### Merge B into A

1. Rewrite a **fresh clone** of B so its files sit in a subdirectory and its tags cannot collide:

   ```bash
   git clone "$URL_B" b-rewrite && cd b-rewrite
   git filter-repo --to-subdirectory-filter services/b --tag-rename '':'b-'
   ```

2. In A: `git remote add b ../b-rewrite && git fetch b --tags && git merge --allow-unrelated-histories b/main`. Land it as a real merge commit. A squash discards the history you just prepared.
3. Merge or close B's open pull requests first. They cannot follow, because every commit ID changed.
4. Move CI, ownership rules, secrets and deploy keys, then archive B with a pointer.

### Split a directory out

1. In a fresh clone, list former locations as well, or history stops at the last rename:

   ```bash
   git log --follow --name-only --format= -- libs/geo/main.go | sort -u
   git filter-repo --path libs/geo/ --path old/geo/ --path-rename libs/geo/:
   ```

2. **Scan the result's full history** for secrets and private data before the first push, above all if the new repository will be public.
3. Publish version 1 of the package and switch the original to consume it *while the directory still exists*. Delete the directory in a later change.

## Pitfalls

- **Commit links die.** Rewritten SHAs break references in issues, changelogs and deploy records. Keep `.git/filter-repo/commit-map` with the new repository.
- **Required checks hang on "Expected, waiting for status"** after adding path filters. A workflow skipped by `paths` never reports. Let the workflow start and skip its jobs with `if`, which counts as success.
- **CODEOWNERS and CI globs do not get prefixed.** Merge them by hand; the last matching pattern wins, so order matters.
- **Large files arrive with the history.** Run `git filter-repo --analyze` first. Dropping old binaries is cheap now and disruptive later.
- **Deploy tooling keyed on repository name** (OIDC trust policies, registry paths, webhooks, trusted publishers) fails at the next release, not on migration day. List those integrations beforehand.

## Verify

- `git log --follow` and `git blame` on five old files reach authors from before the move.
- Commit count in the new location matches the original for those paths, allowing for dropped empty commits.
- Build and deploy to staging from the new location before the old one is frozen.
- Three months later, repeat the co-change measurement.

## Rollback

Keep the old repository writable but announced as frozen until one release has shipped from the new place, then archive it. Going back later means replaying new commits with `git format-patch --relative`.

## References

- [git filter-repo manual](https://htmlpreview.github.io/?https://github.com/newren/git-filter-repo/blob/docs/html/git-filter-repo.html)
- [GitHub: troubleshooting required status checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)
- [git merge](https://git-scm.com/docs/git-merge)
