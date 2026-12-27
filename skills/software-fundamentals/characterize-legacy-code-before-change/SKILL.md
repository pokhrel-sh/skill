---
name: characterize-legacy-code-before-change
description: Capture what untested code really does, bugs included, with recorded outputs and seams before modifying it. Use when a function is hundreds of lines with no tests, nobody knows whether an odd branch matters, or a rewrite must match the old output exactly. Not for building a lasting suite after the change; see add-tests-to-untested-legacy-code.
license: MIT
metadata:
  subcategory: refactoring
  technologies: any
  stage: maintain
  level: mid
  environment: any
  tools: test runner, coverage tool, diff
  outputs: golden outputs, input corpus, list of suspected bugs left intact
  related: add-tests-to-untested-legacy-code, refactor-tightly-coupled-modules, use-snapshot-tests-judiciously, run-mutation-testing, decide-rewrite-versus-refactor
  version: '1.0'
  provenance: original
---

# Characterize legacy code before change

End state: a corpus of inputs with recorded outputs that fails when behaviour changes, and a separate list of behaviours that look wrong but are preserved.

## Workflow

1. **Choose the observation point.** Test at the nearest stable boundary around the code (function return, written rows, emitted file, HTTP response). Too deep ties the test to the structure you are about to change.
2. **Harvest inputs from reality.** Sample production requests or rows by distinct combination of key fields, not at random; random sampling returns the common case 500 times. Mask personal data while keeping lengths, nulls and character sets.
3. **Record, do not reason.** Write an assertion that must fail, run it, and paste the actual value:

   ```python
   import json, pathlib
   from legacy import quote

   def test_golden():
       for case in sorted(pathlib.Path("golden").glob("*.in.json")):
           actual = json.dumps(quote(json.loads(case.read_text())), indent=1, sort_keys=True, default=str)
           want = case.with_name(case.name.replace(".in.", ".out."))
           if not want.exists():
               want.write_text(actual)      # first run records; review the diff before committing
           assert actual == want.read_text(), case.name
   ```

4. **Remove nondeterminism at a seam.** Clock, random, ids, environment, network. Prefer the smallest edit that permits substitution: an extra parameter with a default, or an extracted overridable method. These edits are made without tests, so let the IDE do them.
5. **Use branch coverage to find missing inputs**, then add cases until the lines you will edit are covered on both outcomes.
6. **Prove sensitivity.** Mutate the code: flip a comparison, change a constant. If no recorded case fails, coverage was only execution.
7. **Keep a "suspicious" list.** Do not fix as you go. A bug fix and a refactor in one commit cannot be verified by comparison.
8. **Make the change, compare, and delete** golden files that better tests replace.

## Decisions

| Situation | Technique |
|---|---|
| Pure or nearly pure function | Golden corpus as above |
| Writes to a database | Run in a transaction, dump affected rows ordered by key, roll back |
| Replacing the implementation | Run old and new side by side on live traffic; serve the old, log differences |
| Cannot be run in a test at all | Put the new code in a fresh, tested function and call it from the old one |
| Output contains timestamps or ids | Scrub with a normaliser instead of loosening the assertion |

## Pitfalls

- **Auto-recording in CI.** A missing golden file is created and passes. In CI, treat an absent file as a failure.
- **Unordered output.** Set or map iteration and SQL without `ORDER BY` give false differences; sort in the harness, unless order itself matters to callers.
- **Float text.** Compare at the precision that consumers use, or compiler and platform changes look like regressions.
- **Errors are behaviour as well.** Record exception type and message for bad inputs, since callers may match on them.
- **Side effects escape.** The legacy path might send email or charge a card. Block outbound network in the test process first.
- **Shadow comparison of writes** doubles them. Compare intended writes rather than performing both.

## Verify

- Run the suite 20 times, and once in random order, on unmodified code. Any failure means nondeterminism remains.
- Every branch in the region to be edited has a mutation that some case catches.
- After the change, each differing output is explained by an intended item, line by line.

## References

- [ApprovalTests documentation](https://approvaltests.com/)
- [Legacy seams](https://martinfowler.com/bliki/LegacySeam.html)
- [coverage.py branch measurement](https://coverage.readthedocs.io/en/latest/branch.html)
