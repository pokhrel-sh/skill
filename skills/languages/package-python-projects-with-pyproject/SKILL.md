---
name: package-python-projects-with-pyproject
description: Structure pyproject.toml so a Python project builds correct wheels and sdists and installs cleanly elsewhere. Use when migrating from setup.py, data files or py.typed are missing after pip install, tests pass locally but the installed package fails to import, "project.license as a TOML table is deprecated" appears, or choosing between extras and dependency groups. Not for uploading; see publish-packages-to-npm-and-pypi.
license: MIT
metadata:
  subcategory: python
  technologies: python, setuptools, hatchling, uv
  stage: release
  level: mid
  environment: any
  tools: python -m build, uv, twine
  outputs: pyproject.toml, verified wheel and sdist, clean-environment install test
  related: publish-packages-to-npm-and-pypi, prevent-python-import-and-circularity-problems, adopt-python-type-checking-incrementally, bind-native-libraries-with-ffi
  version: '1.0'
  provenance: original
---

# Package Python projects with pyproject

End state: a wheel built *from the sdist* installs into an empty environment, contains exactly the intended files, and passes the test suite there.

## Workflow

1. **Use the `src/` layout** for anything distributed. With a flat layout, running tests from the repository root imports the checkout instead of the installed package, which hides missing files.
2. **Choose a backend.** Keep what exists if it works.

   | Situation | Backend |
   |---|---|
   | Pure Python, new project | `hatchling`, `flit_core` or `uv_build` |
   | Existing `setup.py` with custom logic | `setuptools`, moving static metadata first |
   | C or C++ extension | `scikit-build-core` or `meson-python` |
   | Rust extension | `maturin` |

3. **Declare metadata statically.**

   ```toml
   [build-system]
   requires = ["hatchling>=1.27"]
   build-backend = "hatchling.build"

   [project]
   name = "acme-parser"
   version = "1.4.0"
   requires-python = ">=3.11"
   license = "MIT"
   license-files = ["LICENSE"]
   dependencies = ["httpx>=0.27"]

   [project.optional-dependencies]
   cli = ["rich>=13"]

   [project.scripts]
   acme = "acme_parser.cli:main"

   [dependency-groups]
   test = ["pytest>=8"]
   ```

   `license` as a plain SPDX string needs hatchling 1.27, setuptools 77.0.3, flit-core 3.12, poetry-core 2.2 or newer. Remove the old `License ::` classifiers at the same time; setuptools stops with an error when both are present.
4. **Separate audiences.** Extras are published metadata, installable by users as `acme-parser[cli]`. Dependency groups (PEP 735) are local to the repository and never reach the wheel. Test and lint tools belong in groups.
5. **Build and inspect.**

   ```bash
   python -m build
   python -m zipfile -l dist/*.whl
   tar tzf dist/*.tar.gz
   twine check --strict dist/*
   ```

## Decisions

- **Version bounds.** Libraries declare tested lower bounds and exclude only known breakage. An upper cap such as `<3` spreads to every downstream resolver. Applications pin through a lock file and not in `[project]`.
- **Dynamic version** from a git tag suits tagged releases, but fails in shallow clones and in builds from a source archive. Fetch tags in CI, or keep the version literal.

## Pitfalls

- **Upper limits on `requires-python`** make resolvers fall back to an *older* release that lacked the limit. Leave the top open.
- **`python -m build --wheel` skips the sdist**, so an sdist missing files goes unnoticed until a user on another platform builds from it. The default command builds the wheel through the sdist and catches this.
- **Setuptools package discovery** ignores data files unless they are covered by `package-data` or by `MANIFEST.in` or a VCS plugin with `include-package-data`. `py.typed` is a data file as well.
- **A top-level `tests/` directory** can be installed into `site-packages` and clash with other projects. Look for it in the wheel listing.
- **Reading data by `__file__`** fails in zipped imports; use `importlib.resources.files("acme_parser") / "schema.json"`.
- **Editable installs differ from real ones.** New modules and missing files behave correctly in editable mode only.
- **Import and distribution names differ.** Read the version with `importlib.metadata.version("acme-parser")`, using the distribution name.

## Verify

- Create a new virtual environment outside the repository, install the wheel, change directory elsewhere, then run the console script and the tests.
- Repeat with the sdist: `pip install dist/acme_parser-*.tar.gz` in another fresh environment.
- Install under both the lowest supported Python and the newest one, and with the lowest allowed dependencies: `uv pip install --resolution lowest-direct -r pyproject.toml`, then the wheel with `--no-deps`. Pointing `lowest-direct` at the wheel alone does not work, since its requirements count as transitive.

## References

- [Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
- [pyproject.toml specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/)
- [Dependency groups](https://packaging.python.org/en/latest/specifications/dependency-groups/)
- [src layout versus flat layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/)
