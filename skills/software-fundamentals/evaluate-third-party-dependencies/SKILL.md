---
name: evaluate-third-party-dependencies
description: Decide whether to add a library by checking need, transitive weight, maintenance signals, install-time behaviour, licence and exit cost before it enters the lockfile. Use when someone proposes a new package, an assistant suggests an unfamiliar package name, two libraries compete, or a tiny helper brings in dozens of transitive packages. Not for known CVE handling; see triage-dependency-vulnerabilities.
license: MIT
metadata:
  subcategory: dependencies
  technologies: npm, python, go, rust, java
  stage: design
  level: mid
  environment: any
  tools: package manager, scorecard
  outputs: adopt or reject note, pinned version, wrapper decision
  related: triage-dependency-vulnerabilities, audit-software-license-compliance, defend-against-malicious-packages, vendor-or-fork-dependencies-responsibly, analyze-build-versus-buy
  version: '1.0'
  provenance: original
---

# Evaluate third-party dependencies

End state: a short note that says why the package is worth its cost, what it brings along and how you would leave, or a rejection with the alternative.

## Workflow

1. **Price the alternative.** Check the standard library and what the lockfile already contains. If the needed part is under about 50 lines without security or parsing subtleties, write it. Never write your own cryptography, time zone data, HTML sanitiser or Unicode handling.
2. **Confirm identity.** Reach the package from the project's own site or repository, not from a search or a generated snippet. Invented and misspelled names get registered by attackers precisely because assistants and people repeat them.
3. **Measure what arrives**, in a scratch project:

   ```bash
   npm view PACKAGE time.modified maintainers dependencies license repository.url
   npm install --ignore-scripts PACKAGE && npm ls --all | wc -l
   npm query ':attr(scripts, [postinstall])' | jq -r '.[].name'     # runs code at install
   pip download --no-deps PACKAGE && unzip -l ./*.whl
   cargo tree -p PACKAGE --edges normal
   ```

4. **Read maintenance as a trend.** Look at release cadence, time to close security issues, number of people with publish rights, and response to the last breaking platform change. `scorecard --repo=github.com/OWNER/REPO --show-details` collects several of these.
5. **Read the source on your path**, and the ten most-commented open issues. Look for network access, dynamic evaluation, global patching and swallowed errors.
6. **Test the unhappy path**: malformed input, timeout, cancellation, concurrency, your actual runtime and bundler.
7. **Choose the containment.** Wrap it when it appears in many files and has rivals (HTTP client, queue, storage). Use it directly when it is a framework or a de facto standard.
8. **Record and pin**, with an owner and an exit plan.

## Decisions

| Signal | Reading |
|---|---|
| No commits for two years, small and complete, no dependencies | Often fine; finished software |
| No commits for two years, parses untrusted input or tracks a platform | Reject |
| One maintainer, heavily used | Acceptable if you could vendor it |
| Published artefact differs from the tagged source | Reject until explained |
| Needs an install script, native build or binary download | Requires a stated reason and a check in CI and Alpine or ARM |
| Release under a few days old | Wait. Many malicious releases are found within days |

## Pitfalls

- **Download counts are inflated** by CI and by transitive use. They show exposure, not quality.
- **Types packages and peer dependencies** multiply upgrade work: `@types/x` may lag behind `x` by a major version.
- **Dev dependencies run with your credentials.** Build plugins and test tools execute on laptops and CI with tokens present, so review them equally.
- **Lockfiles do not protect consumers of a library.** Your published package's users resolve your ranges afresh.
- **Tree-shaking claims.** Check the actual bundle difference; packages without `sideEffects: false` or with CommonJS output often arrive whole.

## Verify

- The lockfile diff contains only packages named in the note.
- CI installs with scripts disabled, or with an explicit allow-list.
- Swap the library for a stub behind its wrapper; the application still compiles.
- A calendar entry or bot checks the package again at the next major version.

## References

- [OpenSSF: concise guide for evaluating open source software](https://best.openssf.org/Concise-Guide-for-Evaluating-Open-Source-Software)
- [OpenSSF Scorecard](https://github.com/ossf/scorecard)
- [npm query selectors](https://docs.npmjs.com/cli/v11/using-npm/dependency-selectors)
