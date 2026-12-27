---
name: implement-parser-error-recovery
description: Make a parser continue after syntax errors with one good message per mistake and a usable partial tree, using synchronisation sets, missing-token insertion and error nodes. Use when one typo yields fifty errors, only the first error is reported, the parser hangs on bad input, or the IDE loses all completion while typing. Not for basic parsing; see build-recursive-descent-and-pratt-parsers.
license: MIT
metadata:
  subcategory: frontend
  technologies: any, bison, antlr
  stage: implement
  level: senior
  environment: any
  tools: fuzzer
  outputs: recovery strategy, diagnostic suppression, partial tree tests
  related: build-recursive-descent-and-pratt-parsers, build-hand-written-lexer, build-language-server, design-ast-and-visitors, choose-parser-generators
  version: '1.0'
  provenance: original
---

# Implement parser error recovery

End state: each user mistake gives about one diagnostic at the correct place, everything around it still parses, and the parser terminates on any input.

## Workflow

1. **Return a tree always.** Every node may have missing children or an `Error` child holding the skipped tokens. Nothing downstream may assume a complete tree, so make the accessors optional.
2. **Insert before you delete.** When the expected token is a delimiter and the current one can follow it, record "missing", consume nothing and continue. This handles the most frequent errors: absent semicolons, commas and closing brackets.
3. **Report at the end of the previous token**, not at the current one. "Expected `;`" belongs at the end of the line that lacks it, not on the next line.
4. **Pass recovery sets down.** Each construct knows the tokens that can start or end it. On an unexpected token inside a list:
   - If it starts an element, report a missing separator and parse the element.
   - If it belongs to an *enclosing* construct (`}`, `fn`, `class`), leave the list without consuming it.
   - Otherwise wrap this one token in an error node and continue.
5. **Anchor on strong keywords.** Tokens that only start a top-level item end every open block below it. A missing brace then damages a single function.
6. **Suppress cascades.** Stay silent until a few tokens have been accepted again; Bison waits for three. Later phases treat error nodes as a type compatible with everything and add no message.
7. **Guarantee progress with fuel.** Decrement a counter at each lookahead and reset it whenever a token is consumed. Reaching zero is a parser bug: abort loudly in tests, and force one token forward in release.

## Decisions

- **Unclosed brackets**: compare indentation at the point of failure. A closing brace indented less than its opener points at the inner block that was never closed, which gives a much better location than end of file.
- **Generated parsers**: in Bison use `%define parse.lac full` with `%define parse.error detailed`; without it, default reductions make the "expecting" list wrong. ANTLR already does single-token insertion and deletion; override `sync` for block-level anchors.
- **Compiler or IDE**: a batch compiler can stop after some 20 errors. An IDE needs precise structure around the cursor, where the code is *always* incomplete: `foo.` followed by a new statement must keep `foo` as the receiver.

## Pitfalls

- **Panic mode to the next semicolon** discards the opening brace of a following block, and then its closing brace ends the wrong scope.
- **Recovery inside a speculative parse** makes each attempt succeed. Disable insertion while backtracking.
- **"Unexpected token" with 40 alternatives** is noise. Name the construct instead: "expected an expression after `+`".
- **Error productions for common mistakes** (`=` for `==`, `elif` for `else if`) give the finest messages, but must not make the grammar ambiguous. Parse the mistake, report it, and build the intended node.
- **Code generation from a recovered tree.** Block output when any syntax error occurred.

## Verify

- For each file in a valid corpus, delete one token at a time. Record the median and maximum number of diagnostics, and keep the median at 1.
- In the same run, count how many top-level declarations survive. Losing more than the edited one shows a missing anchor.
- Truncate files at each byte: the parser returns, and every token appears exactly once in the tree.
- Keep snapshots of message, line and column for 50 typical mistakes, reviewed as text by a person.

## References

- [Resilient LL parsing tutorial](https://matklad.github.io/2023/05/21/resilient-ll-parsing-tutorial.html)
- [Bison error recovery](https://www.gnu.org/software/bison/manual/html_node/Error-Recovery.html)
- [rust-analyzer syntax trees](https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/syntax.md)
