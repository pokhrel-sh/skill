---
name: remove-leaked-secrets-from-repositories
description: Respond to a credential committed to git by revoking it first, checking for misuse, then rewriting history only when justified and blocking recurrence. Use when a push contains an API key, .env or private key, GitHub secret scanning sends an alert, a repository is about to be open-sourced, or someone deleted the file in a new commit and thinks it is gone. Not for running a secret store; see manage-cloud-secrets-and-rotation.
license: MIT
metadata:
  subcategory: supply-chain
  technologies: git, github
  stage: operate
  level: mid
  environment: git hosting
  tools: git, git-filter-repo, gitleaks
  outputs: revocation record, misuse review, cleaned history, push protection
  related: manage-cloud-secrets-and-rotation, recover-lost-git-work, investigate-security-incidents, secure-github-actions, rotate-cryptographic-keys
  version: '1.0'
  provenance: original
---

# Remove leaked secrets from repositories

End state: the credential is dead, its use since exposure has been reviewed, and history was rewritten only if something in it cannot be revoked.

## Workflow

1. **Revoke or rotate now, before touching git.** Public repositories are scraped within minutes. A deleting commit leaves the value in history. If rotation would break production, issue the replacement, deploy it, then kill the old one the same hour.
2. **Establish the exposure window** from the push time, not the commit date, and note visibility, forks, mirrors, CI logs, container layers and package tarballs that carried the file.
3. **Review use of the credential** in the provider's audit log for that window: unfamiliar addresses, new users or keys, regions you never use. Any hit turns this into an incident.
4. **Scan for siblings.** One leaked key usually sits next to others.

   ```bash
   gitleaks git --log-opts="--all" --redact .
   ```

5. **Decide on a rewrite** using the rules below. If you go ahead, work in a fresh clone with git-filter-repo 2.47 or later:

   ```bash
   git filter-repo --sensitive-data-removal --invert-paths --path config/prod.env
   git filter-repo --sensitive-data-removal --replace-text ../replacements.txt
   grep -c '^refs/pull/.*/head$' .git/filter-repo/changed-refs
   git push --force --mirror origin
   ```

   Run only the filter you need. Check the count of affected pull requests before the push, which is the irreversible step. Failures on `refs/pull/*` are expected on GitHub because those refs are read-only.
6. **Ask the host to purge.** GitHub Support needs the repository, the number of affected pull requests and the "First Changed Commit(s)" line printed by the tool. Without that, the old commit stays reachable by hash and through pull request views.
7. **Have every clone replaced**, or branches rebased. One merge from an old clone restores the secret.
8. **Prevent recurrence** with push protection on the server and a pre-commit hook as convenience. Hooks can be skipped; the server check cannot.

## Decisions

- **Revocable credential, already rotated**: usually do not rewrite. The cost (new hashes, lost signatures, broken pull request diffs, a team-wide re-clone) buys nothing against a dead key.
- **Personal data, customer content, proprietary algorithm or a secret embedded in shipped devices**: rewrite and request a purge, since it cannot be revoked.
- **Going open source from a private repository**: publish a fresh repository from a clean snapshot instead of laundering years of history.

## Pitfalls

- **Forks keep the objects** and the host will not delete them for you. The rewrite cannot be called complete on a public repository.
- **Pasting the secret into a search command** puts it in shell history and possibly in CI output. Search by a short prefix or by path.
- **Replaced values in renamed files.** `--path` matches the exact path; list every former name.
- **Base64 or split strings** evade scanners. Kubernetes Secret manifests are the common example.
- **AWS key deactivated, sessions alive.** Temporary credentials already minted from it keep working until they expire unless access is explicitly denied.

## Verify

- Call the provider with the old credential and record the authentication failure.
- From a new clone, `git log --all --oneline -- PATH` is empty and the scanner reports nothing.
- Fetch the old commit URL while signed out; it returns 404 after the purge.
- Push a provider-documented test token to a scratch branch and see it refused.

## References

- [GitHub: removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)
- [git-filter-repo](https://github.com/newren/git-filter-repo)
- [GitHub push protection](https://docs.github.com/en/code-security/secret-scanning/introduction/about-push-protection)
