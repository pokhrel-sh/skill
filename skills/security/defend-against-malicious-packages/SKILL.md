---
name: defend-against-malicious-packages
description: Reduce exposure to hijacked, typosquatted and dependency-confusion packages with release cooldowns, blocked install scripts, locked installs and scoped registries, and respond when one was installed. Use when news breaks of a compromised npm or PyPI package, postinstall scripts run in CI, pip uses extra-index-url, or an AI assistant suggests an unknown package. Not for ordinary CVEs; see triage-dependency-vulnerabilities.
license: MIT
metadata:
  subcategory: supply-chain
  technologies: npm, pnpm, pip, uv
  stage: maintain
  level: mid
  environment: ci, developer workstation
  tools: npm, pnpm, uv
  outputs: package manager policy, registry configuration, exposure check, response runbook
  related: triage-dependency-vulnerabilities, evaluate-third-party-dependencies, automate-dependency-updates, secure-github-actions, publish-packages-to-npm-and-pypi
  version: '1.0'
  provenance: original
---

# Defend against malicious packages

End state: a freshly published hostile version cannot reach a laptop or runner by default, install-time code runs only for approved packages, and exposure to a named version is answered in minutes.

## Workflow

1. **Install only what the lockfile says** in CI: `npm ci`, `pnpm install --frozen-lockfile`, `uv sync --locked`, `pip install --require-hashes -r requirements.txt`.
2. **Add a release cooldown.** Most hijacked versions are pulled within hours or days, so waiting avoids them.

   | Tool | Setting | Unit and default |
   |---|---|---|
   | npm 11.10+ | `min-release-age` | days, off |
   | pnpm 10.16+ | `minimumReleaseAge` | minutes, off; 1440 from pnpm 11 |
   | uv 0.9.17+ | `exclude-newer` | relative duration such as `7 days`, off |
   | pip 26.1+ | `--uploaded-prior-to` | `P7D` style duration, off |

   Seven days is a reasonable start. Define the exemption path for urgent security fixes at the same time.
3. **Block lifecycle scripts.** npm 12 blocks dependency scripts, git and remote-URL dependencies by default; older npm needs `ignore-scripts=true`. Review pending ones with `npm approve-scripts --allow-scripts-pending` and commit the allowlist.
4. **Close dependency confusion.** Put internal packages under an owned scope mapped to the private registry, and claim the scope publicly.
5. **Give installs less to steal.** Run dependency installation in a CI job with no deploy credentials and restricted egress; pass artefacts to the job that has them.
6. **Check names before adding.** Confirm the repository link, publisher history and download age. Language models invent plausible names, and attackers register them.

## If you may have installed one

1. Search lockfiles in all repositories and branches, artefact caches and developer machines for the exact name and version. Lockfile history matters: `git log --all -S'NAME' -- package-lock.json`.
2. Treat any host that ran the install as compromised, even if the package was later removed.
3. **From a clean machine, revoke tokens that host held**: registry, git, cloud, SSH, CI secrets. Do this before cleaning, but preserve an image first if you need evidence.
4. Look for persistence the token allowed: new workflow files, deploy keys, packages published under your name.

## Pitfalls

- **`pip --extra-index-url` has no priority.** pip considers all indexes and takes the highest version, so a public `99.0` beats your internal `1.4`. Use one proxying index. uv by contrast stops at the first index that has the name.
- **`ignore-scripts` does not stop code that runs on import.** It limits install time only, and a few packages with native builds need an exception.
- **Cooldown and patching pull in opposite directions.** With npm, `audit fix` keeps the vulnerable version if its fix is too new; it warns and exits non-zero.
- **Provenance attests where a package was built, not that it is benign.** A compromised maintainer workflow yields valid provenance.
- **`npx` and `uvx` without a version** fetch the latest at each run, outside your lockfile.

## Verify

- Try to install a version published today in a scratch project; resolution refuses or picks an older one.
- Add a test package with a `postinstall` that writes a file; after `npm ci` the file is absent.
- Time the drill "are we affected by NAME@VERSION" across all repositories.

## References

- [npm config: min-release-age, ignore-scripts, allow-git](https://docs.npmjs.com/cli/v11/using-npm/config)
- [pnpm supply chain security](https://pnpm.io/supply-chain-security)
- [pip install options](https://pip.pypa.io/en/stable/cli/pip_install/)
- [GitHub: npm v12 breaking changes](https://github.blog/changelog/2026-06-24-upcoming-breaking-changes-for-npm-v12/)
