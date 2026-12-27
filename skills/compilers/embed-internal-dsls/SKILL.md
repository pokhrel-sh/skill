---
name: embed-internal-dsls
description: Build fluent or operator-based DSLs inside Python, Kotlin, Ruby, Swift or C++ without the traps of the host language. Use when a query, builder or test API should read like the domain, when overloaded operators give wrong results silently, when nested builder blocks resolve to the wrong receiver, or when lazily evaluated expressions dangle. Not for separate file formats; see design-external-domain-specific-languages.
license: MIT
metadata:
  subcategory: tooling
  technologies: python, kotlin, ruby, swift, c++
  stage: design
  level: senior
  environment: any
  tools: none
  outputs: dsl api, expression tree, misuse tests
  related: design-external-domain-specific-languages, design-ast-and-visitors, design-error-messages, design-typescript-discriminated-unions
  version: '1.0'
  provenance: original
---

# Embed an internal DSL

End state: expressions build an inspectable tree, misuse fails at the line that caused it, and nobody needs to know the host language's precedence table to be safe.

## Workflow

1. **Start from calls and named arguments.** Add operators or block syntax only where they clearly read better, since each one inherits host rules you cannot change.
2. **Build data, then interpret it.** Every operation returns a node; a separate step executes, prints or compiles the tree. This gives you logging, optimisation and tests without executing anything.
3. **Capture the call site when a node is created**, for example with `sys._getframe(1)` in Python. Errors surface at execution, far from the line that is wrong.
4. **Block the dangerous host operations explicitly** (see the table).
5. **Add an escape hatch**: one documented way to inject a raw fragment, visibly named, so users do not fork the library over a single missing feature.

## Host traps

| Host | Trap | Defence |
|---|---|---|
| Python | `&` binds tighter than `==`, so `a == 1 & b == 2` groups as `a == (1 & b) == 2` | Raise in `__bool__`; document parentheses |
| Python | `and`, `or` and `not` cannot be overloaded, and `1 < x < 5` means `(1 < x) and (x < 5)`; the first half vanishes without an error | Raise in `__bool__`; provide `between()` |
| Python | Defining `__eq__` sets `__hash__` to None, and `node in list` succeeds for any truthy result | Define `__hash__` by identity |
| Kotlin | An inner builder lambda can call the outer receiver's functions by accident | Annotate receivers with `@DslMarker` |
| Ruby | `instance_eval` changes `self`, so instance variables and private helpers of the caller disappear | Yield the builder when the block takes an argument |
| C++ | An expression template stored with `auto` keeps references to dead temporaries | Return by value, or provide `eval()` and document it |
| Swift | Large result-builder bodies fail with "unable to type-check this expression in reasonable time" | Split into smaller builders; give explicit types |

The most valuable three lines in a Python DSL:

```python
class Node:
    def __bool__(self):
        raise TypeError("use & | ~ with parentheses; 'and', 'or', 'not' and chained comparisons do not work here")
```

## Pitfalls

- **Mutable fluent builders.** If `q.where(...)` both mutates and returns `self`, two queries derived from one base contaminate each other. Return a new object.
- **`method_missing` or `__getattr__` that accepts every name** turns typos into valid programs. Check against a schema, and implement `respond_to_missing?` in Ruby.
- **Global registration during import** makes meaning depend on import order. Collect into an explicit context object.
- **Hidden execution.** Iterating, printing in a debugger or taking `len()` must not trigger remote work without an obvious call.
- **Type checkers see lies.** An `__eq__` that returns a node violates the declared `bool`; ship annotations or stubs that describe the real result.

## Verify

- A misuse suite: every trap row relevant to your host must raise, with a message naming the correct spelling and the user's file and line.
- Golden tests on the rendered tree for each operator pair, covering precedence without parentheses.
- Derive two expressions from one shared base and assert that neither changed the other.
- In C++, run the examples under AddressSanitizer with `auto` variables and `-O2`.

## References

- [Python operator precedence](https://docs.python.org/3/reference/expressions.html#operator-precedence)
- [Kotlin type-safe builders and DslMarker](https://kotlinlang.org/docs/type-safe-builders.html)
- [Eigen: common pitfalls with auto](https://libeigen.gitlab.io/eigen/docs-nightly/TopicPitfalls.html)
