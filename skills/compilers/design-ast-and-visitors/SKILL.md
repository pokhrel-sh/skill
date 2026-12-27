---
name: design-ast-and-visitors
description: Design syntax tree data structures and traversals for a compiler, linter or formatter, covering arenas, node ids, side tables, lossless trees and rewriting. Use when adding a node type breaks silently ignored passes, borrow or ownership problems block tree rewrites, deep trees overflow the stack on drop, or a formatter loses comments. Not for the optimiser's IR; see design-ssa-intermediate-representation.
license: MIT
metadata:
  subcategory: frontend
  technologies: any, rust, typescript, c++, java
  stage: design
  level: mid
  environment: any
  tools: none
  outputs: node definitions, traversal api, side table layout, rewrite rules
  related: build-recursive-descent-and-pratt-parsers, design-ssa-intermediate-representation, write-codemods-with-ast-tools, write-static-analysis-rules, make-illegal-states-unrepresentable
  version: '1.0'
  provenance: original
---

# Design ASTs and visitors

End state: each compiler phase has data it can trust, adding a node kind fails to compile until every relevant pass handles it, and trees are cheap to build and drop.

## Decisions

| Consumer | Tree |
|---|---|
| Batch compiler | Abstract tree without trivia; spans only |
| Formatter, refactoring tool, language server | Lossless tree with every token, comment and error; typed views on top |
| Both | Lossless tree from the parser, lowered to a smaller tree for analysis |

- **References or indices.** An arena of nodes with `u32` ids halves pointer size, gives stable keys for side tables, serialises directly and avoids ownership cycles. The price is that ids are not checked against the arena they came from; wrap them in distinct types per arena.
- **Annotations go in side tables**, `types[expr_id]`, rather than nullable fields. A nullable `type` field invites reading it before the phase that fills it. Separate tree types per phase give the strongest guarantee when the phases really differ.
- **Exhaustive match or visitor.** With sum types, match without a wildcard arm. In class-based languages use a visitor whose methods are abstract. A visitor with default "do nothing" methods is precisely how new nodes get skipped.

## Workflow

1. **List the node kinds and their children**, then generate the definitions, visitors, printers and equality from that list with a macro or a small script. Hand-maintained traversals drift.
2. **Give each node a span**, and separate spans for parts that diagnostics point at: the operator, the function name.
3. **Keep surface syntax until analysis has finished.** Desugaring `for` before type checking makes errors mention variables the user never wrote. If you do it, mark synthetic nodes with their origin.
4. **Provide two traversals**: a read-only walk with pre-order and post-order hooks that can skip children, and a rewriting fold that returns the replacement.
5. **Fuse small passes** only if profiling shows traversal cost. Separate passes are easier to test.
6. **Write a stable dump format** (S-expressions or JSON) first. Every later test uses it.

## Pitfalls

- **Recursive destruction overflows the stack.** `a+a+a...` with 100,000 terms is a left-deep tree, and dropping nested boxes recurses once per level. An arena avoids it; otherwise drop iteratively. Traversal has the same problem, so either limit depth in the parser or keep an explicit work list.
- **Parent pointers** make each rewrite touch the children as well. Compute a parent table when a pass needs it.
- **Changing a child list during iteration** skips or repeats nodes. Collect the edits, then apply them, for text edits from last to first.
- **Comments attached to the nearest node** move strangely when that node is deleted. Decide on leading and trailing ownership rules, and test them on commented-out code.
- **Shared subtrees** created by desugaring (`x += f()` duplicating `f()`) cause double evaluation, and corrupt side tables that are keyed by id.
- **Structural equality that includes spans** makes each comparison false. Offer a variant that ignores them.

## Verify

- Add a dummy node kind: the build must fail in every pass that needs to know about it.
- Lossless trees print back to the exact source for the entire corpus.
- For abstract trees, parse, print and parse again gives an equal tree, ignoring spans.
- A one-million-term expression can be built, walked and freed, or is rejected with a diagnostic.
- Measure bytes per node on a real program. Enums in particular grow to the size of their largest variant, so box the rare large ones.

## References

- [rust-analyzer: syntax tree design](https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/syntax.md)
- [Clang internals: the AST library](https://clang.llvm.org/docs/InternalsManual.html#the-ast-library)
- [Python abstract grammar in ASDL](https://docs.python.org/3/library/ast.html#abstract-grammar)
