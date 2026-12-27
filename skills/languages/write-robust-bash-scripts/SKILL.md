---
name: write-robust-bash-scripts
description: Write or harden Bash scripts so that failures stop them, cleanup always runs, odd filenames are safe and reruns do no harm. Use when a deploy or cron script "succeeded" but did half the work, set -e did not stop on an error, there is an "unbound variable" on macOS only, files with spaces break a loop, or two runs overlap.
license: MIT
metadata:
  subcategory: scripting
  technologies: bash, shell, linux
  stage: implement
  level: mid
  environment: linux
  tools: bash, shellcheck, flock
  outputs: hardened script, failure tests
  related: schedule-distributed-cron-jobs, prevent-sql-and-command-injection, spawn-and-supervise-child-processes, reduce-cli-startup-time
  version: '1.0'
  provenance: original
---

# Write robust Bash scripts

End state: any failed step ends the run with a non-zero status, partial output is never mistaken for a result, and `shellcheck` passes.

## Decisions

Leave Bash when the script needs nested data, JSON manipulation beyond a `jq` call, or retries with state. Roughly 200 lines is the point to reconsider.

Fix the interpreter version. macOS ships Bash 3.2, which lacks associative arrays, `mapfile` and `inherit_errexit`, and treats `"${arr[@]}"` on an empty array as unset under `set -u` (fixed in 4.4). Either state "Bash 4.4 or later" and check `BASH_VERSINFO`, or test on 3.2.

## Workflow

1. **Start from this frame.** Defining `main` and calling it on the last line also protects a running script from being edited, because Bash reads the file as it executes.

   ```bash
   #!/usr/bin/env bash
   set -Eeuo pipefail
   shopt -s inherit_errexit

   tmp=$(mktemp -d)
   cleanup() { rm -rf -- "$tmp"; }
   trap cleanup EXIT
   trap 'echo "failed: line $LINENO: $BASH_COMMAND" >&2' ERR

   main() {
     pg_dump --format=custom "$DATABASE" > "$tmp/db.dump"
     [[ -s "$tmp/db.dump" ]]
     mv -- "$tmp/db.dump" "$BACKUP_DIR/db.$(date -u +%Y%m%dT%H%M%SZ).dump"
   }

   main "$@"; exit
   ```

2. **Produce, check, then rename.** Write to a temporary file on the *same filesystem* as the destination, so that `mv` is atomic. In the frame above, create `tmp` inside `$BACKUP_DIR` if that is another mount.
3. **Know where `set -e` is off.** This is the usual cause of "it kept going":

   | Code | What happens |
   |---|---|
   | `if deploy; then`, `deploy \|\| true`, `deploy && next` | errexit is disabled inside the **whole** function `deploy` |
   | `local v=$(cmd)` or `export v=$(cmd)` | the status of `cmd` is lost; declare, then assign |
   | `v=$(a; b)` | a failure of `a` is ignored unless `inherit_errexit` is set |
   | `done < <(cmd)` | failure is invisible; call `wait $!` afterwards (4.4 and later) |
   | `((i++))` when `i` is 0 | returns 1 and **stops** the script on Bash 4 and later; use `i=$((i+1))` |

4. **Pass data as arrays, never as strings**: `args=(--region "$region"); aws s3 cp "${args[@]}" …`. A command stored in a string is split again at every space.
5. **Iterate over files with NUL separators**: `while IFS= read -r -d '' f; do …; done < <(find . -type f -print0)`.
6. **Prevent overlap** with `exec 9>"$LOCK"; flock -n 9 || exit 75`. The kernel releases the lock when the process dies, unlike a PID file. `flock` is not present on macOS.
7. **Bound network calls**: `curl --fail --show-error --silent --max-time 30 --retry 3`. Without `--fail`, an HTTP 500 page is saved as your artefact with status 0.

## Pitfalls

- **`pipefail` with `head` or `grep -q`.** The reader closes early, the writer dies of SIGPIPE, and the pipeline returns 141. Let the reader consume everything, or handle 141 explicitly.
- **`grep` returning 1** means "no match", not an error, and it terminates the script under `set -e`. Write `grep … || [[ $? -eq 1 ]]`.
- **Unset variables in destructive paths.** `rm -rf "$dir/"` with an empty `dir` targets the root. Use `"${dir:?}"`, which aborts.
- **`cd` that fails** leaves later commands running in the wrong place. `cd -- "$dir" || exit` still matters in scripts without `-e`.
- **Secrets as arguments** are visible in `ps`. Pass them through the environment, a file with mode 0600, or standard input. Turn off `set -x` around them.
- **ShellCheck does not find** the disabled-errexit case by default. Enable it with `# shellcheck enable=check-set-e-suppressed`.

## Verify

- Replace each external command in turn with `false` through a stub directory at the front of `PATH`. The script must exit non-zero every time and leave no output file.
- Run it from a directory whose name contains a space and a newline.
- Start it twice at once, and send `TERM` halfway through. The temporary directory is gone and the exit status is not 0.
- `shellcheck -x script.sh` in CI, plus `bash -n` with the oldest Bash you support.

## References

- [Bash manual: the set builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html)
- [Bash manual: the shopt builtin](https://www.gnu.org/software/bash/manual/html_node/The-Shopt-Builtin.html)
- [BashFAQ 105: why set -e does not do what I expected](https://mywiki.wooledge.org/BashFAQ/105)
- [ShellCheck optional checks](https://www.shellcheck.net/wiki/Optional)
