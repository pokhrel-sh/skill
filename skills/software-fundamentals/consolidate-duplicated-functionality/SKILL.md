---
name: consolidate-duplicated-functionality
description: Decide which duplicated implementations truly represent one rule, expose their differences with shared inputs, and merge callers onto one owner without flag-ridden helpers. Use when the same validation, formatter or client exists in several places, a bug was fixed in one copy only, or a shared utility has grown boolean parameters. Not for deleting unused code; see remove-dead-code-safely.
license: MIT
metadata:
  subcategory: refactoring
  technologies: any
  stage: maintain
  level: mid
  environment: any
  tools: jscpd, git, test runner
  outputs: divergence table, single implementation, migrated callers, guard against new copies
  related: remove-dead-code-safely, characterize-legacy-code-before-change, choose-composition-over-inheritance-refactors, write-codemods-with-ast-tools
  version: '1.0'
  provenance: original
---

# Consolidate duplicated functionality

End state: one implementation per business rule with a named owner, known differences either removed by decision or kept as explicit inputs, and all old copies gone.

## Discover

- `npx jscpd --min-tokens 50 --reporters console src` finds token-level clones. That mode misses four different ways of computing one discount, so also search by domain words, constants (`0.0825`), regex literals and error text.
- For each clone pair check history: `git log --oneline -- FILE_A FILE_B`. Fixes applied to both show a real shared rule. Independent edits suggest coincidence.

## Decisions

Ask one question: **if this rule changes, must every copy change on the same day?**

| Answer | Do |
|---|---|
| Yes, a copy left behind is a bug | Merge |
| No, they look alike today for different reasons | Leave them and say so in a comment |
| Yes, but in separately deployed services | Merge only the data or schema, or publish a versioned package; a shared library couples releases |
| Two copies, still moving | Wait. A third use shows which parts vary |

## Workflow

1. **Build a divergence table.** Run every implementation over one input set and print only the rows where they disagree:

   ```python
   def divergence(impls: dict, inputs):
       for value in inputs:
           results = {}
           for name, fn in impls.items():
               try:
                   results[name] = repr(fn(value))
               except Exception as exc:
                   results[name] = type(exc).__name__
           if len(set(results.values())) > 1:
               yield value, results
   ```

   Include null, empty, whitespace, negative, Unicode, very long and boundary values.
2. **Take each disagreement to the owner of the rule.** It is either a bug in one copy or a requirement that nobody wrote down. Do not settle it by choosing the newest code.
3. **Write the survivor with a name from the domain** and place it with the rule's owner, not in `utils`.
4. **Migrate copy by copy.** First make the old function delegate to the new one, release, then inline it at the callers. Behaviour changes ship separately from pure moves.
5. **Express real variation as data or a passed function.** If a parameter is only ever a literal at each call site, those are two functions.
6. **Block regrowth** with a lint rule banning the old import or pattern, or a clone threshold in CI that can only go down.

## Pitfalls

- **Merging by adding booleans.** `format(x, true, false, true)` is four functions sharing a file. When a merged helper needs a third flag, inline it back into its callers, delete unused branches in each, and look again.
- **Silent precision or locale differences.** Two money or date formatters often agree on test data and differ for rounding ties, time zones or non-English locales.
- **Validation copies are sometimes layered on purpose.** Client and server checks both exist: one for feedback, one for safety. Share the schema, never remove the server's.
- **Pulling a shared helper downward** can create a dependency from a low-level package on a high-level one. Check the import direction before choosing the home.
- **Similar tests** are cheap duplication. Merging them into helpers with branches makes failures unreadable.
- **Shared types across services** force lockstep deployment as soon as one field becomes required.

## Verify

- The divergence script shows no differences between survivor and old copies, except the rows approved in step 2.
- Change the rule once in the survivor and confirm that every affected screen or job reflects it.
- Search for the distinctive constant or regex: one hit outside tests.
- `git log` on the survivor shows no new boolean parameters after a few months.

## References

- [jscpd configuration](https://jscpd.dev/getting-started/configuration)
- [The wrong abstraction, Sandi Metz](https://sandimetz.com/blog/2016/1/20/the-wrong-abstraction)
