---
name: write-static-analysis-rules
description: Write Semgrep or CodeQL rules that catch a specific bug class with measured precision and tests. Use when a vulnerability or incident pattern should never return, when a rule floods reviews with false positives, when Semgrep misses a flow that passes through a helper function, or when rolling a new check out over an old codebase. Not for JavaScript lint plugins; see write-custom-eslint-rules.
license: MIT
metadata:
  subcategory: tooling
  technologies: semgrep, codeql
  stage: implement
  level: mid
  environment: ci
  tools: semgrep, codeql
  outputs: rule files, annotated test cases, precision report, rollout plan
  related: write-custom-eslint-rules, implement-dataflow-analysis, write-codemods-with-ast-tools, find-memory-bugs-with-sanitizers
  version: '1.0'
  provenance: original
---

# Write static analysis rules

End state: a rule with positive and negative tests, a known false positive rate on your own code, and a rollout that blocks only new violations.

## Workflow

1. **Collect at least five real instances** from history, incident fixes and `git log -S`. Write down what makes each one wrong. If the reason is a runtime value or a missing check three services away, static analysis is the wrong tool.
2. **Pick the lightest engine that can see the bug.**

   | Needs | Engine |
   |---|---|
   | A name or literal | `grep` in CI |
   | Shape of code in one place | Semgrep search rule |
   | Data flow inside one function | Semgrep taint mode |
   | Flow through helpers and across files | CodeQL, or Semgrep's paid engine |

   The open-source Semgrep taint engine does not follow calls. A clean result after someone extracts a helper is not evidence of safety.
3. **Write the failing test file first**, with `ruleid:` above each line that must match and `ok:` above each lookalike that must not.
4. **Write the rule as sources, sinks and sanitizers** rather than a list of bad spellings:

   ```yaml
   rules:
     - id: shell-from-request
       languages: [python]
       severity: ERROR
       message: Request data reaches a shell. Pass an argument list without shell=True.
       mode: taint
       pattern-sources:
         - pattern: flask.request.$ANY
       pattern-sinks:
         - patterns:
             - pattern: subprocess.$F($CMD, ..., shell=True, ...)
             - focus-metavariable: $CMD
       pattern-sanitizers:
         - pattern: shlex.quote(...)
   ```

   `focus-metavariable` narrows the sink to the command, so a tainted `cwd` does not report.
5. **Run it over the whole repository and label 30 findings by hand.** Below about 80% true positives, tighten before anyone else sees it.
6. **Block on new findings only**: `semgrep scan --baseline-commit "$BASE_SHA" --error`. Burn the old ones down separately, with an owner.

## Pitfalls

- **The message is the product.** State the consequence and the replacement code. A rule that says only "dangerous function" gets suppressed.
- **Suppression without a reason.** Use `# nosemgrep: rule-id` with the full id and a justification; a bare `nosemgrep` hides every rule on that line, including future ones.
- **Repeated metavariables must bind the same code.** `$X == $X` finds only true self-comparison. Reusing a name casually makes a rule match nothing.
- **Constant propagation is on by default**, so a pattern for a string literal also matches a variable holding one. That surprises test authors in both directions.
- **CodeQL needs a build for compiled languages** in its most precise mode. Generated or unbuilt files are missing from the database without a visible failure, so compare the extracted file count with the repository.

## Verify

- `semgrep --validate --config rules/` and `semgrep --test rules/` pass in CI. For CodeQL, use `codeql test run` with committed `.expected` files.
- Check out the commit before each historic fix; the rule must fire there and stay silent after it.
- Measure added CI time with `--time`, and rewrite rules that dominate it. Patterns that begin with an unconstrained `...` or a bare metavariable are the usual cause.
- Review suppressions monthly. A rule suppressed more often than fixed should be repaired or deleted.

## References

- [Semgrep rule syntax](https://semgrep.dev/docs/writing-rules/rule-syntax)
- [Semgrep taint mode](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/overview)
- [Testing Semgrep rules](https://semgrep.dev/docs/writing-rules/testing-rules)
- [Testing custom CodeQL queries](https://docs.github.com/en/code-security/codeql-cli/using-the-advanced-functionality-of-the-codeql-cli/testing-custom-queries)
