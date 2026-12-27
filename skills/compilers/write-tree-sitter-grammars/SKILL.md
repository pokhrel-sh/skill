---
name: write-tree-sitter-grammars
description: Write, test and tune Tree-sitter grammars, including precedence, GLR conflicts, external scanners, fields and highlight queries. Use when tree-sitter generate reports "Unresolved conflict for symbol sequence", parser.c is enormous, valid code yields ERROR nodes, or editor highlighting flickers while typing. Not for compiler front ends that must reject bad input; see choose-parser-generators.
license: MIT
metadata:
  subcategory: frontend
  technologies: tree-sitter, javascript, c
  stage: implement
  level: mid
  environment: any
  tools: tree-sitter cli, node
  outputs: grammar.js, external scanner, corpus tests, query files
  related: choose-parser-generators, implement-parser-error-recovery, build-language-server, write-codemods-with-ast-tools
  version: '1.0'
  provenance: original
---

# Write Tree-sitter grammars

End state: a grammar that parses a real corpus without `ERROR` nodes, produces a tree that is pleasant to query, and keeps its state count under control.

Commands were checked with CLI 0.27, which generates ABI 15 by default. Editors embed their own library; if one cannot load the parser, generate with `--abi 14`.

## Workflow

1. **Model the tree for its users**, not the specification. Hide wrapper rules with a leading underscore, name children with `field()`, and flatten the specification's 15-level expression ladder into one rule with numeric precedence.
2. **Write rules from the outside in**, with a corpus test for each:

   ```javascript
   module.exports = grammar({
     name: 'mini',
     word: $ => $.identifier,
     extras: $ => [/\s/, $.comment],
     rules: {
       source_file: $ => repeat($._statement),
       _statement: $ => seq(field('value', $._expression), ';'),
       _expression: $ => choice($.identifier, $.number, $.binary_expression),
       binary_expression: $ => choice(
         ...[['+', 1], ['*', 2]].map(([op, p]) => prec.left(p,
           seq(field('left', $._expression), field('operator', op), field('right', $._expression))))),
       identifier: _ => /[a-zA-Z_]\w*/,
       number: _ => /\d+/,
       comment: _ => token(seq('//', /.*/)),
     },
   });
   ```

3. **Resolve conflicts in this order**: restructure the rule; add `prec.left` or `prec.right` for associativity; use named precedences between rules; and only for true ambiguity, list the pair in `conflicts`, which makes the parser fork at run time.
4. **Set `word`** to the identifier token. It enables keyword extraction, which shrinks the lexer and prevents `instanceofx` from matching a keyword where an identifier is not allowed.
5. **Use an external scanner** (`src/scanner.c`) only for what a regular lexer cannot do: indentation, heredocs, nested comments, raw string delimiters.
6. **Write queries** (`highlights.scm`, `locals.scm`, `injections.scm`) and test them with files in `test/highlight`.

## Decisions

- **`prec` or `token(prec())`**: the first resolves parse conflicts; the second resolves which token wins when two match text of the same length. Using the wrong one has no visible effect.
- **Strict or permissive**: accept slightly more than the language does. Rejecting trailing commas or later syntax costs users their highlighting and helps no one.
- **State count**: run `tree-sitter generate --report-states-for-rule -` and look at the largest rules. Optional elements in sequence multiply states; `repeat(choice(...))` with later validation collapses them.

## Pitfalls

- **Scanner state lost.** All state must go through `serialize` and `deserialize`, within the 1,024-byte buffer. State kept elsewhere works on full parses and corrupts incremental ones, which looks like flicker.
- **The scanner is called during error recovery with every symbol marked valid.** Add a sentinel external token that no rule uses, and return false when it is valid.
- **An external rule that matches empty text** repeatedly loops forever.
- **`tree-sitter test -u` refuses to write trees containing `ERROR` or `MISSING`.** For intentional failures put `:error` below the test name.
- **Field names are not compared** in corpus tests unless the expected tree includes them; a renamed field breaks queries while tests stay green.

## Verify

- `tree-sitter parse -q --stat --paths files.txt` over a large real-world corpus reports the success rate. Track it in CI.
- `tree-sitter parse` exits with status 1 for trees with `ERROR` *or* `MISSING` nodes, so a script needs no output parsing.
- `tree-sitter fuzz` applies random edits and compares incremental with fresh parses.
- Delete a closing brace in the middle of a file: the damage remains local rather than turning everything below into one error.

## References

- [Writing the grammar](https://tree-sitter.github.io/tree-sitter/creating-parsers/3-writing-the-grammar.html)
- [External scanners](https://tree-sitter.github.io/tree-sitter/creating-parsers/4-external-scanners.html)
- [Writing tests](https://tree-sitter.github.io/tree-sitter/creating-parsers/5-writing-tests.html)
