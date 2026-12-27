---
name: engineer-to-iso-26262-safety
description: Apply ISO 26262 functional safety to road vehicle electronics and software, from hazard analysis and ASIL to freedom from interference and the safety case. Use when a customer asks for an ASIL, QM code shares a controller with safety code, a decomposition is proposed to lower effort, or tools and open-source libraries need justification. Not for aircraft; see engineer-to-do-178c-objectives.
license: MIT
metadata:
  subcategory: aerospace-automotive
  technologies: c, c++, autosar
  stage: design
  level: staff
  environment: automotive ecu
  tools: requirements management, static analyser, fault injection
  outputs: hazard analysis inputs, safety concept, partitioning plan, safety case outline
  related: engineer-to-do-178c-objectives, build-autosar-components, threat-model-with-stride, use-watchdogs-effectively, build-hardware-in-the-loop-rigs
  version: '1.0'
  provenance: original
---

# Engineer to ISO 26262 safety

End state: each safety goal traces to requirements, mechanisms and test evidence, and the argument for why the item is acceptably safe can be read by an independent assessor.

ISO 26262:2018 (12 parts) is the published edition and is paywalled. A third edition was at draft stage in 2026, so check ISO's catalogue. The tables below summarise widely published values; confirm them in a licensed copy before contractual use. A qualified functional safety manager must own the plan, and independent confirmation measures depend on the ASIL.

## Workflow

1. **Define the item and its boundary** at vehicle level. ASIL belongs to a hazard and safety goal, not to a chip or a library.
2. **Run the hazard analysis per driving situation** and rate severity (S), exposure (E) and controllability (C). Unwanted full braking on a motorway and the same fault while parked are different hazardous events. The combination gives QM or ASIL A to D.
3. **Write safety goals with a safe state and a fault tolerant time interval.** Detection plus reaction must fit inside that interval, and this number drives task periods and watchdog settings.
4. **Derive functional, technical, then software requirements**, each inheriting its ASIL.
5. **Prove freedom from interference** wherever mixed-ASIL software shares a controller, in three dimensions:
   - Memory: MPU partitions, with stacks and DMA included.
   - Timing: execution budgets, alive and deadline supervision.
   - Exchange: end-to-end protection with counter, CRC and timeout.
6. **Choose methods from Part 6 for that ASIL** and record rationale for omissions. Many table entries are recommendations of varying strength, not absolute mandates.
7. **Inject faults** at the target, then write the safety case progressively instead of after testing.

## Decisions

- **Decomposition** splits a requirement over redundant, *sufficiently independent* elements, noted for example as ASIL B(D). Without a dependent failure analysis of shared power, clock, libraries and toolchain, the split is invalid. Integration and confirmation still follow the original ASIL.
- **Safety element out of context:** when you supply a component without a known vehicle, document assumed requirements and conditions of use. The integrator must validate them, and mismatches here surface late.
- **Tools:** classify by the impact of a malfunction and the chance of detecting it. High detection confidence, for example from tests at the target, avoids qualification of the tool.
- **Which standard covers what:** ISO 26262 addresses malfunction. A camera that works perfectly and misreads a shadow belongs to ISO 21448 (SOTIF). Attack belongs to ISO/SAE 21434 and, in UNECE markets, UN Regulation No. 155.

Hardware targets commonly cited for Part 5:

| ASIL | Single-point fault metric | Latent fault metric | Random failure target |
|---|---|---|---|
| B | 90% | 60% | below 1e-7 per hour |
| C | 97% | 80% | below 1e-7 per hour |
| D | 99% | 90% | below 1e-8 per hour |

## Pitfalls

- "Our microcontroller is ASIL D certified" says nothing about your software. Its safety manual contains assumptions of use that you must implement, such as start-up self tests.
- A watchdog kicked from a timer interrupt keeps running while the application is dead.
- Raising all code to the highest ASIL avoids partitioning work, but multiplies verification of code that did not need it.
- Safe state "off" is wrong for steering or for braking support at speed. Fail-operational needs surface in the concept phase or not at all.
- Exposure ratings guessed optimistically to reach ASIL A get challenged by the customer's assessor. Cite driving data.

## Verify

- Overwrite QM memory, overrun a QM task and drop bus messages on the target; the ASIL function continues or enters the safe state inside the interval.
- Measure fault-to-safe-state time at worst-case load, not on an idle bench.
- For each safety requirement, open the linked test report and check software version and result.
- Give the draft safety case to an assessor who has not seen the project, and record which claims lack evidence.

## References

- [ISO 26262-1:2018 catalogue entry](https://www.iso.org/standard/68383.html)
- [ISO 21448:2022, safety of the intended functionality](https://www.iso.org/standard/77490.html)
- [AUTOSAR safety overview](https://www.autosar.org/fileadmin/standards/R25-11/FO/AUTOSAR_FO_EXP_SafetyOverview.pdf)
