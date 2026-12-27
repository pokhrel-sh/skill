---
name: review-code-for-correctness-risks
description: Review a change for defects that tests and linters miss, by reading for removed behaviour, concurrency, failure paths, data compatibility and deploy order, then reporting findings ranked by severity. Use when asked to review a PR or diff, before merging risky code, or when reviews only yield style comments. Not for preparing your own change; see structure-reviewable-pull-requests.
license: MIT
metadata:
  subcategory: collaboration
  technologies: any
  stage: test
  level: mid
  environment: any
  tools: git, test runner
  outputs: ranked findings with failure scenarios, explicit approve or block decision
  related: structure-reviewable-pull-requests, characterize-legacy-code-before-change, find-broken-object-level-authorization, choose-test-portfolio-by-risk, give-actionable-engineering-feedback
  version: '1.0'
  provenance: original
---

# Review code for correctness risks

End state: each finding names an input or sequence, the wrong result and the line responsible, and the verdict says plainly whether it blocks.

## Workflow

1. **Learn the intent from the ticket first**, then predict which files should change. A missing file (migration, permission check, second client) is a finding that no line in the diff will show you.
2. **Read tests and removed lines before added lines.** Deleted checks, relaxed assertions and changed defaults cause regressions quietly:

   ```bash
   git diff --merge-base origin/main -w --stat
   git diff --merge-base origin/main -- '*test*' '*spec*'
   git log -S'removed_symbol' --oneline        # why was that guard added?
   ```

3. **Open callers of everything whose contract changed.** The diff omits unaffected-looking code that now receives null, a new exception type, a different order or a different unit.
4. **Walk the failure path of each side effect.** For each write, call or publish: what if it fails, times out after succeeding, or runs twice?
5. **Apply the checklist to risky lines only.**
6. **Try to break your best suspicion** by writing a quick test or running the branch. A proven failure ends debate; an unproven one must be phrased as a question.
7. **Report by severity**, blocking items first, and separate taste under "optional".

## What to look for

| Area | Question |
|---|---|
| Concurrency | Is there a check followed by an act that another request can interleave? Is a lock held across I/O? |
| Boundaries | Empty, one, maximum, duplicate, negative, and page end exactly on the limit |
| Data | Can the previous version read what this one writes? Rolling deploys and rollback both need it |
| Queries | New filter without an index? Query inside a loop? `UPDATE` without a limit on a large table? |
| Authorisation | Is ownership checked on the object, not only on the route? |
| Errors | Is something caught and turned into a default that looks like success? |
| Resources | Closed on the error path? Is the timeout set? Is the cache or queue bounded? |
| Time and numbers | Local time, float money, integer overflow, unit mismatch in names |
| Config | Does the default behave safely when the variable is absent in production? |

## Decisions

- Block: data loss, security hole, wrong result on plausible input, irreversible migration, or no way to roll back.
- Request a change, not a block: missing test for the new branch, or missing visibility for a new failure mode.
- Over about 400 lines of logic: ask for a split, or review by commit and state which parts you did not examine.
- Outside your competence (cryptography, locking, tax rules): name the person who should review that file.

## Pitfalls

- **Style comments crowd out defects.** Leave formatting to tools. After five minor remarks the author stops reading.
- **Trusting green CI.** It proves the tests passed, and those tests share the author's assumptions. Check that the new test fails without the change.
- **Reviewing only what is shown.** Collapsed files, lockfiles, generated code and whitespace-hidden hunks get no attention, and lockfiles can carry a swapped registry URL.
- **Vague alarms** such as "this might have race issues" cannot be acted on. Give the interleaving, step by step.
- **Plausible-looking generated code** calls methods that do not exist or ignores a project helper. Look up unfamiliar APIs in the installed version.

## Verify

- Every blocking finding has a concrete trigger that the author can reproduce.
- You could describe the change's rollback without asking.
- Track escaped defects: for each production bug, look at its review and add the missed question to the checklist.

## References

- [Google engineering practices: what to look for](https://google.github.io/eng-practices/review/reviewer/looking-for.html)
- [git diff](https://git-scm.com/docs/git-diff)
