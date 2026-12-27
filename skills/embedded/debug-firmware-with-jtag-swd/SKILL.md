---
name: debug-firmware-with-jtag-swd
description: Debug microcontroller firmware over SWD or JTAG with GDB, OpenOCD, pyOCD or probe-rs, including hung targets, RTOS threads and low-power code. Use when a probe cannot attach, breakpoints never hit or "Cannot insert hardware breakpoint" appears, a variable shows "optimized out", stepping lands in an interrupt, or a freeze must be inspected without resetting. Not for decoding a fault once halted; see diagnose-hard-faults-on-cortex-m.
license: MIT
metadata:
  subcategory: testing
  technologies: arm cortex-m, gdb, openocd, probe-rs, freertos
  stage: debug
  level: mid
  environment: firmware workstation with debug probe
  tools: openocd, gdb, pyocd, probe-rs
  outputs: debug configuration, scripted gdb session, trace output
  related: diagnose-hard-faults-on-cortex-m, bring-up-custom-mcu-board, protect-firmware-secrets-and-debug-ports, use-logic-analyzers-and-oscilloscopes
  version: '1.0'
  provenance: original
---

# Debug firmware with JTAG and SWD

End state: you can attach to a running or hung target without disturbing it, see every RTOS thread, and catch the write that corrupts a variable.

## Workflow

1. **For a hung unit, attach without reset**, or the evidence is gone:

   ```bash
   openocd -f interface/stlink.cfg -f target/stm32f4x.cfg -c "reset_config none" -c "init"
   arm-none-eabi-gdb build/app.elf -ex "target extended-remote :3333"
   ```

   In GDB use `monitor halt`, then `bt` and `info registers`. Do not type `load` or `monitor reset`. pyOCD has `pyocd gdbserver --connect attach`, and probe-rs has `probe-rs attach --chip STM32F407VGTx build/app.elf`.
2. **Confirm that the ELF matches the flash:** `compare-sections`. A mismatch gives plausible but false line numbers, and costs more hours than any other mistake here.
3. **For a target that will not attach**, use connect-under-reset, then lower the SWD clock. Firmware that sleeps at once or reuses SWDIO as GPIO defeats a plain attach, but not this one.
4. **Use the right stop:**

   | Question | Tool |
   |---|---|
   | Who overwrites this variable? | `watch -l var` (hardware watchpoint; 4 comparators on M3/M4) |
   | Which path calls this with NULL? | conditional breakpoint; each hit halts the core for milliseconds |
   | What happens in a timing-critical loop? | SEGGER RTT, or ITM over SWO; never a breakpoint |
   | What ran before the crash? | ETM or MTB trace where fitted, otherwise a RAM event ring |

5. **List RTOS threads.** In OpenOCD add `-rtos auto` to the target, or a `configure -rtos FreeRTOS` line. FreeRTOS builds must keep the symbol `uxTopUsedPriority` (linker flag `-Wl,--undefined=uxTopUsedPriority`), or the thread list stays empty. Then `thread apply all bt`.
6. **Build for debugging with `-Og -g3`**, not `-O0`. Timing and stack use stay closer to the release, and `-g3` keeps macros. For one opaque function use `__attribute__((optimize("O0")))` temporarily.
7. **Script the session.** A `.gdbinit` with a reset, a load and `break HardFault_Handler` makes it repeatable for the next person.

## Pitfalls

- **Breakpoints in flash are a limited hardware resource**: 6 on Cortex-M3/M4, 4 on M0. GDB uses some temporarily for `step` and `finish`, so failures appear with fewer set than the maximum.
- **Halting the core does not halt the world.** Motors keep their last duty, watchdogs fire, BLE links time out. Set the `DBGMCU` freeze bits, and secure the load first.
- **Stepping jumps into SysTick.** Mask interrupts for steps with `monitor cortex_m maskisr steponly`.
- **Semihosting without a debugger attached** executes `BKPT` and ends in a HardFault. The board then works only on your desk. Ensure release builds do not link `rdimon`.
- **Low-power debug bits** (`DBG_STOP`, `DBG_STANDBY`) keep clocks running, hiding wake-up bugs and falsifying current measurements until power is removed.
- **Reading a peripheral register in the watch window has side effects.** Viewing a UART data register removes the received byte.

## Verify

- Reproduce the bug at least once with RTT logging alone and no halt, to show that the debugger does not mask or cause it.
- After the fix, power-cycle with the probe unplugged and test again.
- Check that a watchpoint works, by writing the variable on purpose, before concluding "nobody writes to it"; DMA writes do not trigger CPU watchpoints.
- QEMU's gdbstub is useful for pure logic, but it has unlimited breakpoints and no debug-domain behaviour, so practise attach procedures on hardware.

## References

- [OpenOCD GDB and OpenOCD, RTOS support](https://openocd.org/doc/html/GDB-and-OpenOCD.html)
- [probe-rs documentation](https://probe.rs/docs/)
- [pyOCD documentation](https://pyocd.io/docs/)
