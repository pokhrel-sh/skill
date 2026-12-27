---
name: onboard-to-unfamiliar-codebase
description: Build an accurate working model of an unknown repository by tracing one real request, mining git history for hotspots and proving the model with a small change. Use when joining a project, inheriting a service, asked to fix a bug in code nobody explained, or when the README is stale. Not for bringing a new hire into a team; see onboard-new-engineers.
license: MIT
metadata:
  subcategory: discovery
  technologies: git, any
  stage: discover
  level: junior
  environment: any
  tools: git, debugger, ripgrep
  outputs: traced request path, hotspot list, verified run instructions
  related: characterize-legacy-code-before-change, review-code-for-correctness-risks, onboard-new-engineers, document-architecture-with-c4
  version: '1.0'
  provenance: original
---

# Onboard to an unfamiliar codebase

End state: you can predict which files a given change touches, and one merged change has shown that the prediction works.

## Workflow

1. **Find what actually ships.** Trust, in this order: the deploy manifest and CI workflow, the Dockerfile `CMD`, the package scripts, then the README. The pipeline is executed daily; the documentation is not.
2. **Get it running and its tests passing**, writing down each undocumented step. That list is your first useful contribution.
3. **Mine history before reading code.** Churn shows where the work is, and files that change together show coupling the imports do not:

   ```bash
   # most-changed files in the last year
   git log --since=1.year --format= --name-only | sort | uniq -c | sort -rn | head -25
   # who to ask about an area
   git shortlog -sn --since=1.year HEAD -- src/billing
   # how one function evolved, across edits
   git log -L :calculateTotal:src/billing/total.ts
   # when a constant or call appeared or vanished
   git log -S'MAX_RETRIES' --oneline --all
   ```

4. **Trace one real operation end to end.** Pick the busiest endpoint or the core job. Set a breakpoint at the final side effect (SQL execute, HTTP send) and read the call stack upward: one stack shows the layering faster than a day of top-down reading, and includes middleware and proxies that search cannot find.
5. **Locate state.** List tables, caches, queues, buckets, and who writes each. Two writers to one table is the most valuable fact you can find in the first week.
6. **Draw one page**: entry points, stores, external calls, and the path from step 4. Ask a maintainer to correct it. People fix a wrong diagram faster than they answer "how does it work?"
7. **Make a small change in a hotspot**, predicting the affected files and tests first. Every surprise is a correction to your model.

## Reading a hard area

- Start from the tests and the types, then the data schema, then the implementation.
- Odd code usually has a reason. Run `git log -S` on it, or blame with `git blame -w -C -C` to ignore whitespace and follow moved lines, before calling it wrong.
- If the repository has a `.git-blame-ignore-revs` file, set `git config blame.ignoreRevsFile .git-blame-ignore-revs`, or a reformatting commit will hide every author.

## Pitfalls

- **`-L :name:file` fails with "no match"** when git does not recognise the function header, which happens with indented methods. Git ships header patterns for Python, Go, Java, Rust and others (enable with `*.py diff=python` in `.gitattributes`) but none for JavaScript or TypeScript; there, pass a line range such as `-L 40,80:file`.
- **Shallow clones lie.** With `--depth 1`, blame credits every line to one commit. Run `git fetch --unshallow`.
- **Text search misses dynamic wiring**: dependency injection by name, reflection, routes built from strings, ORM hooks. Check the framework's route or bean listing command.
- **The confident dead end.** Directories named `v2` or `new` are often abandoned migrations. Look at the last commit date and at production logs.
- **Refactoring in week one.** You cannot yet tell accidental complexity from a hidden requirement.

## Verify

- Explain the traced path to a maintainer without notes; count the corrections.
- For the next three merged pull requests, read only the title, guess the files, then compare.
- Someone else follows your setup notes on a clean machine without asking you anything.

## References

- [git log: line-range and pickaxe options](https://git-scm.com/docs/git-log)
- [git blame: ignoring revisions](https://git-scm.com/docs/git-blame)
