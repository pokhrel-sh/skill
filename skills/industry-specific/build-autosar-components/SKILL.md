---
name: build-autosar-components
description: Design and implement AUTOSAR Classic software components with correct ports, runnables, RTE access and end-to-end protection. Use when Rte_Read returns stale or initial values, data tears between runnables, ARXML merges break, a signal never arrives after integration, or someone must choose between Classic and Adaptive. Not for the safety process itself; see engineer-to-iso-26262-safety.
license: MIT
metadata:
  subcategory: aerospace-automotive
  technologies: autosar, c, arxml
  stage: implement
  level: senior
  environment: automotive ecu
  tools: autosar authoring tool, rte generator
  outputs: component description, runnables, port error handling, integration tests
  related: engineer-to-iso-26262-safety, process-automotive-can-and-obd-data, implement-can-bus-communication, unit-test-firmware-on-host, build-hardware-in-the-loop-rigs
  version: '1.0'
  provenance: original
---

# Build AUTOSAR components

End state: a component that depends only on its generated RTE header, handles every port status, and can be tested on a PC against a mocked RTE.

Check the release your project uses before quoting API details. The specifications are free downloads from autosar.org; R25-11 is used here. Vendor toolchains add their own constraints.

## Workflow

1. **Fix the interfaces before the code.** Agree on port interfaces, data types with units and ranges, init values and invalid values, in ARXML. Most integration defects are disagreements here.
2. **Pick sender-receiver for state and events, client-server for operations.** For sender-receiver, choose queued (events, none may be lost) or unqueued (last value wins).
3. **Map runnables to events:** a `TimingEvent` for periodic control, a data-received event for reactions. Then map them to OS tasks with the integrator, because priority and period decide real latency.
4. **Choose access per element:**

   | API | Behaviour | Use for |
   |---|---|---|
   | `Rte_Read` | Explicit; value at the moment of the call | Longer runnables that need fresh data |
   | `Rte_IRead` | Implicit; stable for the entire runnable execution | Control laws that need consistent inputs |
   | `Rte_Receive` | Takes from a queue | Events |

   Two implicit reads are each stable, but mutual consistency between different elements requires a configured coherency group.
5. **Handle status on every read.** Enable the relevant attributes, or the error never appears: `RTE_E_MAX_AGE_EXCEEDED` depends on `aliveTimeout`, and `RTE_E_NEVER_RECEIVED` on `handleNeverReceived`. Until first reception the API delivers the init value, which looks entirely valid.
6. **Protect safety-related data across ECUs** with an E2E profile that suits its length, and act on its state machine result, not on single checks.
7. **Test on host** by generating or writing a mock of `Rte_<Component>.h`, then on target after integration.

## Decisions

- **Classic or Adaptive:** Classic for hard real-time control on microcontrollers with static configuration. Adaptive for POSIX-based high-performance controllers, service-oriented communication and updates. They commonly coexist and talk over SOME/IP.
- **Exclusive area or implicit access:** prefer implicit access for data between runnables. Exclusive areas block other tasks, so keep them to a few instructions.
- **Synchronous client-server call:** avoid it from fast tasks. If the server sits in a lower-priority task or another partition, the caller may wait until `RTE_E_TIMEOUT`.

## Pitfalls

- `RTE_E_MAX_AGE_EXCEEDED` and `RTE_E_LOST_DATA` both have the value 64 and are overlay flags combinable with another code. Compare with the bit, not with equality.
- Global variables shared by runnables bypass the RTE. They work until the integrator maps the runnables to different cores.
- Multiple instantiation breaks static locals. Use per-instance memory.
- A signal stuck at its init value after integration is generally a missing data mapping from port element to COM signal, or a PDU group not started, rather than your code.
- Hand-editing generated files loses work at the next generation, and merging ARXML as text corrupts references. Split files by component and merge with a tool aware of the model.
- E2E `MaxDeltaCounter` set too low reports `WRONGSEQUENCE` whenever a legitimate frame is lost under load.

## Verify

- Disconnect the sender: the receiver reports a timeout within the configured time and enters its substitute behaviour.
- Read before the first reception and confirm that `RTE_E_NEVER_RECEIVED` is treated as "unknown", not zero.
- Corrupt the CRC, repeat a counter and drop frames on the bus; each gives the expected E2E status.
- Measure runnable execution time and task jitter on target at peak bus load.
- Run the RTE generator in CI with zero warnings accepted without a written reason.

## References

- [AUTOSAR Classic R25-11 RTE specification](https://www.autosar.org/fileadmin/standards/R25-11/CP/AUTOSAR_CP_SWS_RTE.pdf)
- [AUTOSAR R25-11 E2E protocol specification](https://www.autosar.org/fileadmin/standards/R25-11/FO/AUTOSAR_FO_PRS_E2EProtocol.pdf)
- [AUTOSAR Classic R25-11 release overview](https://www.autosar.org/fileadmin/standards/R25-11/CP/AUTOSAR_CP_TR_ReleaseOverview.pdf)
