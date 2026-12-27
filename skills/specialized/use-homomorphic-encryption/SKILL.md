---
name: use-homomorphic-encryption
description: Compute on encrypted data with BFV, BGV, CKKS or TFHE by matching the scheme to the workload, planning depth and packing, and checking cost first. Use when a server must score or aggregate data it may not see, decryption returns garbage after several multiplications, ciphertexts are unexpectedly huge, or evaluation is thousands of times slower than plaintext. Not for hardware isolation; see use-trusted-execution-environments.
license: MIT
metadata:
  subcategory: private-computation
  technologies: openfhe, seal, tfhe-rs, c++, rust
  stage: design
  level: staff
  environment: backend service
  tools: openfhe or tfhe-rs
  outputs: scheme and parameter choice, encrypted circuit, cost measurements
  related: use-trusted-execution-environments, implement-zero-knowledge-proofs, choose-cryptographic-primitives, build-federated-learning
  version: '1.0'
  provenance: original
---

# Use homomorphic encryption

End state: a prototype on real sizes with measured latency, memory and traffic, standard security parameters, and an honest comparison with simpler options.

## Feasibility first

Homomorphic encryption hides inputs from the evaluator. It does not prove that the evaluator ran the right function, does not hide the function from the evaluator, and does not control who may decrypt. If the result alone would reveal the input, encryption changes nothing.

Good fits have low multiplicative depth and much parallelism: sums, linear models, small lookups, private set queries. Poor fits have data-dependent loops, sorting or string handling.

## Decisions

| Scheme | Data | Strength | Limit |
|---|---|---|---|
| BFV, BGV | Exact integers modulo t | SIMD over thousands of slots | Comparisons are expensive |
| CKKS | Approximate reals | Linear algebra, model inference | Results carry error, about like fixed point |
| TFHE | Bits, small integers | Any function through lookup tables, unlimited depth | Little packing, costly per operation |

## Workflow

1. **Write the plaintext version with only additions, multiplications and rotations.** Replace each branch by computing both sides and selecting. Replace activation functions by low-degree polynomials on a known input range.
2. **Count multiplicative depth**, not the number of operations. Balance products as a tree: x^8 takes depth 3, not 7.
3. **Let the library pick the ring dimension** from the depth and a 128-bit security level. Do not lower it by hand to gain speed; that is a security decision. OpenFHE follows the tables of HomomorphicEncryption.org.
4. **Design packing before coding.** One ciphertext holds thousands of values, so batching independent users costs almost the same as one. Rotations are the expensive step and each distinct offset requires a key, often the largest object to transfer.
5. **Prefer ciphertext-plaintext multiplication** where model weights are public to the evaluator. It is cheaper and needs no relinearisation.
6. **Bootstrap only when depth forces it.** It takes much longer than other operations.
7. **Compare with alternatives in the same report**: an enclave, secret sharing between two parties, or running the model on the client.

## Pitfalls

- **Exhausted noise does not raise an error in BFV or BGV; decryption gives random-looking values.** Assert on the noise budget in tests.
- In CKKS, adding ciphertexts at different scales or levels fails or gives wrong magnitudes. Rescale after every multiplication, and align levels.
- **Never return raw CKKS decryptions to the party that evaluated them.** The approximation error can reveal the secret key (the IND-CPA-D attacks). Use the library's noise-flooding mode, or keep results with the key holder.
- Ciphertexts are malleable by design, and there is no chosen-ciphertext security. An attacker who sees whether decryption "worked" gains an oracle. Authenticate the channel.
- A polynomial approximation diverges violently just outside its interval. Bound inputs on the client, where they are visible.
- Benchmarks without key generation, serialisation and transfer of evaluation keys mislead.

## Verify

- Encrypted output equals plaintext output for boundary inputs, within a tolerance derived from the scheme.
- Measure at full depth and full batch: seconds, peak memory, bytes in each direction.
- Record the library version, parameters and estimated security level, and check them against the published tables.
- A cryptographer reviews the protocol, including who holds the secret key and what the outputs reveal.

## References

- [OpenFHE on CKKS noise flooding](https://github.com/openfheorg/openfhe-development/blob/main/src/pke/examples/CKKS_NOISE_FLOODING.md)
- [HomomorphicEncryption.org security guidelines](https://homomorphicencryption.org/security-guidelines/)
- [TFHE-rs documentation](https://docs.zama.org/tfhe-rs)
- [Li and Micciancio, security of approximate homomorphic encryption](https://eprint.iacr.org/2020/1533)
