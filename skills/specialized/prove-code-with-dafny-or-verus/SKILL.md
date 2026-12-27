---
name: prove-code-with-dafny-or-verus
description: Prove functional correctness of critical code with Dafny or Verus by writing contracts, loop invariants and lemmas, and keeping proofs fast and stable. Use when a verifier says a postcondition might not hold or a loop invariant is not maintained, proofs time out or break after unrelated edits, or a parser, allocator or crypto routine must be bug-free. Not for checking a protocol design; see model-protocols-with-tla-plus.
license: MIT
metadata:
  subcategory: formal-methods
  technologies: dafny, verus, rust
  stage: implement
  level: staff
  environment: any
  tools: dafny, verus
  outputs: verified module, trusted-assumption list, proof stability report
  related: model-protocols-with-tla-plus, verify-programs-with-smt-solvers, audit-rust-unsafe-code-with-miri, write-property-based-tests, define-formal-semantics
  version: '1.0'
  provenance: original
---

# Prove code with Dafny or Verus

End state: a small module whose contract a reviewer can read in minutes, verified in CI with stable resource use, plus an explicit list of what is trusted.

## Decisions

| | Dafny | Verus |
|---|---|---|
| Choose when | New component, compiled to C#, Java, Go, JavaScript or Python | Code must be Rust, with ownership and performance kept |
| Specification level | Sequences, sets, maps, classes with dynamic frames | `spec`, `proof` and `exec` modes; ghost code is erased |
| Maturity | Documented, stable releases | Moves quickly; pin the release and its matching Rust toolchain |

Prove a kernel of a few hundred lines and use property-based tests outside it. For a pure "does not panic" goal, a bounded model checker is far cheaper.

## Workflow

1. **Write the contract and have a second person attack it.** `ensures sorted(result)` is satisfied by returning an empty list; it also needs "is a permutation of the input". Most verified bugs live in the specification.
2. **Model the abstract state** as a mathematical sequence or map, and link it to the concrete fields by one well-formedness predicate.
3. **Verify absence of overflow and out-of-range access first**, functional properties afterwards.
4. **Derive loop invariants from the postcondition**: replace the final bound with the loop variable, then add bounds on that variable.

   ```dafny
   method Find(a: array<int>, key: int) returns (r: int)
     ensures 0 <= r < a.Length ==> a[r] == key
     ensures r < 0 ==> forall k :: 0 <= k < a.Length ==> a[k] != key
     ensures -1 <= r < a.Length
   {
     var i := 0;
     while i < a.Length
       invariant 0 <= i <= a.Length
       invariant forall k :: 0 <= k < i ==> a[k] != key
     {
       if a[i] == key { return i; }
       i := i + 1;
     }
     return -1;
   }
   ```

5. **Debug by bisecting with `assert`.** Move an assertion backwards from the failure until it passes; the missing fact lies in between. A failed proof is not a counterexample, merely an unproved claim.
6. **Extract lemmas** for nonlinear arithmetic, sequence equality and induction. In Verus these need `by (nonlinear_arith)`, extensional `=~=`, and a `proof fn` with `decreases`.

## Keeping proofs stable

- Dafny: `dafny measure-complexity FILE --iterations 10 --log-format csv` varies the solver seed. The maintainers suggest a coefficient of variation under 20 percent for resource count. `--isolate-assertions` locates the expensive one.
- Verus: `--time` shows where effort goes; the quantifier profiler shows trigger loops.
- Make definitions `opaque` and `reveal` them where needed. Raising the resource limit postpones the problem.

## Pitfalls

- After a loop, the verifier knows only the invariant and the negated guard. Facts established before the loop about variables the loop modifies are lost.
- In current Verus, postconditions about a `&mut` argument use `*final(x)` and `*old(x)`. Older tutorials that write plain `*x` no longer verify.
- `assume`, `{:axiom}`, `{:extern}`, `external_body` and `assume_specification` are holes. Grep for them in CI and require a justification.
- Preconditions are erased. Unverified callers can violate them, so check inputs at the boundary at run time.
- A contradictory precondition proves everything. Try `assert false` in the body: if it passes, the contract is unsatisfiable.

## Verify

- Mutate the implementation (`<` to `<=`, swap two statements); verification fails each time.
- A concrete test calls the function and confirms the contract is useful to a caller.
- CI fails on any new trusted assumption and on resource use above a recorded bound.

## References

- [Dafny verification optimisation](https://dafny.org/latest/VerificationOptimization/VerificationOptimization)
- [Dafny reference manual](https://dafny.org/latest/DafnyRef/DafnyRef)
- [Verus guide, mutable references](https://verus-lang.github.io/verus/guide/mutable-references.html)
- [Verus guide, assumptions and trusted components](https://verus-lang.github.io/verus/guide/tcb.html)
