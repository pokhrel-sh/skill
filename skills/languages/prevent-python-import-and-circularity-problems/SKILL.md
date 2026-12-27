---
name: prevent-python-import-and-circularity-problems
description: Diagnose and remove Python circular imports, shadowed modules, double-imported entry points and slow import time, then stop them returning with layer contracts. Use for "cannot import name X from partially initialized module", "attempted relative import with no known parent package", code that works from one directory only, or a CLI that takes seconds to print help.
license: MIT
metadata:
  subcategory: python
  technologies: python, import-linter
  stage: debug
  level: mid
  environment: any
  tools: python, import-linter
  outputs: import graph fix, layer contract, import time report
  related: break-circular-dependencies, package-python-projects-with-pyproject, reduce-cli-startup-time, adopt-python-type-checking-incrementally
  version: '1.0'
  provenance: original
---

# Prevent Python import and circularity problems

End state: imports do not depend on order or working directory, the dependency direction is written down and checked, and start-up loads only what it uses.

## Discover

- Print what was really loaded: `python -c "import thing; print(thing.__file__)"`. A local `random.py`, `types.py` or `email.py` beats the standard library, because the script's directory comes first on `sys.path`. Python 3.13 and later say so in the traceback.
- Read the traceback top to bottom for the first module that appears twice. That pair is the cycle, not the last line.
- `python -X importtime -c "import app" 2> import.log`, then sort by the cumulative column. Times are in microseconds, and children print before their parent.

## Workflow

1. **Classify the cycle before editing.**

   | The back edge exists because of | Fix |
   |---|---|
   | Annotations only | `if TYPE_CHECKING:` import. Python 3.14 defers annotation evaluation; earlier versions need `from __future__ import annotations` |
   | One function needs the other module at call time | import the module rather than the name, or import inside that function |
   | Both modules need shared constants or types | move those to a third, lower module |
   | A base class or decorator from the other module | real layering error; move or invert the dependency |

2. **Prefer `import pkg.b` to `from pkg.b import name` across a tolerated cycle.** The first binds a module object that fills in later. The second needs the attribute immediately and raises on a partially initialised module.
3. **On Python 3.15 use `lazy` for the deferred cases.** `lazy from b import B` at module scope replaces function-level imports, and it breaks a cycle when neither module touches the name during its own import. It does not help when the name is a base class.
4. **Remove import side effects.** Database connections, settings reads and registry scans at module scope turn harmless cycles into order-dependent bugs. Put them in a function that the entry point calls.
5. **Run programs as modules.** `python -m pkg.cli` sets the package context for relative imports. `python pkg/cli.py` does not, and puts `pkg/` on `sys.path`, so siblings can be imported under two names.
6. **Write the direction down** and check it in CI with `lint-imports`:

   ```toml
   [tool.importlinter]
   root_package = "shop"

   [[tool.importlinter.contracts]]
   name = "Layers point downwards"
   type = "layers"
   layers = ["shop.web", "shop.services", "shop.domain"]
   ```

   Record existing violations under `ignore_imports` in the contract so that the check passes today and new ones fail.

## Pitfalls

- **`__main__` is a second copy.** If `app.py` runs as a script and another module does `import app`, the file executes twice. Class identities differ and `isinstance` returns `False` for objects that print the same type. Keep the entry file to a few lines that nothing imports.
- **`TYPE_CHECKING` names do not exist at runtime.** Pydantic, dataclass-based serialisers, FastAPI and `typing.get_type_hints` evaluate annotations and raise `NameError`. Leave a real import wherever a framework reads the hints.
- **Reordering imports to make it work.** An import sorter undoes it on the next commit. Any fix that depends on line order is not a fix.
- **An `__init__.py` that re-exports everything** makes each submodule import load all of its siblings. It is the usual cause of both surprise cycles and slow start-up.
- **Lazy imports move failures.** With `lazy`, a missing dependency raises at first use rather than at boot, so a health check should touch the critical ones.

## Verify

- Import every module in a fresh interpreter, one process each. A cycle that only works in one order shows up here:

  ```bash
  python - <<'EOF' | while read -r m; do python -c "import $m" || echo "FAILED $m"; done
  import pkgutil, shop
  print("\n".join(m.name for m in pkgutil.walk_packages(shop.__path__, "shop.")))
  EOF
  ```

- Run the tests from a different working directory against the installed package, not the source tree.
- Compare `-X importtime` totals before and after, and keep the heavy modules out of the `--help` path.

## References

- [Python import system](https://docs.python.org/3/reference/import.html)
- [PEP 810: explicit lazy imports](https://peps.python.org/pep-0810/)
- [Import Linter documentation](https://import-linter.readthedocs.io/en/stable/)
- [-X importtime](https://docs.python.org/3/using/cmdline.html#cmdoption-X)
