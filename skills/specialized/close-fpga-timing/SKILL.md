---
name: close-fpga-timing
description: Fix setup and hold failures on FPGA designs by correcting constraints, then restructuring the worst paths, then using tool effort. Use when the implementation report shows negative WNS or TNS, timing passes on one build and fails on the next, or a design works cold and fails warm. Not for paths between unrelated clocks; see cross-clock-domains-safely.
license: MIT
metadata:
  subcategory: hardware
  technologies: fpga, vivado, quartus, sdc
  stage: optimize
  level: senior
  environment: fpga flow
  tools: vivado or quartus timing analyzer
  outputs: corrected constraints, pipelined RTL, timing report with margin
  related: write-synthesizable-verilog, cross-clock-domains-safely, build-fpga-soc-with-axi, analyze-tail-latency
  version: '1.0'
  provenance: original
---

# Close FPGA timing

End state: zero failing endpoints with every clock and I/O constrained, repeatable across several placement seeds rather than one lucky run.

## Workflow

1. **Audit constraints before touching logic.** In Vivado run `report_clock_interaction`, `check_timing` and `report_methodology`. An unconstrained clock reports no violation, and a missing exception makes the tool spend effort on paths that do not matter.
2. **Check the summary in this order**: hold (WHS), then setup (WNS), then pulse width. Hold failures cannot be fixed by lowering the clock frequency.
3. **Classify the worst 50 paths, not the worst one.** `report_timing_summary` gives the count; `report_design_analysis -logic_level_distribution` shows whether the design is deep or badly placed. Look at each path's split:

   | Pattern | Meaning | Fix |
   |---|---|---|
   | Logic delay above about half | Too many LUT levels | Pipeline, or restructure the logic |
   | Net delay dominant, low fan-out | Placement distance | Add a register for travel, floorplan |
   | Net delay dominant, high fan-out | One driver, many loads | Duplicate the register, reduce resets |
   | Starts or ends at RAM or DSP | Internal registers unused | Enable the output or MREG/PREG registers |
   | Clock skew large | Different clock regions or a gated clock | Use clock enables and one global buffer |

4. **Fix in RTL.** Insert a pipeline stage and adjust the matching valid signal by the same latency. Register module boundaries for anything crossing a large die, and always when crossing a super logic region.
5. **Rerun synthesis and read its timing estimate.** If it already fails by more than about 10 percent of the period after synthesis, placement will not recover it.
6. **Only then try implementation strategies** and physical optimisation, sweeping several directives in parallel.
7. **Lock in the result** with incremental implementation from a good checkpoint once most paths pass comfortably.

## Decisions

- Failing by under 0.1 ns on a few endpoints: placement directives are reasonable.
- Failing by over 0.3 ns, or hundreds of endpoints: change the architecture.
- A path that truly has several cycles: use a multicycle exception and also relax hold with `set_multicycle_path -hold N-1`. Forgetting hold makes the router add huge delays.
- Feedback loops (accumulators, state decisions) cannot simply be pipelined. Use carry-save form, look-ahead or a slower clock enable.

## Pitfalls

- `set_false_path` between two clocks hides genuine bugs if a path there is not synchronised. Prefer `set_max_delay -datapath_only` on proven crossings.
- Setting a tighter clock than required to "push the tool" often worsens the results by creating congestion. Use added clock uncertainty during placement if you need margin, and remove it before sign-off.
- High utilisation looks like a timing problem. Above roughly 75 to 80 percent LUT usage, read `report_design_analysis -congestion` first.
- Wide reset nets become critical paths through fan-out. Removing datapath resets often gains more than pipelining.
- Automatic retiming cannot move registers that have an asynchronous reset, a `DONT_TOUCH` attribute or an initial value conflict.

## Verify

- Unconstrained endpoints are zero, or each is listed with a reason.
- Build with at least five placement directives or seeds. If only one passes, margin is insufficient.
- Functional regression passes after latency changes, including backpressure cases.
- Test on hardware at the temperature and voltage extremes of the specification, since sign-off corners assume the constraints describe the real board.

## References

- [UltraFast design methodology, UG949](https://docs.amd.com/r/en-US/ug949-vivado-design-methodology)
- [Vivado design analysis and closure, UG906](https://docs.amd.com/r/en-US/ug906-vivado-design-analysis)
