---
name: reduce-cli-startup-time
description: Make a command-line tool respond at once by cutting imports, config reads, network calls and interpreter overhead from its start-up path. Use when --help or --version takes noticeable time, when shell completion lags, when a tool is called hundreds of times by scripts or git hooks, or when a Python or Node CLI feels slow before doing any work. Not for long-running services; see reduce-server-startup-time.
license: MIT
metadata:
  subcategory: startup
  technologies: python, nodejs, go, rust
  stage: optimize
  level: mid
  environment: any
  tools: hyperfine, strace
  outputs: startup profile, lazy imports, CI time check
  related: reduce-server-startup-time, profile-python-cpu-and-memory, prevent-python-import-and-circularity-problems, build-terminal-user-interfaces
  version: '1.0'
  provenance: original
---

# Reduce CLI startup time

Measure `--version`, a trivial subcommand and shell completion. Under 100 ms feels instant to a person; completion runs on each Tab press and deserves half of that.

## Baseline

```bash
hyperfine -N --warmup 3 'mytool --version' 'mytool status' "python3 -c pass"
```

The last command is the floor for your runtime. Only the difference is yours to remove. Measure cold as well, on the first run after a reboot or in a fresh CI container, since CI users always pay that price.

## Workflow

1. **List what loads.**
   - Python: `python3 -X importtime -m mytool --version 2> imports.txt`, then `sort -t'|' -k2 -n imports.txt | tail`. The second column is cumulative microseconds.
   - Node: `node --cpu-prof --cpu-prof-dir=prof cli.js --version`, opened in DevTools.
   - Any binary: `strace -c -f mytool --version` to count file opens, and `strace -r` to spot gaps.
2. **Move heavy imports into the subcommand that uses them.** Typical offenders are HTTP clients, cloud SDKs, data frame libraries, `asyncio`, and packages that scan plugin entry points. Python 3.15 adds `lazy import x` at module level; older versions need the import inside the function.
3. **Answer trivial commands early.** Handle `--version` and completion before loading config, plugins or telemetry.
4. **Cut start-up I/O**: update checks, telemetry, credential refresh, a call to `git` or a directory walk to find the project root. Run update checks in a detached process and show the result next time.
5. **Reduce file count.** Hundreds of small modules are slow on network drives, on Windows with antivirus scanning, and in cold containers. Bundle a Node CLI into one file. For Node 22.8 and later call `module.enableCompileCache()` first in the entry file.
6. **Only then consider another language or a background daemon.** A daemon adds stale state, version skew and a lifecycle to manage; it pays when real work, such as a warm index, is reused.

## Pitfalls

- **Wrappers cost more than your code**: `npx`, `uv run`, `poetry run`, version-manager shims and shell functions. Benchmark the installed executable and the way people really call it.
- **Eager framework decorators**: importing every command module to build the help text loads all their dependencies. Register commands by name and import on dispatch.
- **Static binaries can be slow as well**: large global initialisers, embedded data unpacked at start, or building a TLS certificate pool before it is needed.
- **First run on macOS** includes a signature and malware check. Exclude it from comparisons and tell users about it.
- **Lazy imports turn into runtime errors** when an optional dependency is missing. Catch this and name the extra to install.

## Verify

- hyperfine before and after with the same runner, including standard deviation, for each of the three commands.
- A test asserts that heavy modules are absent after start-up:

  ```python
  import subprocess
  import sys

  code = "import mytool.cli, sys; print([m for m in ('requests', 'pandas') if m in sys.modules])"
  assert subprocess.check_output([sys.executable, "-c", code], text=True).strip() == "[]"
  ```

- With the network disabled, `--help` takes exactly as long as before.
- Run the slowest real subcommand and confirm that its total time did not get worse.

## References

- [Python: -X importtime](https://docs.python.org/3/using/cmdline.html#cmdoption-X)
- [PEP 810: explicit lazy imports](https://peps.python.org/pep-0810/)
- [Node.js: module compile cache](https://nodejs.org/api/module.html#module-compile-cache)
- [hyperfine](https://github.com/sharkdp/hyperfine)
