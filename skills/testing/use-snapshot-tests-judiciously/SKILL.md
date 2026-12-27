---
name: use-snapshot-tests-judiciously
description: Decide where snapshot or approval tests help, keep them small and reviewable, and stop reflexive updates from approving regressions. Use when snapshot diffs are thousands of lines, people run -u without looking, snapshots contain dates or generated ids, obsolete snapshots pile up, or CI writes new snapshots and passes. Not for pixel comparison; see test-visual-regressions.
license: MIT
metadata:
  subcategory: unit
  technologies: jest, vitest, javascript
  stage: test
  level: mid
  environment: node
  tools: jest, vitest, eslint
  outputs: snapshot policy, scrubbing serializer, reduced snapshot files, ci settings
  related: test-visual-regressions, write-behavior-focused-unit-tests, structure-jest-and-vitest-suites, characterize-legacy-code-before-change
  version: '1.0'
  provenance: original
---

# Use snapshot tests judiciously

End state: each remaining snapshot is short enough to be read in review, contains nothing volatile, and cannot be created or changed by CI.

## Decisions

| Output | Use |
|---|---|
| Text whose exact form is the contract: generated code, SQL, CLI help, error formatting | Snapshot, in a file with its real extension |
| A small structure, under about 20 lines | Inline snapshot, so that the expectation sits beside the call |
| Rendered component tree | Two or three explicit assertions on role, name and state |
| API response | Schema or contract check, plus explicit assertions on the fields that matter |
| Unknown behaviour of old code | Temporary snapshot, deleted when intent is known |
| Anything where you can state the rule | A normal assertion. A snapshot records *what*, never *why* |

The question for review: would a colleague seeing this diff know whether it is a bug? If not, the snapshot has no value however often it changes.

## Workflow

1. **Measure the current state.** Count lines per `.snap` file, and look in history for commits that changed snapshots along with source: `git log --oneline -- '*.snap' | wc -l`. Files updated in nearly every commit detect nothing.
2. **Lock CI.** Pass `--ci` to Jest explicitly: it is inferred from the environment, and inside a container that does not receive the `CI` variable a missing snapshot is written and the test passes. Vitest 4.1 and later resolve to `update: 'none'` when `CI` is set and then fail on missing, mismatched and obsolete entries. Jest reports obsolete snapshots but does not fail on them.
3. **Snapshot a projection**, not the whole object: `expect(pick(order, ['status', 'lines'])).toMatchInlineSnapshot()`. Unrelated fields then cannot break it.
4. **Handle volatile values explicitly.**

   ```ts
   expect(user).toMatchSnapshot({
     id: expect.any(String),
     createdAt: expect.any(Date),
   })
   ```

   Property matchers apply to objects. For text, register a serializer with `expect.addSnapshotSerializer` that replaces UUIDs, absolute paths and class-name hashes. Keep the replacement distinct per value (`<id-1>`, `<id-2>`), or you lose the ability to see that two ids were swapped.
5. **Use real files for real formats** in Vitest with `await expect(css).toMatchFileSnapshot('./out/button.css')`. Editors highlight the diff, and tools can parse the file.
6. **Cap the size** with ESLint: `jest/no-large-snapshots` (50 lines by default; set `inlineMaxSize` lower).
7. **Put snapshot updates in their own commit** with a sentence on why each changed.

## Pitfalls

- **`-u` after a refactor updates every failing file**, including one that failed because of an actual bug. Limit it with a path and `-t`, then read the diff.
- **Renaming a test orphans its entry and records a fresh one.** The old expectation vanishes without a comparison. Check that a rename commit has only key changes in the `.snap` file.
- **Empty output recorded.** A component that rendered `null` because a provider was missing gives a stable, permanently green snapshot. Search for `` `null` `` and `""` entries.
- **Shallow or mocked children.** The snapshot shows `<mock-child />` and never changes when the child breaks.
- **Library upgrades** reformat all output. Upgrade the printer or DOM library in a change with no source edits.
- **Unordered collections** alternate between runs. Sort in the projection.

## Verify

- With `CI=true`, delete one snapshot entry. The run fails instead of recreating it.
- Break a visible behaviour, such as a disabled state. The diff is under ten lines and shows it plainly.
- Run the suite twice on different days and machines with no diff.
- Snapshot line count in the repository falls, and the share of source commits that touch `.snap` files falls with it.

## References

- [Jest snapshot testing](https://jestjs.io/docs/snapshot-testing)
- [Vitest snapshot guide](https://vitest.dev/guide/snapshot)
- [eslint-plugin-jest no-large-snapshots](https://github.com/jest-community/eslint-plugin-jest/blob/main/docs/rules/no-large-snapshots.md)
