---
name: structure-pytest-fixtures
description: Organise pytest fixtures with the right scope, teardown and factories so tests stay isolated, fast and readable, including under pytest-xdist. Use when conftest.py has grown unmanageable, a session fixture leaks state, setup runs once per worker, teardown was skipped after an error, or ScopeMismatch appears. Not for generating the data itself; see generate-realistic-test-data.
license: MIT
metadata:
  subcategory: unit
  technologies: python, pytest, pytest-xdist
  stage: test
  level: mid
  environment: any
  tools: pytest
  outputs: fixture layout, factory fixtures, strict pytest configuration
  related: generate-realistic-test-data, test-database-code-and-migrations, speed-up-slow-test-suites, write-behavior-focused-unit-tests
  version: '1.0'
  provenance: original
---

# Structure pytest fixtures

End state: a reader sees from a test's arguments what world it runs in, expensive resources are shared safely, and tests pass in any order and on several workers.

## Discover

```bash
pytest --fixtures-per-test tests/test_orders.py   # which fixtures each test really uses
pytest --setup-plan tests/test_orders.py          # scopes and setup order, without running tests
pytest --durations=20 --durations-min=0.1         # setup and teardown are listed separately
```

## Workflow

1. **Split by scope of resource.** Session: containers, compiled assets, schema. Function: everything a test can modify. When unsure, choose function scope and widen only after `--durations` shows the cost.
2. **Layer: wide resource, narrow view.** A session fixture owns the engine; a function fixture opens a transaction on it, yields a session and rolls back.
3. **Turn data fixtures into factories.** A `customer_with_two_orders_and_refund` fixture hides the facts that the test depends on:

   ```python
   import pytest

   @pytest.fixture
   def make_order(db):
       def _make(*, status="paid", total=100, **over):
           return db.insert_order(status=status, total=total, **over)
       return _make

   def test_refund_needs_payment(make_order, refunds):
       order = make_order(status="draft")
       assert refunds.request(order.id).error == "not_paid"
   ```

4. **Place each fixture in the nearest `conftest.py`** to its users. A directory can override a parent's fixture of the same name, which suits "same name, real implementation" in `tests/integration/`. Move large groups into modules listed in `pytest_plugins` in the root `conftest.py`.
5. **Limit `autouse` to guards**: blocking the network, resetting a global, failing on real AWS credentials. Autouse for data makes every test pay and none explain why.
6. **Turn on strictness.** With pytest 9 or later and a pinned version:

   ```toml
   [tool.pytest]
   strict = true
   addopts = ["-ra"]
   ```

   This enables strict markers, config, parametrisation ids and `strict_xfail`. Without the last, an `xfail` test that starts passing is reported as `xpassed` and the run stays green. The older `[tool.pytest.ini_options]` table cannot coexist with this one.

## Under xdist

Each worker is a separate process, so a session fixture runs once **per worker**. For something that must happen once per run, lock and share through a file:

```python
import json, pytest
from filelock import FileLock

@pytest.fixture(scope="session")
def seed(tmp_path_factory, worker_id):
    if worker_id == "master":
        return build_seed()
    root = tmp_path_factory.getbasetemp().parent
    path = root / "seed.json"
    with FileLock(str(path) + ".lock"):
        if not path.exists():
            path.write_text(json.dumps(build_seed()))
        return json.loads(path.read_text())
```

Give every worker its own database, named from `worker_id`. Teardown of a shared resource cannot live in this fixture, because the first worker to finish would remove it from the others.

## Pitfalls

- **Code after `yield` does not run if setup raises before the `yield`.** Two resources in one fixture leak the first when the second fails. Use one fixture per resource.
- **Returning a mutable object from a session fixture.** One test appends to it, a later one fails. Return a copy or an immutable value.
- **`monkeypatch` in a session fixture** raises `ScopeMismatch`. Use `with pytest.MonkeyPatch.context() as mp:`.
- **`usefixtures` on another fixture** has no effect. Request it as an argument.
- **`dict` or object parameters without ids** show up as `case0`, `case1`. Use `pytest.param(..., id="expired-card")`.

## Verify

- With pytest-randomly installed, three runs with different `--randomly-seed` values and one with `-n 4` all pass.
- Any single test passes alone by node id.
- Force an error in the second resource's setup and confirm that the first is still released.

## References

- [pytest: how to use fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html)
- [pytest-xdist: session fixtures that run once](https://pytest-xdist.readthedocs.io/en/stable/how-to.html)
