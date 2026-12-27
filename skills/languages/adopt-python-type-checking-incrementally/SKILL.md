---
name: adopt-python-type-checking-incrementally
description: Add mypy, pyright or a newer checker to an untyped Python codebase without a flag day, using a baseline, per-module strictness and a ratchet in CI. Use when mypy reports thousands of errors, "missing library stubs or py.typed marker", type ignores pile up, or a passing type check still lets obvious type bugs through. Not for runtime validation models.
license: MIT
metadata:
  subcategory: python
  technologies: python, mypy, pyright, ty, pyrefly
  stage: migrate
  level: mid
  environment: any
  tools: mypy, pyright, basedpyright
  outputs: checker configuration, error baseline, per-module strictness list, CI gate
  related: prevent-python-import-and-circularity-problems, package-python-projects-with-pyproject, add-tests-to-untested-legacy-code, run-automated-code-migrations
  version: '1.0'
  provenance: original
---

# Adopt Python type checking incrementally

End state: CI fails on any new type error today, the set of strict modules only grows, and nobody had to fix the whole repository first.

## Discover

- `mypy --version`. mypy 2.0 turned on `--local-partial-types` and `--strict-bytes` by default, so upgrading from 1.x adds errors unrelated to your code changes. Pin the checker exactly and upgrade it in its own pull request.
- List dependencies without types. `ignore_missing_imports = true` turns each into `Any`, and `Any` spreads through everything it touches.
- Find who imports whom. Typing a widely imported leaf module pays more than typing an entry point.

## Workflow

1. **Get to zero errors with loose settings.** By default mypy does not look inside functions that have no annotations at all, so "Success" on an untyped file means nothing was checked. Set `check_untyped_defs = true` from day one: it finds real bugs without requiring a single annotation.
2. **Freeze what remains.** Pick one mechanism:

   | Situation | Mechanism |
   |---|---|
   | Fewer than a few hundred errors | `# type: ignore[code]` on each line, with `enable_error_code = ["ignore-without-code"]` |
   | Thousands of errors, pyright family | `basedpyright --writebaseline`, commit the file |
   | Whole legacy packages nobody touches | per-module `ignore_errors = true` override |

3. **Name the strict modules explicitly, flag by flag.** `strict = true` inside one `[[tool.mypy.overrides]]` block is accepted but switches strictness on for every module (still so in 2.5). List the individual flags instead.

   ```toml
   [tool.mypy]
   python_version = "3.12"
   check_untyped_defs = true
   warn_unused_ignores = true
   warn_redundant_casts = true

   [[tool.mypy.overrides]]
   module = ["billing.*", "core.money"]
   disallow_untyped_defs = true
   disallow_any_generics = true
   warn_return_any = true

   [[tool.mypy.overrides]]
   module = ["some_untyped_vendor.*"]
   ignore_missing_imports = true
   ```

4. **Annotate from the leaves up**: constants, dataclasses, pure helpers, then services, then handlers. An annotated caller of an untyped function receives `Any` and checks nothing.
5. **Ratchet.** Require new modules to be in the strict list, and keep `warn_unused_ignores` on so a fixed error forces its ignore to be deleted.
6. **Ship types if others import you.** Without an empty `py.typed` file inside the installed package, consumers' checkers ignore your annotations.

## Decisions

- One checker is the gate. Editors may run another, but mypy and pyright infer differently and dual gating produces contradictory ignores. If you must run both, scope the comment: `# pyright: ignore[rule]`, or `# mypy: ignore[code]` on mypy 2.5 and later.
- On a large repository try `mypy -n auto` (stable since 2.4) before switching tools for speed.
- `cast()` is unchecked. At a boundary where data arrives from JSON or a database, parse into a typed object instead.

## Pitfalls

- **Checking only changed files in pre-commit.** The pre-commit environment lacks your dependencies, so imports become `Any` and the hook passes while CI fails. Run the checker in the project environment over the whole tree.
- **`follow_imports = skip`** hides errors by turning imported modules into `Any`. Use `silent` if you only want to mute their reports.
- **Annotating with what the code should accept.** A function that sometimes returns `None` must say so; an optimistic annotation removes the warning that would have found the bug.
- **`Optional` churn from class attributes set later.** Declare `name: str` in the class body without a value rather than `name: str | None = None` plus asserts everywhere.

## Verify

- Add a deliberate `return "x"` to an `-> int` function in a strict module and in an unannotated function. The first must fail CI; the second shows what is still unchecked.
- `mypy --any-exprs-report REPORT_DIR PACKAGE` shows the percentage of `Any` expressions per module. Track that figure, not the error count.
- Build the wheel and confirm that `py.typed` is listed in it.

## References

- [Using mypy with an existing codebase](https://mypy.readthedocs.io/en/stable/existing_code.html)
- [mypy configuration file](https://mypy.readthedocs.io/en/stable/config_file.html)
- [basedpyright baseline](https://docs.basedpyright.com/latest/benefits-over-pyright/baseline/)
- [Distributing type information](https://typing.python.org/en/latest/spec/distributing.html)
