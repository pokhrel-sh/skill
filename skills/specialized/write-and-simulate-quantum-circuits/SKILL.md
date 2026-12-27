---
name: write-and-simulate-quantum-circuits
description: Build Qiskit circuits, simulate them exactly or with noise, and prove the circuit implements the intended algorithm before spending hardware time. Use when measured bitstrings look reversed, a statevector simulation runs out of memory, counts disagree with the maths, or a tutorial's execute() or BasicAer import no longer exists. Not for queueing, transpiling for and mitigating errors on real devices; see run-circuits-on-noisy-quantum-hardware.
license: MIT
metadata:
  subcategory: quantum
  technologies: qiskit, qiskit aer, python
  stage: implement
  level: mid
  environment: any
  tools: qiskit, qiskit-aer
  outputs: circuit module, equivalence tests, simulation results with shot error
  related: run-circuits-on-noisy-quantum-hardware, write-property-based-tests, benchmark-numerical-kernels-rigorously
  version: '1.0'
  provenance: original
---

# Write and simulate quantum circuits

End state: a circuit whose unitary or output distribution is checked against an independent calculation at small size, plus a simulation method that still fits in memory at the size you need.

## Discover

Run `pip list | grep -i qiskit`. Code using `execute`, `BasicAer` or `QuantumInstance` targets Qiskit before 1.0, and an environment upgraded in place from 0.x to 1.x is broken because of the old meta-package. Create a fresh virtual environment instead of repairing it.

## Workflow

1. **Fix the bit convention first.** Qiskit puts qubit 0 in the least significant, rightmost position. `X` on qubit 0 of three qubits measures `001`. Most textbooks draw qubit 0 as the leftmost factor, so an oracle copied from a paper marks the reversed string. Apply `reverse_bits()` once at a boundary, never ad hoc in the middle.
2. **Test pieces as matrices.** For up to about 10 qubits compare `Operator(piece)` with the expected unitary using `equiv`, which ignores global phase. `==` does not.
3. **Test the oracle's phase, not its counts.** A phase oracle changes no measurement probabilities when run alone, so a histogram cannot tell a correct oracle from the identity.
4. **Uncompute ancillas**, then assert they are back in `|0>`. Leftover entanglement destroys interference and shows up only as a flat final distribution.
5. **Run through primitives.** `StatevectorSampler` for ideal shots, or Aer when you need noise or a non-statevector method.

   ```python
   from qiskit import QuantumCircuit
   from qiskit.primitives import StatevectorSampler
   from qiskit.quantum_info import Operator

   qc = QuantumCircuit(2)
   qc.h(0)
   qc.cx(0, 1)
   same = QuantumCircuit(2)
   same.h(0)
   same.h(1)
   same.cz(0, 1)
   same.h(1)
   assert Operator(qc).equiv(Operator(same))
   qc.measure_all()
   counts = StatevectorSampler(seed=7).run([qc], shots=4096).result()[0].data.meas.get_counts()
   ```

6. **Attach a noise model last**, once the ideal result is right. Otherwise a logic bug and noise are indistinguishable.

## Decisions

A complex128 statevector takes 16 x 2^n bytes: 16 GiB at 30 qubits, 512 GiB at 35.

| Circuit | Aer `method` |
|---|---|
| Under roughly 30 qubits | `statevector` |
| Clifford gates only, such as error-correction codes | `stabilizer`, thousands of qubits |
| Clifford plus a few T gates | `extended_stabilizer`, approximate |
| Shallow, mostly 1D entanglement | `matrix_product_state`; cost follows entanglement, not width |
| Exact noisy state | `density_matrix`; memory grows as 4^n, so half the qubits |

## Pitfalls

- The result field is named after the classical register. `measure_all()` creates `meas`, whereas `QuantumCircuit(2, 2)` creates `c`, so `.data.meas` raises `AttributeError`.
- `measure_all()` on a circuit that already has classical bits adds a second register, and the counts look twice as wide.
- `Statevector(circuit)` fails when the circuit contains measurements. Strip them with `remove_final_measurements(inplace=False)`.
- Shot error is about `sqrt(p(1-p)/N)`. With 1,024 shots at p=0.5 that is 1.6 percentage points, so do not debug a 1-point discrepancy.
- Transpile before running on Aer when the circuit has high-level library gates, or it raises an unknown-instruction error.

## Verify

- Every subroutine has an `equiv` assertion at 2 to 4 qubits, including one deliberately asymmetric input that would expose reversed ordering.
- For a parameterised algorithm, sweep an angle and compare the expectation with the closed form at three points.
- Rerunning with a different seed moves the counts by no more than three standard errors.
- Two simulation methods agree at a size both can handle before you trust the scalable one alone.

## References

- [Qiskit bit-ordering guide](https://quantum.cloud.ibm.com/docs/en/guides/bit-ordering)
- [Qiskit Aer simulator methods](https://qiskit.github.io/qiskit-aer/stubs/qiskit_aer.AerSimulator.html)
- [Qiskit 1.0 migration guide](https://quantum.cloud.ibm.com/docs/en/migration-guides/qiskit-1.0)
