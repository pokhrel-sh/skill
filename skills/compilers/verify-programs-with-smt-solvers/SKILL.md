---
name: verify-programs-with-smt-solvers
description: Prove or refute program properties using Z3, CBMC or Dafny, with sound encodings and checks for vacuous proofs. Use when overflow, bounds or equivalence of a tricky routine must hold for all inputs, when Z3 answers unknown or times out, or when a proof passes suspiciously easily. Not for distributed protocol design; see model-protocols-with-tla-plus.
license: MIT
metadata:
  subcategory: verification
  technologies: z3, cbmc, dafny
  stage: test
  level: senior
  environment: any
  tools: z3, cbmc, dafny
  outputs: encoded properties, proofs or counterexamples, assumption list
  related: define-formal-semantics, model-protocols-with-tla-plus, write-property-based-tests, prevent-c-undefined-behavior
  version: '1.0'
  provenance: original
---

# Verify programs with SMT solvers

End state: a stated property, a proof or a concrete counterexample, and an explicit list of what was assumed or bounded.

## Choose the tool

| Task | Tool |
|---|---|
| Equivalence or identity of loop-free integer code | Z3 with bit-vectors |
| Existing C, memory safety, small bounded loops | CBMC |
| Unbounded loops, data structures, new code | Dafny, with invariants you write |

## Workflow

1. **State the property as an equation or assertion**, and get a second person to agree it is the right one.
2. **Assert the negation and ask for a model.** `unsat` means that no counterexample exists. The classic midpoint bug takes one query:

   ```text
   (declare-const lo (_ BitVec 32)) (declare-const hi (_ BitVec 32))
   (define-fun mid () (_ BitVec 32) (bvsdiv (bvadd lo hi) #x00000002))
   (assert (and (bvsle #x00000000 lo) (bvsle lo hi)))
   (assert (not (and (bvsle lo mid) (bvsle mid hi))))
   (check-sat) (get-model)
   ```

   Z3 answers `sat`, with values whose sum overflows.
3. **Choose integers honestly.** `Int` is unbounded mathematics and proves the midpoint code correct. Machine arithmetic needs bit-vectors, and signedness lives in the operator (`bvslt` or `bvult`), not in the type.
4. **Check that the assumptions are satisfiable.** Replace the goal with `false`. If that also verifies, a contradictory precondition proved everything.
5. **Replay each counterexample on the real code.** If it does not reproduce, the encoding is wrong.
6. **Record bounds and assumptions beside the proof**, since "verified up to 8 iterations" is a different claim from "verified".

## When the solver struggles

- `unknown` and a timeout are not results. Never map them to pass in a script.
- Multiplying two variables is the usual cause: nonlinear integers are undecidable, and wide bit-vector multiplication is slow. Try at 8 bits first, split on cases, or add the needed algebraic fact as a lemma.
- For quantifiers, look for matching loops, where instantiating an axiom creates a term that triggers it again. Give explicit `:pattern` annotations.
- In Dafny, use `--isolate-assertions` to find the expensive one, then add an intermediate `assert`.

## Pitfalls

- **CBMC without unwinding assertions proves nothing past the bound.** Pass `--unwind N --unwinding-assertions`. Version 6 turned many checks on by default, so confirm what your version enables with `cbmc --help`.
- **Brittle proofs** break after an unrelated edit or a solver upgrade. Pin the solver version, and prefer a deterministic resource limit over wall-clock time.
- **`assume` and external function contracts are axioms.** Grep for them, since one wrong contract makes the entire result worthless.
- **Division, shifts and remainder** have solver semantics that differ from C: `bvudiv` by zero returns all ones instead of trapping. Add the definedness check yourself.

## Verify

- Mutate the code (flip `<` to `<=`, drop a mask). The proof must fail with a sensible counterexample.
- Run the same proof under several values of `smt.random_seed`. One that passes on only some seeds will break in CI.
- Have an ordinary test exercise the verified function in its shipped build. The proof covers the model, not your compiler flags.

## References

- [Z3 guide: quantifiers and patterns](https://microsoft.github.io/z3guide/docs/logic/Quantifiers/)
- [CBMC documentation](https://diffblue.github.io/cbmc/)
- [Dafny reference manual](https://dafny.org/latest/DafnyRef/DafnyRef)
