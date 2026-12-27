---
name: define-formal-semantics
description: Write an executable or mechanised operational semantics for a language, IR or protocol and test implementations against it. Use when two implementations disagree and the prose specification is ambiguous, when an optimisation needs a precise notion of equivalence, or when undefined, error and non-terminating behaviour are being confused. Not for proving individual programs; see verify-programs-with-smt-solvers.
license: MIT
metadata:
  subcategory: verification
  technologies: plt redex, k framework, rocq, lean
  stage: design
  level: staff
  environment: any
  tools: redex
  outputs: abstract syntax, reduction rules, conformance tests
  related: verify-programs-with-smt-solvers, design-external-domain-specific-languages, fuzz-compilers-differentially, model-protocols-with-tla-plus
  version: '1.0'
  provenance: original
---

# Define formal semantics

End state: rules that run, that agree with the reference implementation on its test suite, and that decide disputes the prose cannot.

## Pick style and tool

| Goal | Style | Tool |
|---|---|---|
| Explore and test a design in days | Small-step with evaluation contexts | PLT Redex |
| Executable semantics of a full, large language | Rewriting over a configuration | K Framework |
| Machine-checked proofs, such as type soundness | Inductive relations | Rocq or Lean |
| Document a terminating expression language | Big-step | Paper rules plus an interpreter |

Prefer small-step whenever programs can loop, fail or interleave. A big-step judgement has no derivation for a diverging program and none for a stuck one, so the two look the same. That is precisely the difference you need when arguing about undefined behaviour.

## Workflow

1. **Reduce the language to a core.** Give surface forms a desugaring, tested separately. Twenty core constructs can be reasoned about; eighty cannot.
2. **Name the machine state**: expression, store, stack or continuation, output trace. Whatever is missing here cannot be specified later. Printing needs a trace; aliasing needs a store with locations.
3. **Classify every outcome explicitly**: value, language-level error, undefined, or steps forever. Give errors rules of their own. Reserve "no rule applies" for the undefined case, and list those states on purpose.
4. **Encode evaluation order in the context grammar.** For left-to-right application:

   ```text
   E ::= [] | (E e) | (v E)
   (E[(lambda x. e) v], S)  -->  (E[e{x := v}], S)
   ```

   If the order is unspecified, say so with nondeterministic contexts, and expect a set of results.
5. **Run it against the implementation's test suite early**, after the first five constructs. Most disagreements appear then.
6. **State the properties you rely on**: determinism, progress, preservation. Check them randomly before trying to prove them. Redex offers `redex-check` for this purpose, and it kills most false lemmas within minutes.
7. **Write down each disagreement as a decision** with the program, the two results and the chosen rule.

## Pitfalls

- **Substitution captures variables** unless binding is declared. In Redex, use `#:binding-forms`; in a proof assistant, choose a representation such as de Bruijn indexes before writing any rule.
- **Overlapping rules** make the semantics nondeterministic by accident. Ask for all reductions of each test program and flag any with more than one.
- **Encoding your current bugs.** Copying the interpreter line by line yields a specification that cannot contradict it. Write from intent, then compare.
- **Integer overflow and float printing** are left out as detail, and then account for most conformance failures. Specify them in the first version.
- **Concurrency by interleaving** assumes sequential consistency. For weak memory you need an axiomatic or promise-style model, and that is a different project.

## Verify

- The executable semantics reproduces the expected output of the whole conformance suite, with an explicit list of exclusions.
- Randomly generated well-typed programs never get stuck, except in states you listed as undefined.
- For each pair of rules, one test distinguishes them. Delete a rule and confirm that some test fails.
- Compare the compiler, the interpreter and the model three ways on random programs. The odd one out is the bug, and sometimes it is the model.

## References

- [PLT Redex documentation](https://docs.racket-lang.org/redex/)
- [Software Foundations: small-step operational semantics](https://softwarefoundations.cis.upenn.edu/plf-current/Smallstep.html)
- [WebAssembly specification: execution](https://webassembly.github.io/spec/core/exec/index.html)
