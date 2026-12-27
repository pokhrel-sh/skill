---
name: choose-parser-generators
description: Decide between a hand-written parser and ANTLR, Bison, LALRPOP, Menhir, PEG or Tree-sitter, and work through grammar conflicts and slow parses. Use when starting a language front end, facing shift/reduce or reduce/reduce conflicts, when an ANTLR grammar is slow or a PEG rule never matches. Not for editor grammars in detail; see write-tree-sitter-grammars.
license: MIT
metadata:
  subcategory: frontend
  technologies: antlr, bison, menhir, lalrpop, peg, tree-sitter
  stage: discover
  level: mid
  environment: any
  tools: antlr4, bison
  outputs: decision record, prototype grammar, conflict analysis
  related: build-recursive-descent-and-pratt-parsers, write-tree-sitter-grammars, implement-parser-error-recovery, design-external-domain-specific-languages, compare-technical-approaches-with-decision-matrix
  version: '1.0'
  provenance: original
---

# Choose parser generators

End state: a documented choice, based on a prototype that parses the hardest 10% of the syntax, and known behaviour on bad input.

## Discover

- Who consumes the output: a compiler, an editor on every keystroke, or a one-off migration?
- Does a specification grammar exist, and in which class? Published BNF is commonly ambiguous, with prose rules resolving it.
- Must the parser accept hostile input? Then worst-case complexity is a selection criterion.
- Which languages need the parser? One grammar for Java, Python and TypeScript points to ANTLR.

## Decisions

| Approach | Choose when | Price |
|---|---|---|
| Hand-written | Error messages and recovery are part of the product; the language is yours | More code, and ambiguity goes unnoticed |
| ANTLR 4 | Several target languages, existing grammar in `grammars-v4`, tooling matters | Runtime dependency; ambiguity resolved silently by order |
| Bison, Menhir, LALRPOP | You want *proof* that the grammar is unambiguous, and linear time | Conflicts to resolve; error handling takes work |
| PEG (pest, CPython's pegen) | Small formats, grammar and lexer together | Ordered choice hides mistakes; needs memoisation for linear time |
| Tree-sitter | Editors, code search, tolerant analysis | A concrete tree designed for tooling, not a validator |
| Existing parser library | The language is SQL, a mainstream language or a config format | None worth the comparison: look here first |

A combined route works well: keep an LR grammar in CI purely as an ambiguity check, and ship a hand-written parser tested against it.

## Workflow

1. **Collect 50 real inputs**, including the ugliest, and 20 broken ones.
2. **Prototype the difficult parts only**: expressions, optional terminators, context-dependent keywords, embedded languages.
3. **Resolve LR conflicts by understanding them.** `bison -Wcounterexamples` prints an input with two parses. Try `%define lr.type ielr` first, since LALR's state merging creates conflicts the grammar does not have.
4. **Use precedence declarations for expressions only.** Applied elsewhere they silence real ambiguity. Record the expected number with `%expect` so new conflicts fail the build.
5. **For ANTLR, parse in two stages**: SLL prediction with a bail-out error strategy, then full LL only after a failure. Profile with the parse-info classes to find decisions with long lookahead.
6. **Write the decision record** with the numbers from the broken inputs, not only from the good ones.

## Pitfalls

- **PEG order**: in `"in" / "int"` the second alternative can never match. Put the longer first, and add a negative lookahead for identifier characters.
- **PEG without memoisation** goes exponential with nested prefixes that share a beginning. Benchmark 30 nested parentheses before deciding.
- **ANTLR's lexer runs without knowledge of the parser.** Keywords that are also identifiers need a rule listing them, or lexer modes.
- **ANTLR's start rule without `EOF`** stops at the first text it cannot match and reports success.
- **Semantic actions in the grammar** tie it to one language and prevent reuse. Build a tree and walk it.
- **GLR accepts everything and returns several trees.** You still have to write the disambiguation.

## Verify

- The good inputs parse, and each tree is checked against expectation, not merely "no error".
- Each broken input gives a message a user could act on, with the right line. Show them to someone outside the team.
- A generated file 100 times larger takes about 100 times as long.
- Build time, generated code size and runtime dependency are recorded for the final candidates.

## References

- [Bison counterexamples](https://www.gnu.org/software/bison/manual/html_node/Counterexamples.html)
- [Bison LR table construction](https://www.gnu.org/software/bison/manual/html_node/LR-Table-Construction.html)
- [ANTLR 4 documentation](https://github.com/antlr/antlr4/blob/master/doc/index.md)
- [PEP 617: why CPython moved to a PEG parser](https://peps.python.org/pep-0617/)
