---
name: implement-zero-knowledge-proofs
description: Write zero-knowledge circuits and integrate provers and verifiers without under-constrained signals, replayable proofs or unsafe setups. Use when building with Circom, Noir or a zkVM, when a forged witness is accepted, proving runs out of memory, or a contract verifier accepts the same proof twice. Not for computing on encrypted inputs; see use-homomorphic-encryption.
license: MIT
metadata:
  subcategory: private-computation
  technologies: circom, noir, zkvm, solidity
  stage: implement
  level: staff
  environment: any
  tools: circom or noir toolchain
  outputs: statement specification, constrained circuit, negative tests, verifier integration
  related: use-homomorphic-encryption, secure-solidity-contracts, choose-cryptographic-primitives, prove-code-with-dafny-or-verus
  version: '1.0'
  provenance: original
---

# Implement zero-knowledge proofs

End state: a written statement of what is public, private and proved; a circuit in which every signal is constrained; and tests showing that false witnesses fail.

## Workflow

1. **Write the statement in one paragraph.** "I know a birth date, signed by issuer K, that is at least 18 years before public date D." The signature clause matters: without an authenticated source the user simply invents a birth date.
2. **Choose the system.**

   | Need | Choose |
   |---|---|
   | Smallest proof, cheapest on-chain check | Groth16; needs a trusted setup per circuit |
   | Circuit changes often | A PLONK-family system with a universal setup |
   | No trusted setup, plausible post-quantum security | STARK; proofs are much larger |
   | Complex logic, ordinary Rust code | A zkVM; far more proving work, less custom circuit risk |

3. **Express constraints separately from computation.** In Circom `<--` assigns without constraining, whereas `<==` does both. In Noir, results of `unconstrained` functions must be asserted afterwards. Each such place needs a comment proving that the constraint determines the value uniquely.
4. **Range-check everything.** Field elements wrap modulo a prime of about 254 bits, so -1 is a huge valid number. Comparators such as circomlib's `LessThan(n)` are sound only if both inputs are already known to fit n bits.
5. **Bind the context into the public inputs**: chain ID, contract, recipient, action and expiry. Otherwise a proof copied from the mempool works for someone else.
6. **Prevent reuse with a nullifier**, a hash of a secret and the context, recorded by the verifier.
7. **Use hash functions made for circuits**, such as Poseidon, inside; SHA-256 costs far more constraints. Use the same parameters on both sides.

## Pitfalls

- **Under-constrained circuits are the dominant bug class.** Honest tests pass, since honest provers compute the correct value. Only an adversarial witness exposes it.
- Decomposing into 254 bits permits two representations of small numbers, because the value plus the prime may still fit. Use the strict variants.
- Public inputs above the field modulus alias to smaller values. The verifier contract must reject inputs not below the modulus, or one nullifier can be spent twice.
- Division: `a / b` as a hint requires both `q * b === a` and `b != 0`.
- Groth16 proofs can be re-randomised by anyone. Do not use the proof bytes as a unique ID.
- With a trusted setup, whoever knows the secret forges proofs. Use a public multi-party ceremony and publish the transcript.
- "Zero knowledge" ends where metadata starts: IP address, timing and the size of the anonymity set identify people. A set of five users hides little.
- Some zkVM modes emphasise succinctness and are not zero-knowledge by default. Read the project's claim.

## Verify

- For every signal, alter the witness by hand and require verification to fail. Automate this mutation.
- Run a static analyser for under-constrained signals, for example `circomspect`, and justify each finding.
- Test boundaries: exactly 18 years, one day less, zero, the modulus minus one.
- The verifier rejects a repeated nullifier, another recipient, and an expired proof.
- An independent circuit audit precedes real value; general application audits rarely cover this.

## References

- [Circom signals and constraints](https://github.com/iden3/circom/blob/master/mkdocs/docs/circom-language/signals.md)
- [Noir unconstrained functions](https://noir-lang.org/docs/language/unconstrained)
- [zkSecurity and 0xPARC bug tracker](https://github.com/0xPARC/zk-bug-tracker)
- [circomspect analyser](https://github.com/trailofbits/circomspect)
