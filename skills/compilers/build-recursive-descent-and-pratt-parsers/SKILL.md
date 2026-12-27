---
name: build-recursive-descent-and-pratt-parsers
description: Write a parser by hand with recursive descent for statements and binding powers for expressions, covering associativity, prefix and postfix operators and ambiguous syntax. Use when operator precedence comes out wrong, 2^3^4 or -2^2 groups badly, the parser loops forever on left recursion, or deep nesting overflows the stack. Not for tool selection; see choose-parser-generators.
license: MIT
metadata:
  subcategory: frontend
  technologies: any, python, rust, typescript
  stage: implement
  level: mid
  environment: any
  tools: none
  outputs: parser, binding power table, precedence tests
  related: build-hand-written-lexer, implement-parser-error-recovery, design-ast-and-visitors, choose-parser-generators, design-external-domain-specific-languages
  version: '1.0'
  provenance: original
---

# Build recursive descent and Pratt parsers

End state: one function per statement form, one loop for all expressions, and a table that states precedence in a single place.

## Workflow

1. **Give each statement and declaration its own function**, chosen by the first token. If two forms share a prefix, parse the shared part and then decide. Restrict unlimited backtracking to the few places that need it.
2. **Use binding powers for expressions.** Each infix operator has a left and a right number. Left associative: right is larger. Right associative: right is smaller.

   ```python
   INFIX = {"=": (2, 1), "<": (5, 6), "+": (10, 11), "-": (10, 11), "*": (20, 21), "^": (31, 30)}
   PREFIX = {"-": 25}
   POSTFIX = {"(": 40, "?": 40}
   NONASSOC = {"<"}

   def expr(p, min_bp=0):
       tok = p.next()
       if tok in PREFIX:
           left = (tok, expr(p, PREFIX[tok]))
       elif tok == "(":
           left = expr(p, 0)
           p.expect(")")
       else:
           left = p.atom(tok)
       last = None
       while True:
           op = p.peek()
           if op in POSTFIX and POSTFIX[op] >= min_bp:
               left = p.postfix(p.next(), left)
               continue
           if op not in INFIX or INFIX[op][0] < min_bp:
               return left
           if op in NONASSOC and last in NONASSOC:
               p.error("comparison operators cannot be chained")
           p.next()
           left, last = (op, left, expr(p, INFIX[op][1])), op
   ```

3. **Place prefix operators deliberately.** With the table above `-2^2` is `-(2^2)` and `-a*b` is `(-a)*b`. JavaScript rejects `-2 ** 2` outright, which is a sound choice for a new language.
4. **Treat calls, indexing and field access as postfix operators** in the same loop, so `f(a)(b).c` needs no special case.
5. **Bound recursion.** Count depth and report an error at a limit you tested against your smallest thread stack. Ten thousand opening brackets is a one-line denial of service.
6. **Assert progress.** Every loop that parses a list must consume a token on each pass or leave.

## Decisions

- **Generics or comparison**: `f(a<b, c>(d))` has two readings. Options are a distinct syntax (Rust's `::<`), trial parsing with a check on the following token (C#), or brackets that are not operators. Decide while the syntax can still change.
- **Assignment targets and arrow parameters**: parse the general expression, then validate and convert it to a pattern. Looking ahead for `=` or `=>` is unbounded.
- **Struct literals in conditions**: `if x {` needs a "no struct literal" flag, passed down and reset inside parentheses.
- **User-defined operators**: parse a flat list first and resolve precedence after the operator declarations are known.

## Pitfalls

- **Left recursion** in a grammar copied from a specification becomes infinite recursion. Turn it into a loop.
- **Dropping parentheses** loses information that formatters and lints such as "assignment in condition" need. Keep a node.
- **Spans that miss the operand.** The node starts where the *left* operand started, which is before the operator was seen. Save the position at the top of `expr`.
- **Precedence copied from C** includes `a & b == c` parsing as `a & (b == c)`. Requiring parentheses between unrelated groups avoids importing the mistake.

## Verify

- Print the tree with full parentheses and compare: `a-b-c`, `a=b=c`, `2^-3`, `-f(x)`, `a+b*c<d`, and an error for `a<b<c`.
- Random trees printed with minimal parentheses and parsed again are unchanged. This finds nearly every table mistake.
- 100,000 nested brackets, and as many chained prefix operators, yield a diagnostic and no crash.
- Parsing time doubles when the input doubles, including on unclosed generics.

## References

- [Simple but powerful Pratt parsing](https://matklad.github.io/2020/04/13/simple-but-powerful-pratt-parsing.html)
- [Clang internals: the parser library](https://clang.llvm.org/docs/InternalsManual.html)
