---
name: verify-rtl-with-cocotb-or-uvm
description: Build self-checking RTL testbenches with cocotb or UVM, including a reference model, constrained random stimulus and functional coverage. Use when hardware bugs escape directed tests, a cocotb testbench breaks after moving to 2.x with BinaryValue or fork errors, values read after a clock edge look one cycle old, or a team must choose between cocotb and UVM. Not for writing the design itself; see write-synthesizable-verilog.
license: MIT
metadata:
  subcategory: hardware
  technologies: cocotb, uvm, systemverilog, verilator
  stage: test
  level: senior
  environment: rtl simulator
  tools: cocotb, verilator or commercial simulator
  outputs: testbench with scoreboard, coverage report, regression target
  related: write-synthesizable-verilog, cross-clock-domains-safely, write-property-based-tests, build-fpga-soc-with-axi
  version: '1.0'
  provenance: original
---

# Verify RTL with cocotb or UVM

End state: random traffic runs against a reference model that decides pass or fail by itself, a coverage report shows what was exercised, and any failure reproduces from a seed.

## Decisions

| | cocotb | UVM |
|---|---|---|
| Choose when | Small team, open-source simulators, Python models already exist | Existing UVM verification IP, large SoC, coverage closure in vendor tools |
| Weak point | Python crosses into the simulator at every trigger, so per-cycle loops are slow | Boilerplate, licence cost, long onboarding |
| Coverage | Python library, or simulator code coverage | Native covergroups |

Formal verification beats both for small control blocks such as arbiters and FIFOs. SymbiYosys proves them for all inputs in minutes.

## Workflow

1. **Write the reference model first**, from the specification and preferably by someone other than the RTL author. Otherwise both share a misunderstanding.
2. **Split into driver, monitor and scoreboard.** The monitor observes pins only. A scoreboard fed by the driver's intent will not notice that the driver never drove anything.
3. **Randomise the handshakes independently.** Toggle `valid` and `ready` with separate probabilities, including long stalls. Most datapath bugs are backpressure bugs.
4. **Sample in a settled phase.** After `await RisingEdge(clk)` in cocotb, registered outputs still show their pre-edge values. Await `ReadOnly()` or `FallingEdge` before reading. You cannot write during `ReadOnly`.

   ```python
   import cocotb
   from cocotb.clock import Clock
   from cocotb.triggers import ReadOnly, RisingEdge

   async def monitor(dut, seen):
       while True:
           await RisingEdge(dut.clk)
           await ReadOnly()
           if dut.valid_o.value == 1 and dut.ready_i.value == 1:
               seen.append(dut.data_o.value.to_unsigned())

   @cocotb.test()
   async def smoke(dut):
       Clock(dut.clk, 10, unit="ns").start()
       seen = []
       cocotb.start_soon(monitor(dut, seen))
   ```

5. **End with a drain check**: the scoreboard queue is empty and at least N transactions were compared.
6. **Define coverage from the specification** (packet sizes, error types, FIFO full while flushing) before looking at what the tests hit.
7. **Run many seeds nightly** and store the seed of each failure.

## Moving to cocotb 2

Upgrade to 1.9 first and clear its deprecation warnings. `cocotb.fork` is gone, and `start_soon` does not run the coroutine until the parent yields, so a child that must begin first needs `await NullTrigger()`. `BinaryValue` became `LogicArray`, which is fixed-size and indexed high-to-low like the HDL. `units=` became `unit=`.

## Pitfalls

- A testbench that catches zero transactions passes. The comparison count is part of the pass condition.
- Verilator is two-state: X does not propagate, so missing resets are hidden. Randomise initial values or run one four-state simulator as well.
- In UVM, forgetting `raise_objection` ends the run phase at time zero with a green result.
- Register-model mirrors drift if the predictor is not connected to the bus monitor.
- 100 percent code coverage says lines ran, not that results were checked.

## Verify

- Insert five known bugs, such as an off-by-one length, a swapped byte and a dropped `last` under backpressure. Each must fail the regression.
- Rerunning a failing seed gives the identical failure time.
- Coverage bins that remain empty are explained individually, not excluded in bulk.

## References

- [cocotb documentation](https://docs.cocotb.org/en/stable/)
- [cocotb 2.0 upgrade guide](https://docs.cocotb.org/en/stable/upgrade-2.0.html)
- [Accellera UVM](https://www.accellera.org/downloads/standards/uvm)
- [SymbiYosys documentation](https://yosyshq.readthedocs.io/projects/sby/en/latest/)
