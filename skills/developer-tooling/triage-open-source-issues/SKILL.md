---
name: triage-open-source-issues
description: Run a sustainable triage routine for a public issue tracker with forms, a small label set, reproduction requests and humane closing rules. Use when hundreds of issues sit unlabelled, when a stale bot angers users, when maintainers burn out on support questions, or when reports lack versions and steps. Not for judging a single bug's severity; see triage-bug-reports.
license: MIT
metadata:
  subcategory: maintenance
  technologies: github
  stage: maintain
  level: mid
  environment: github
  tools: gh, github actions
  outputs: issue forms, label scheme, triage rota and saved searches
  related: triage-bug-reports, manage-open-source-project-governance, reduce-bugs-to-minimal-reproductions, sunset-repositories-and-packages
  version: '1.0'
  provenance: original
---

# Triage open source issues

End state: every new issue gets a first answer within a promised time, each open issue has a next action and someone responsible for it, and the total is one the maintainers can actually read.

## Workflow

1. **Set the promise by capacity.** Decide the hours per week available, and publish what that buys, such as "first reply within a week, no promise on fixes".
2. **Stop the inflow of unusable reports.** Use issue forms with required fields for version, environment and reproduction, set `blank_issues_enabled: false`, and add `contact_links` that send questions to Discussions and vulnerabilities to private reporting.
3. **Use one state label per issue**: `needs-triage`, `needs-info`, `needs-repro`, `confirmed`, `accepted`. Add type and area. More than about twenty labels means nobody applies them consistently.
4. **Work the queue from saved searches**, newest first for responses, most wanted first for planning:

   ```bash
   gh issue list --search 'is:open no:label sort:created-desc'
   gh issue list --search 'is:open label:needs-info updated:<2026-01-01'
   gh issue list --search 'is:open sort:reactions-+1-desc' --limit 20
   ```

5. **Decide in one pass** which of five outcomes applies: answer and close, ask for one specific thing, confirm with a reproduction, accept as wanted, or decline with a reason. Reopening a tab without deciding is where the hours go.
6. **Clear an old backlog by announcement.** Post the plan, close what predates the oldest supported version with an invitation to reopen on the current one, and keep anything with a reproduction or many reactions.
7. **Rotate.** One person per week, with a written end to the duty.

## Decisions

| Case | Do |
|---|---|
| Feature request that does not fit | Say no now, and explain the scope. "Maybe later" costs every future reader |
| Popular request nobody will build | Leave it open as `help wanted`, with design constraints written down |
| Duplicate | Close the thinner one, and copy its unique detail to the survivor |
| Security report in public | Move it to a private advisory, then minimise the details. Assume it has been read already |

## Pitfalls

- **A stale bot on confirmed bugs** hides real defects and tells reporters their work was wasted. Limit it to issues waiting for the reporter (`only-labels: needs-info`).
- **`actions/stale` acts on pull requests as well** and handles 30 operations per run by default, so a large backlog takes weeks and closes in odd batches. Start with `debug-only: true`.
- **`Fixes #123` closes nothing** when the pull request targets a branch other than the default. Release-branch projects need a manual step.
- **Asking for "more info"** gets silence. Ask for the exact command and paste a template to fill in.
- **Confirming from the description alone.** `confirmed` should mean that a maintainer or a second user reproduced it on a named version.
- **Arguing with an abusive reporter.** Point to the code of conduct, lock and move on. Temporary interaction limits exist for pile-ons.

## Verify

- `gh issue list --search 'is:open no:label'` is empty at the end of each rotation.
- Track the median time to first maintainer reply and the number of open issues per state each month. The raw open count alone rewards closing.
- Sample ten issues closed last month: would the reporter understand why?
- Submit a report through your own form from an account without access, and see how long it takes.

## References

- [GitHub issue forms](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/configuring-issue-templates-for-your-repository)
- [actions/stale options](https://github.com/actions/stale#all-options)
- [Open Source Guides: maintaining](https://opensource.guide/best-practices/)
