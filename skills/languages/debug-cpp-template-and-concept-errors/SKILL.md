---
name: debug-cpp-template-and-concept-errors
description: Turn a wall of C++ template or concept diagnostics into one failing requirement and a small fix. Use when the compiler prints hundreds of lines ending in "required from here", "constraints not satisfied", "no matching function for call", "call is ambiguous" between constrained overloads, or a concept passes for a type that should fail.
license: MIT
metadata:
  subcategory: cpp
  technologies: c++, gcc, clang
  stage: debug
  level: senior
  environment: any
  tools: gcc, clang
  outputs: isolated failing constraint, corrected template or concept, compile-time tests
  related: reduce-cpp-compile-times, reduce-bugs-to-minimal-reproductions, apply-cpp-raii-and-smart-pointer-ownership
  version: '1.0'
  provenance: original
---

# Debug C++ template and concept errors

End state: the exact unmet expression is identified, fixed at the right level, and pinned by a `static_assert` so the next failure is one line long.

## Workflow

1. **Compile one file, first error only.** Take the command from `compile_commands.json`, then add `-fsyntax-only` with `-fmax-errors=1` (GCC) or `-ferror-limit=1` (Clang). Later errors are usually fallout.
2. **Read from both ends.** The first `error:` line gives the symptom. The last "required from here" or "in instantiation of" note that lies in *your* code gives the call to fix. Skip the library frames between them.
3. **Ask for more depth only where needed.**

   | Need | GCC | Clang |
   |---|---|---|
   | Why a nested concept failed | `-fconcepts-diagnostics-depth=5` (the default stops early) | Printed by default |
   | Full instantiation stack | `-ftemplate-backtrace-limit=0` | same flag |
   | How two long types differ | `-fdiagnostics-show-template-tree` | same, plus `-fno-elide-type` |

   Run the other compiler too. For concept failures the second opinion is often the readable one.
4. **Make the compiler print a type** by using an undefined template; the error text contains the full type.

   ```cpp
   template <class...> struct show_type;   // never defined
   show_type<decltype(expr), std::iter_reference_t<It>> probe;
   ```

5. **Test the requirement directly**: `static_assert(std::ranges::forward_range<MyRange>);` next to the type. Walk down the concept hierarchy (`input_range`, then `forward_range`) until one fails, then check its individual expressions.
6. **Fix at the owner.** If your type should model the concept, repair the type. If the concept asks for more than the function body uses, loosen the concept.

## Pitfalls

- **`{ f(x) } -> std::same_as<int>` checks `decltype((f(x)))`.** For a member access or a function returning a reference that is `int&`, so the check fails. Use `std::convertible_to<int>` or `same_as<int&>`.
- **`requires { sizeof(T) == 4; }` is always satisfied.** It only checks that the expression compiles. Write `requires { requires sizeof(T) == 4; }`, or drop the inner braces and use a plain clause.
- **Overloads constrained by raw traits do not order.** `requires std::is_integral_v<T>` and `requires std::is_integral_v<T> && Small<T>` are ambiguous, since subsumption works only through named concepts. Wrap the trait in a concept.
- **Concept results are cached.** Checking a concept while the class is still incomplete, for instance inside its own body, can lock in `false`, and a differing later answer is ill-formed without a diagnostic. Assert after the closing brace.
- **`const` is a frequent silent culprit.** A range with only a non-const `begin()` fails when taken by `const T&`; the message blames `begin`, not the parameter.
- **"expected primary-expression before '>' token"** means a missing `template` keyword on a dependent member call: `obj.template get<0>()`.
- **`static_assert(false)` in an uninstantiated branch** is accepted from GCC 13 and Clang 17; older compilers need a dependent false value.

## Verify

- The original translation unit builds with both GCC and Clang, if the project supports both.
- Keep positive and negative compile-time tests: `static_assert(C<Good>); static_assert(!C<Bad>);`.
- Deliberately pass a wrong type at the public entry point. The error should name your concept within the first few lines.

## References

- [GCC C++ dialect options](https://gcc.gnu.org/onlinedocs/gcc/C_002b_002b-Dialect-Options.html)
- [Clang user manual: controlling diagnostics](https://clang.llvm.org/docs/UsersManual.html#options-to-control-error-and-warning-messages)
- [Constraints and concepts, including subsumption](https://en.cppreference.com/w/cpp/language/constraints)
