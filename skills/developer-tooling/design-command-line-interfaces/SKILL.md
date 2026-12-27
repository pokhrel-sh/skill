---
name: design-command-line-interfaces
description: Design the flags, output streams, exit codes and machine-readable output of a command-line tool so people and scripts can both rely on it. Use when a new CLI is being specified, when piping a tool into jq or head breaks, when CI hangs on a hidden prompt, or when a renamed flag broke someone's script. Not for full-screen interfaces; see build-terminal-user-interfaces.
license: MIT
metadata:
  subcategory: cli
  technologies: python, go, rust, node.js, bash
  stage: design
  level: mid
  environment: terminal
  tools: shell, argument parser library
  outputs: command and flag specification, exit code table, scripted contract tests
  related: build-terminal-user-interfaces, distribute-cli-binaries, reduce-cli-startup-time, design-error-messages, design-layered-configuration-management
  version: '1.0'
  provenance: original
---

# Design command-line interfaces

End state: the tool can be driven by a person without the manual and by a script without screen-scraping, and you know exactly which parts of its behaviour are a contract.

## Discover

- Search CI configs, cron jobs and wikis for existing invocations. Whatever they parse today is already public API, including the "human" table.
- Note the argument parser and its quirks. Python's `argparse` accepts unambiguous prefixes by default, so `--verb` works for `--verbose` until you add `--verbatim` and break a script nobody told you about. Set `allow_abbrev=False` before the first release. Go's standard `flag` package stops parsing at the first positional, so `tool file --force` silently treats `--force` as an argument.

## Workflow

1. **Write the usage transcript first**: ten real invocations with their output, including two failures. Argue about that text, not about code.
2. **Fix the grammar.** Choose `noun verb` or `verb noun` once. Limit positionals to one kind of thing; if two positionals have different meanings, make them flags. Support `--` to end options and `-` for stdin or stdout.
3. **Split the streams.** Results go to stdout; progress, warnings and prompts go to stderr. Requested help goes to stdout with exit 0, so `tool --help | less` works. A usage error prints to stderr with exit 2.
4. **Add `--json` with a stability promise** and leave the table free to change. Emit newline-delimited JSON for streams, so a consumer sees rows before the command ends.
5. **Decide interactivity from the descriptors.** Prompt only if stdin is a terminal; animate only if stderr is; colour stdout only if stdout is. When a required answer is missing and there is no terminal, fail and name the flag that supplies it.
6. **Reserve exit codes.** 0 success, 1 general failure, 2 usage, then a short documented list from 3 up for conditions callers branch on, such as "not found". Avoid 126, 127 and 128 and above, which shells use for not-executable, not-found and signals.
7. **Order configuration** as flag, environment, project file, user file, default, and provide a command that prints each effective value with its source.

## Decisions

| Situation | Choose |
|---|---|
| Destructive action, recoverable | `--dry-run` plus a confirmation that `--yes` skips |
| Destructive action, unrecoverable | Require the resource name as the flag value, such as `--confirm=prod-db` |
| Secret input | File path, stdin or environment; argument values are visible in process listings and shell history |
| "No results" from a query | Exit 0 with empty output, unless you deliberately copy `grep` and document exit 1 |

## Pitfalls

- **`tool | head` prints a stack trace.** The reader closed the pipe. Treat `EPIPE` as a normal end of output; in Python, catch `BrokenPipeError` and redirect stdout to devnull so interpreter shutdown does not raise again.
- **Colour codes in log files** come from checking the wrong descriptor. Honour `NO_COLOR` when it is set to any non-empty value.
- **`--force` that means two things**, skip the prompt and overrule a safety check, trains users to disable both. Use `--yes` for the first.
- **Boolean flags that take values** (`--cache false`) parse as a flag and a positional in most libraries. Offer `--no-cache`.

## Verify

```bash
tool list --json | jq -e . >/dev/null          # stdout holds only JSON
tool list 2>/dev/null | cat -v | grep -c '\^\['   # expect 0 escape codes
tool delete THING </dev/null; echo "exit=$?"     # fails fast, never waits
tool list | head -1; echo "${PIPESTATUS[0]}"     # no traceback
```

Keep these as tests alongside a snapshot of `--help` for every subcommand, so a removed flag shows up as a reviewed diff.

## References

- [Command Line Interface Guidelines](https://clig.dev/)
- [POSIX utility syntax guidelines](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html)
- [NO_COLOR convention](https://no-color.org/)
- [argparse `allow_abbrev`](https://docs.python.org/3/library/argparse.html#allow-abbrev)
