---
name: write-synthesizable-verilog
description: Write SystemVerilog RTL that simulates and synthesises to the same hardware, with inferred RAMs and DSPs, clean resets and valid-ready interfaces. Use when synthesis infers latches, simulation passes but the FPGA misbehaves, a memory maps to thousands of flip-flops, or X values propagate after reset. Not for timing failures after place and route; see close-fpga-timing.
license: MIT
metadata:
  subcategory: hardware
  technologies: systemverilog, verilog, fpga
  stage: implement
  level: mid
  environment: fpga or asic flow
  tools: verilator, yosys or vendor synthesis
  outputs: lint-clean RTL modules, synthesis utilisation report
  related: close-fpga-timing, cross-clock-domains-safely, verify-rtl-with-cocotb-or-uvm, build-fpga-soc-with-axi
  version: '1.0'
  provenance: original
---

# Write synthesizable Verilog

End state: lint-clean RTL whose synthesis report contains the registers, RAMs and multipliers you drew on paper, and nothing else.

## Workflow

1. **Sketch registers and the logic between them before typing.** If you cannot say how many flip-flops a module has, the tool will decide.
2. **Start each file with `` `default_nettype none ``** and restore `wire` at the end. Otherwise a typo in a port connection creates a silent 1-bit net.
3. **Split sequential and combinational code.** Use `always_ff` with `<=` only, and `always_comb` with `=` only. Mixing them creates race conditions that differ between simulators.
4. **Assign defaults at the top of `always_comb`** for every output, then override. This removes latches without relying on complete `case` coverage.

   ```systemverilog
   always_comb begin
     state_d = state_q;
     ready_o = 1'b0;
     unique case (state_q)
       IDLE: begin
         ready_o = 1'b1;
         if (valid_i) state_d = BUSY;
       end
       BUSY: if (done_i) state_d = IDLE;
       default: state_d = IDLE;
     endcase
   end
   ```

5. **Infer memories with the vendor template.** Block RAM needs a registered read and no reset on the array. An asynchronous read forces LUT RAM, and resetting the array forces flip-flops.
6. **Reset control, not data.** Reset valid bits and state; leave wide datapath registers unreset. This cuts routing and lets registers be absorbed into DSP blocks and RAM outputs.
7. **Lint with `verilator --lint-only -Wall`** and fix width warnings rather than waiving them.
8. **Read the synthesis log** for "latch", "multi-driven", "trimmed" and "removed" before running place and route.

## Decisions

- **Reset style:** AMD (Xilinx) 7-series and later favour synchronous, active-high resets. Many Intel parts and ASIC flows use asynchronous assertion with synchronous release. Follow the device guide and never mix styles in one module.
- **Handshake:** once `valid` is asserted it stays asserted with stable data until `ready`. `valid` must not wait for `ready`, or two polite blocks deadlock.
- **Backpressure with full throughput:** registering `ready` needs a skid buffer with two entries.

## Pitfalls

- **Signedness is contagious in the wrong direction.** One unsigned operand makes the whole expression unsigned, so a comparison between a signed sample and an unsized-part select is wrong for negatives. Part selects are always unsigned; wrap them in `$signed()`.
- `a + b` assigned to a wider result keeps the carry, but `(a + b) >> 1` in a self-determined context can lose it. Widen the operands explicitly.
- `casex` treats an unknown in the selector as a wildcard and hides reset bugs in simulation. Use `case inside` or `unique case`.
- `initial` values work in most FPGAs through the bitstream and are ignored in ASICs. They also do not return after a warm reset.
- `#delay` is ignored by synthesis. If simulation needs one, there is a race in the design.
- Two always blocks driving one signal may elaborate in simulation, then short or be trimmed in hardware.

## Verify

- Utilisation matches the sketch: the expected block RAM and DSP counts, zero latches.
- Run post-synthesis functional simulation with the RTL testbench. Any difference indicates a simulation-synthesis mismatch.
- Simulate with randomised initial register values (`--x-initial unique` with Verilator) and confirm the design behaves after reset alone.
- Assertions check that `valid` never drops without `ready`, and that data is stable while waiting.

## References

- [Verilator lint warnings](https://verilator.org/guide/latest/warnings.html)
- [lowRISC Verilog coding style guide](https://github.com/lowRISC/style-guides/blob/master/VerilogCodingStyle.md)
- [Yosys documentation](https://yosyshq.readthedocs.io/projects/yosys/en/latest/)
