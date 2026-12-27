---
name: program-iec-61131-plcs
description: Write maintainable PLC programs in Structured Text, Ladder or Function Block Diagram that respect scan-cycle behaviour, start up safely and fail predictably. Use when a timer never finishes, an output flickers or ignores one rung, a sequence sticks after power loss, or logic works in simulation but not on the machine. Not for reading PLC data into IT systems; see integrate-plcs-with-opc-ua.
license: MIT
metadata:
  subcategory: industrial
  technologies: iec 61131-3, structured text, codesys, twincat
  stage: implement
  level: mid
  environment: industrial controller
  tools: plc ide, simulator
  outputs: function blocks, sequence state machine, commissioning test sheet
  related: integrate-plcs-with-opc-ua, secure-industrial-control-systems, model-state-machines-explicitly, tune-pid-controllers, design-robot-safety-monitoring
  version: '1.0'
  provenance: original
---

# Program IEC 61131 PLCs

End state: each output is written in one place, each sequence is a visible state machine, and power-up, stop and sensor failure lead to a defined condition.

**Safety boundary.** Emergency stop, guarding and other personnel protection belong in safety-rated hardware and safety programs assessed under the applicable machinery rules (for example ISO 13849 or IEC 62061), by a competent person. A standard PLC program must never be the only barrier.

## Workflow

1. **List I/O with type, range, fail state and electrical sense.** Wire stop and limit contacts normally closed, so that a broken wire reads as stop.
2. **Copy inputs to internal variables at the top of the cycle**, run logic, then write outputs at the bottom, once each. In ladder, two coils on one address means that the last rung scanned wins; this is the usual "output ignores my rung".
3. **Write sequences as an explicit state machine:**

   ```text
   // Called every scan, outside any IF
   tonFill(IN := (state = E_State.FILLING), PT := T#30S);

   CASE state OF
     E_State.IDLE:
       IF cmdStart AND NOT fault THEN state := E_State.FILLING; END_IF
     E_State.FILLING:
       IF levelHigh THEN
         state := E_State.MIXING;
       ELSIF tonFill.Q THEN
         faultCode := 101;            // fill timeout
         state := E_State.FAULT;
       END_IF
     E_State.FAULT:
       IF cmdReset THEN state := E_State.IDLE; END_IF
   END_CASE

   qFillValve := (state = E_State.FILLING) AND permitFill;
   ```

4. **Give each wait a timeout and a fault code.** A state that waits for a sensor forever is the most common stuck machine.
5. **Decide what survives power loss.** Mark `RETAIN` only for counters, recipes and totals. Restarting in the middle of a sequence without checking physical positions can crash the machine.
6. **Package devices as function blocks** (valve, motor, analog input) with identical command, status and fault interfaces.
7. **Test in simulation, then with outputs disabled, then dry, then with product.**

## Behaviour that surprises software engineers

- **Function blocks need to be called every scan.** A `TON` called only inside a true `IF` stops updating when the branch is skipped, and keeps its old state.
- An edge trigger may fire on the first scan if its input is already true at start-up. Suppress commands during the first cycle.
- Loops run to completion inside one scan. A `WHILE` awaiting an input never sees it change and trips the watchdog.
- `INT` is 16-bit. Raw analog 27648 times 100 overflows without a warning; convert to `REAL` or `DINT` first.
- The 32-bit `TIME` type spans about 49.7 days. Runtime totals need a counter instead.
- Online changes can reinitialise a function block whose declaration changed. Do not do that while it drives an actuator.

## Decisions

| Task | Language |
|---|---|
| Interlocks that electricians will troubleshoot at night | Ladder |
| Calculations, arrays, state machines, strings | Structured Text |
| Continuous signal flow and PID loops | Function Block Diagram |
| Long sequences with parallel branches | Sequential Function Chart |

Instruction List was deprecated in the 2013 edition of IEC 61131-3. The 2025 edition lists removed features in its Annex B, so avoid it for new code. The standard is paywalled, and vendors support differing subsets: check the vendor manual for portability.

## Pitfalls

- Bypass bits set during commissioning remain. Show active forces and bypasses on the operator screen.
- Comparing `REAL` values for equality fails; use a tolerance.
- Fast pulses are missed when shorter than the scan. Use hardware counters or interrupt inputs.

## Verify

- For every state, disconnect the sensor it waits for and confirm timeout, code and safe outputs.
- Cut power in each state and record the restart behaviour.
- Search the cross-reference list for any output written more than once.
- Log maximum scan time during worst-case operation, and keep a clear margin below the watchdog limit.

## References

- [IEC 61131-3:2025 catalogue page](https://webstore.iec.ch/en/publication/68533)
- [PLCopen on IEC 61131-3](https://www.plcopen.org/standards/logic/iec-61131-3/)
