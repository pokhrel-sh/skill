---
name: choose-mocks-fakes-and-stubs
description: Pick between a real object, fake, stub, spy or mock for each dependency and keep the double honest so tests do not pass against an API that no longer exists. Use when tests are green but the real integration fails, a Mock accepted the wrong arguments, patch had no effect, or tests assert long lists of calls. Not for faking HTTP servers; see stub-external-http-services.
license: MIT
metadata:
  subcategory: unit
  technologies: python, javascript, java, unittest.mock, mockito
  stage: test
  level: mid
  environment: any
  tools: unittest.mock, mockito, jest
  outputs: double chosen per dependency, shared contract suite for fakes, signature-checked mocks
  related: write-behavior-focused-unit-tests, stub-external-http-services, design-testable-architecture, structure-jest-and-vitest-suites
  version: '1.0'
  provenance: original
---

# Choose mocks, fakes and stubs

End state: doubles appear only at boundaries, every one is checked against the real thing somewhere, and few tests assert calls.

## Decisions

Take the first row that applies.

| The dependency | Use |
|---|---|
| Pure, fast, in-process | The real object |
| Stateful store that you read back from (repository, cache, queue) | A fake with a working in-memory implementation |
| Supplies input to the code under test | A stub returning fixed values. Never assert that it was called |
| Receives a command whose effect leaves the system (email, charge) | A mock or recording fake. Assert what was sent |
| Third-party SDK | Your own thin wrapper, doubled in unit tests, with the wrapper tested against the vendor sandbox or a recorded server |
| Database behaviour is the point | None. Use the real engine |

A test asserting both that a stub was called and what it returned is checking the implementation twice.

## Workflow

Choose from the table, then keep the double honest:

1. **Python: autospec.** `Mock(spec=Client)` rejects unknown attributes but still accepts any arguments. `create_autospec(Client)` and `patch(..., autospec=True)` also check the signature and raise `TypeError`. Autospec does not see attributes assigned in `__init__`, so declare those on the class or set them explicitly.
2. **Patch where the name is looked up.** With `from billing import charge` inside `orders.py`, patch `orders.charge`. Patching `billing.charge` succeeds and changes nothing.
3. **Java: strict stubs.** `MockitoExtension` fails with `UnnecessaryStubbingException` on unused stubs and reports argument mismatches. Do not make a whole class `LENIENT` to silence it.
4. **TypeScript: type the double** with `vi.mocked(fn)` or `jest.mocked(fn)` and no `as any`, so that a signature change fails compilation. Then ensure the test files are type-checked in CI, because most runners strip types without checking.
5. **Fakes: run one contract suite twice.** Parametrise the same tests over the fake and the real adapter:

   ```python
   import pytest

   @pytest.fixture(params=["fake", pytest.param("postgres", marks=pytest.mark.integration)])
   def repo(request):
       return request.getfixturevalue(f"{request.param}_repo")

   def test_duplicate_id_is_rejected(repo, order):
       repo.add(order)
       with pytest.raises(DuplicateOrder):
           repo.add(order)
   ```

   Uniqueness, ordering, missing keys and returned copies are the places where fakes lie.

## Pitfalls

- **A bare `Mock` is truthy.** `if flags.is_enabled("x")` takes the true branch without any setup. Configure every value that reaches a condition.
- **`jest.fn()` returns `undefined`**, so an awaited call resolves happily and an error branch is never entered.
- **Mocks keep references, not copies.** If the code mutates a list after passing it, `call_args` shows the mutated value, and the assertion can fail or pass for the wrong reason.
- **`mock.a.return_value.b.return_value.c`** describes someone else's object graph. Wrap that chain behind one method.
- **`assert_called_with` checks only the last call.** Use `assert_called_once_with` or compare `call_args_list`.
- **A fake with more logic than the production code.** Drop it for the real thing in a container.
- **Verifying "no more interactions" everywhere** makes adding a log or metric call break unrelated tests.

## Verify

- Rename a parameter on the real client. At least one test or the type check fails.
- Delete each `verify` or `assert_called` line. If no rule becomes unprotected, leave it deleted.
- The contract suite is green against both implementations in the same CI run.

## References

- [unittest.mock: autospeccing and where to patch](https://docs.python.org/3/library/unittest.mock.html)
- [Mocks Aren't Stubs](https://martinfowler.com/articles/mocksArentStubs.html)
- [Software Engineering at Google: Test Doubles](https://abseil.io/resources/swe-book/html/ch13.html)
