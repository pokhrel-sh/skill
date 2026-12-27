---
name: design-external-domain-specific-languages
description: Design a standalone domain language with its own syntax, checker, errors and versioning, or decide that one is not warranted. Use when YAML or JSON configuration has grown conditionals, loops and templating, when non-programmers must write rules or policies, or when an existing DSL cannot evolve without breaking files. Not for APIs hosted inside a general-purpose language; see embed-internal-dsls.
license: MIT
metadata:
  subcategory: tooling
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: parser generator
  outputs: language decision, grammar, semantic model, versioning policy
  related: embed-internal-dsls, choose-parser-generators, implement-parser-error-recovery, build-language-server, define-formal-semantics
  version: '1.0'
  provenance: original
---

# Design an external domain-specific language

End state: either a documented decision not to build one, or a small language whose files are checked before they run, produce useful errors and can still change in three years.

## Decide first

| Situation | Choose |
|---|---|
| Authors are programmers and the host process can run code | An internal DSL, or plain library calls |
| Pure data, no expressions | JSON, TOML or YAML with a schema |
| Data plus small predicates | An embedded expression language such as CEL |
| Authors are domain experts, files are reviewed or stored, analysis before execution matters | An external DSL |

An external DSL also means a formatter, editor support, documentation and migration tooling. If nobody owns those, pick a row above it.

## Workflow

1. **Write ten real programs in the imagined syntax before any grammar.** Take them from existing configuration, including the two ugliest. Have two future authors read them aloud and explain what they do.
2. **Define the semantic model as plain data structures**, with no parse artefacts. The interpreter, code generator and tests consume the model; the syntax can then change alone.
3. **Limit power on purpose.** Without recursion and unbounded loops, every program terminates, and you can estimate cost or enumerate reachable states. Adding a feature later is easy; removing Turing completeness is not.
4. **Give domain quantities literals**: `30s`, `5MB`, `2026-01-31`. Reject bare numbers where a unit is required.
5. **Keep every source span** from token to model. An error that says "invalid rule" without a line is what drove people away from templated YAML.
6. **Write the error catalogue with the grammar**: unknown name (suggest the nearest), wrong unit, unreachable rule, overlapping rules.
7. **Ship a canonical formatter in the first release.** Without one, every later syntax migration produces noisy diffs, and automated rewriting is impossible.

## Evolution rules

- Put a language version in the file or the project manifest, and require it from release one. Guessing the version from features fails.
- Treat unknown fields and keywords as errors. Ignoring them turns a typo into a silent policy hole and blocks later reuse of the name.
- Make new keywords contextual, so existing identifiers continue to parse.
- Ship each breaking change with a rewriter that preserves comments. That needs a lossless syntax tree, so choose the parser with this in mind.

## Pitfalls

- **Significant indentation plus text templating** is the failure most teams are leaving; do not recreate it.
- **YAML 1.1 scalars convert silently**: `no` becomes false and `1.10` becomes 1.1. If YAML stays as the carrier, quote or schema-check these cases.
- **Expressions inside strings** lose positions, highlighting and escaping rules at once. Make them real syntax.
- **Evaluation order left to the implementation** becomes a contract the day someone relies on it. State whether rules are first-match, all-match or priority-ordered.
- **An escape hatch into the host language** removes every static guarantee. If one is needed, make it a named, typed, registered function.

## Verify

- Give an author who has not seen the language a task and only the documentation. Count the errors they could not resolve from the message alone.
- Fuzz the parser with mutated sample files: no crash, no hang, and always a position in the diagnostic.
- Format every sample twice; the second pass changes nothing, and the semantic model is identical before and after.
- Keep a corpus of files from each released version and run it in CI against the current compiler.

## References

- [CEL language definition](https://github.com/cel-expr/cel-spec/blob/master/doc/langdef.md)
- [YAML 1.1 boolean type](https://yaml.org/type/bool.html)
- [Domain-Specific Languages guide (Martin Fowler)](https://martinfowler.com/dsl.html)
