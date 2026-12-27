---
name: run-circuits-on-noisy-quantum-hardware
description: Transpile, submit and error-mitigate circuits on real QPUs through Qiskit Runtime primitives with a shot and cost budget. Use when hardware results are close to uniform noise, a job fails with a message about the circuit not matching the target ISA, Estimator values are biased, or qiskit-ibm-runtime code broke after an upgrade. Not for checking circuit logic; see write-and-simulate-quantum-circuits.
license: MIT
metadata:
  subcategory: quantum
  technologies: qiskit, qiskit-ibm-runtime
  stage: operate
  level: senior
  environment: cloud quantum processor
  tools: qiskit-ibm-runtime
  outputs: ISA circuits, mitigated estimates with error bars, job record
  related: write-and-simulate-quantum-circuits, quantify-simulation-uncertainty
  version: '1.0'
  provenance: original
---

# Run circuits on noisy quantum hardware

End state: an estimate with an error bar, a record of which physical qubits and calibration produced it, and evidence that mitigation improved it on a case with a known answer.

## Discover

- Check `qiskit_ibm_runtime.__version__`. Release 0.50 introduced client-side primitives, and 0.52 made the top-level `Sampler` and `Estimator` names point at them. The older versions moved to `qiskit_ibm_runtime.server_side`. The same import therefore runs different code on either side of that upgrade.
- The `ibm_quantum` channel was removed in 0.41. Saved accounts naming it must be re-saved.
- Read the plan. Open Plan accounts cannot use sessions, so an iterative loop there must use batch or job mode.

## Workflow

1. **Estimate survival before submitting.** Multiply (1 - error) over the two-qubit gates and readouts of the transpiled circuit. If the product is under roughly 0.01, mitigation will not rescue it, so shorten the circuit.
2. **Transpile to the backend and keep the best of several seeds.** Primitives reject circuits containing gates or couplings the device lacks. Layout is stochastic, so run about 20 seeds and pick the lowest two-qubit depth.

   ```python
   from qiskit.transpiler import generate_preset_pass_manager

   def best_isa(circuit, backend, seeds=20):
       runs = [
           generate_preset_pass_manager(3, backend=backend, seed_transpiler=s).run(circuit)
           for s in range(seeds)
       ]
       return min(runs, key=lambda c: c.depth(lambda i: i.operation.num_qubits == 2))
   ```

3. **Map observables too**: `observable.apply_layout(isa.layout)`. Skipping this gives a length mismatch or, on a same-size layout, silently measures the wrong qubits.
4. **Add suppression in order of cost**: dynamical decoupling for idle qubits, gate twirling to turn coherent error into stochastic error, readout mitigation, then zero-noise extrapolation.
5. **Choose the execution mode.** Independent circuits go in a batch. Use a session only for a loop whose next job depends on the last, because it holds the device exclusively.
6. **Save the job ID, backend name, layout and calibration timestamp** with the result.

## Decisions

Estimator's default `resilience_level` is 1.

| Level | Adds |
|---|---|
| 0 | Nothing; use it as the control |
| 1 | Twirled readout mitigation |
| 2 | Gate twirling and zero-noise extrapolation, about three times the circuits by default |

No level enables dynamical decoupling; set `options.dynamical_decoupling.enable = True` yourself. Sampler has no resilience level at all.

## Pitfalls

- Zero-noise extrapolation reduces bias but inflates variance, and an exponential fit can return an expectation outside [-1, 1]. Treat that as a failed fit rather than clipping it.
- Probabilistic error cancellation has exponential sampling overhead in circuit size. Cap `max_overhead` before submission.
- With the client-side Estimator, PEA and PEC need a separate noise-learning job, which is billed as well.
- Since 0.52, all PUBs in one call must share the same shots or precision. Split jobs that relied on per-PUB values.
- A qubit that was good yesterday may not be today. Recompute the layout for each calibration cycle rather than hard-coding `initial_layout`.

## Verify

- Run a mirror circuit (the ansatz followed by its inverse) at the same depth. The all-zeros probability shows what the hardware preserves.
- Replace the non-Clifford angles with multiples of pi/2, simulate exactly, and compare raw with mitigated values. Mitigation must move closer to the truth.
- Repeat the final measurement in a separate job. The two estimates agree within their combined error bars.

## References

- [Qiskit Runtime release notes](https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime/release-notes)
- [Estimator noise management](https://quantum.cloud.ibm.com/docs/en/guides/estimator-noise-management)
- [Execution modes](https://quantum.cloud.ibm.com/docs/en/guides/execution-modes)
