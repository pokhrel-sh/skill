---
name: write-behavior-focused-unit-tests
description: Write unit tests that assert observable outcomes, survive refactoring and are able to fail, avoiding assertions that can never go red. Use when tests break on every rename, a test passed although the feature was broken, tests assert that methods were called, or a reviewer asks what a test proves. Not for choosing the kind of test double; see choose-mocks-fakes-and-stubs.
license: MIT
metadata:
  subcategory: unit
  technologies: any, pytest, jest, junit
  stage: test
  level: junior
  environment: any
  tools: test runner, linter
  outputs: outcome-based tests, each seen failing once
  related: choose-mocks-fakes-and-stubs, structure-pytest-fixtures, structure-jest-and-vitest-suites, write-property-based-tests, run-mutation-testing
  version: '1.0'
  provenance: original
---

# Write behavior-focused unit tests

End state: each test names one rule of the system, fails when that rule is broken, and is indifferent to how the code is arranged.

## Workflow

1. **State the rule as a sentence with a condition and a result**, and use it as the name: `rejects_refund_after_30_days`. If the name needs "and", split it. If it can only be `test_process`, you have not chosen a behaviour.
2. **Call what callers call.** Test through the public function or class that others depend on. Reaching for a private method signals that a second unit wants to exist.
3. **Assert on results in this order of preference**: returned value, state visible through the public API, then a message sent to something outside the process. Assert a call only when the call *is* the outcome, such as an email sent once.
4. **Choose inputs at the edges of the rule**: day 30 and day 31, not day 5 and day 200. Boundary mistakes make up most surviving defects in conditionals.
5. **Watch it fail.** Break the production line (invert the comparison, return early) and run the test. If it stays green, it proves nothing. This takes ten seconds and beats any review comment.
6. **Keep literal expectations.** Write `assert total == 107`, not `assert total == price * (1 + TAX)`. Recomputing the formula copies the bug into the test.
7. **Repeat setup if that makes the cause visible.** The value that matters to the outcome must appear in the test body, not three helpers away.

## Assertions that cannot fail

| Code | Why it stays green |
|---|---|
| `assert (total == 5, "wrong total")` | A non-empty tuple is truthy |
| `return total == 5` in pytest | Only a `PytestReturnNotNoneWarning`; the test passes |
| `with pytest.raises(Exception):` | Also satisfied by a typo's `TypeError` or `NameError`. Name the type and add `match=` |
| Extra lines after the raising call inside `raises` | Never executed |
| `expect(promise).rejects.toThrow()` without `await` | The test can finish before the promise settles |
| `for row in rows: assert ...` | Zero iterations when `rows` is empty. Assert the length first |
| `assertThat(a.equals(b))` in AssertJ | No terminal check. Write `assertThat(a).isEqualTo(b)` |
| `expect(a).toEqual(b)` | Ignores keys whose value is `undefined`; use `toStrictEqual` |

Turn these into errors where the tool allows: `filterwarnings = ["error::pytest.PytestReturnNotNoneWarning"]`, `expect.requireAssertions` in Vitest, `jest/valid-expect` and `jest/expect-expect` in ESLint.

## Pitfalls

- **One assertion per test, taken literally.** Several assertions about one outcome are fine. Several act-assert rounds are not, because the first failure hides the rest.
- **Logic in tests.** An `if` or a computed loop needs its own tests. Use parametrised cases with literal expectations.
- **Asserting complete error text.** Match the stable part, such as a code or field name.
- **Shared mutable constants.** A module-level dictionary changed by one test alters the next, and the failure appears only in some orders.

## Verify

- Extract a method or rename a collaborator without changing behaviour. No test changes.
- For each new test, you can name the production edit that turned it red.
- The failure message alone tells a colleague which rule broke, without opening the test.

## References

- [Software Engineering at Google: Unit Testing](https://abseil.io/resources/swe-book/html/ch12.html)
- [pytest: assertions about expected exceptions](https://docs.pytest.org/en/stable/how-to/assert.html)
