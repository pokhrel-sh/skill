---
name: cross-clock-domains-safely
description: Move signals, buses and resets between asynchronous clock domains without metastability, data incoherency or lost pulses. Use when a design fails randomly on hardware but never in simulation, a CDC report lists unsafe crossings, a pulse is sometimes missed, or multi-bit values arrive with impossible contents. Not for same-clock setup failures; see close-fpga-timing.
license: MIT
metadata:
  subcategory: hardware
  technologies: systemverilog, fpga, asic
  stage: design
  level: senior
  environment: fpga or asic flow
  tools: vendor cdc report or cdc linter
  outputs: crossing inventory, synchroniser modules, cdc constraints
  related: close-fpga-timing, write-synthesizable-verilog, verify-rtl-with-cocotb-or-uvm, build-fpga-soc-with-axi
  version: '1.0'
  provenance: original
---

# Cross clock domains safely

End state: an inventory listing every crossing with its scheme, each scheme built from a reviewed module, and timing constraints that match.

## Workflow

1. **List all clocks and their relationships.** Clocks from the same PLL with an integer ratio are synchronous and need timing constraints, not synchronisers. Two crystals with the same nominal frequency are asynchronous.
2. **Generate the crossing list** with `report_cdc` (Vivado) or a CDC linter, and reconcile it with the design intent.
3. **Assign one scheme per crossing:**

   | Crossing | Scheme |
   |---|---|
   | Single level | Two flip-flops; three at high frequency or for high reliability |
   | Single pulse, slow rate | Toggle in the source, synchronise, edge-detect in the destination |
   | Pulse needing confirmation | Request and acknowledge handshake |
   | Multi-bit, changes rarely | Hold the bus stable, synchronise one enable |
   | Counter or pointer | Gray code, registered before crossing |
   | Data stream | Asynchronous FIFO |
   | Reset | Assert asynchronously, release through a synchroniser in each domain |

4. **Register the signal in the source domain first.** Combinational logic feeding a synchroniser glitches, and the destination clock can sample the glitch as a real value.
5. **Mark synchroniser flops** with `(* ASYNC_REG = "TRUE" *)` in Vivado so that they are placed together and not optimised into a shift register.
6. **Constrain the crossing.** For Gray pointers and held buses use `set_max_delay -datapath_only` of about one source clock period, or `set_bus_skew`. A blanket false path lets routing skew exceed one cycle, and then more than one Gray bit appears to change.
7. **Prefer vendor macros** such as XPM CDC and XPM FIFO, which carry their own constraints.

## Pitfalls

- **Synchronising each bit of a bus separately is the classic corruption bug.** Each bit may arrive a cycle apart, so 0111 to 1000 can be read as any value.
- **Reconvergence**: two related control bits synchronised separately, then combined, can disagree for a cycle. Encode them as one signal or send them through a FIFO.
- A pulse must last at least 1.5 destination clock periods to be captured by a level synchroniser. Fast to slow crossings lose narrower pulses silently.
- Gray code works only for sequences that wrap at a power of two. A FIFO depth of 12 with plain Gray pointers has a multi-bit change at wrap.
- FIFO `full` and `empty` are pessimistic because the opposite pointer is delayed. Occupancy counts are approximate and must not be used for exact accounting.
- Releasing an asynchronous reset near a clock edge leaves some flops in reset for one extra cycle, so a one-hot state machine can start in an illegal state.
- Resetting only one side of an asynchronous FIFO makes the pointers disagree. Reset both and wait for both to acknowledge.

## Verify

- The CDC report has no unsafe or unknown entries. Each waiver names the scheme that makes it safe.
- Simulate with metastability injection: randomly delay the synchroniser output by one cycle. RTL simulation without this can never show the failure.
- Run the testbench with unrelated, drifting clock ratios such as 100 MHz against 133.7 MHz, in both directions.
- Compute the mean time between failures from the device's metastability parameters, using the actual toggle rate, and compare it with fleet hours rather than one unit's lifetime.
- Soak on hardware with a sequence-numbered data stream and a checker that counts gaps.

## References

- [Vivado constraints guide, UG903](https://docs.amd.com/r/en-US/ug903-vivado-using-constraints)
- [Cummings, clock domain crossing design and verification](https://www.sunburst-design.com/papers/CummingsSNUG2008Boston_CDC.pdf)
- [Vivado design methodology, UG949](https://docs.amd.com/r/en-US/ug949-vivado-design-methodology)
