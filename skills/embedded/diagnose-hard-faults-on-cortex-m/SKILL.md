---
name: diagnose-hard-faults-on-cortex-m
description: Turn a Cortex-M HardFault into a source line and cause using the stacked frame and fault status registers. Use when firmware lands in HardFault_Handler or Default_Handler, GDB shows "signal handler called" with no useful backtrace, CFSR or BFAR values need decoding, or a crash moves when code is added. Not for proving which task overflowed its stack; see debug-freertos-stack-and-heap.
license: MIT
metadata:
  subcategory: reliability
  technologies: arm cortex-m, c, gdb, freertos
  stage: debug
  level: senior
  environment: bare-metal or rtos firmware
  tools: gdb, arm-none-eabi-addr2line, python
  outputs: decoded fault, root cause, crash capture handler
  related: debug-freertos-stack-and-heap, debug-firmware-with-jtag-swd, prevent-c-undefined-behavior, write-safe-interrupt-handlers
  version: '1.0'
  provenance: original
---

# Diagnose hard faults on Cortex-M

End state: the faulting instruction, address and fault class are known, the original mistake is fixed, and field units save the same data by themselves.

## Workflow

1. **Stop inside the handler and read the system registers.**

   ```text
   (gdb) p/x *(uint32_t*)0xE000ED28     CFSR
   (gdb) p/x *(uint32_t*)0xE000ED2C     HFSR
   (gdb) p/x *(uint32_t*)0xE000ED38     BFAR
   (gdb) p/x *(uint32_t*)0xE000ED34     MMFAR
   (gdb) p/x $lr                        EXC_RETURN
   ```

2. **Decode them** with the bundled helper, which also names the stack that holds the frame:

   ```bash
   python3 scripts/decode_fault.py --cfsr 0x00008200 --hfsr 0x40000000 --bfar 0x00000014 --exc-return 0xFFFFFFFD
   ```

3. **Read the stacked frame** from the stack that was active: PSP when bit 2 of EXC_RETURN is set, otherwise MSP. The eight words are r0-r3, r12, lr, **pc**, xPSR.

   ```text
   (gdb) x/8wx $psp
   (gdb) info line *0x08003A1C
   (gdb) info symbol 0x08001F55
   ```

4. **Let the class choose the next step:**

   | Bit | Meaning and usual cause |
   |---|---|
   | `PRECISERR` + `BFARVALID` | BFAR is the bad address. A small value is a null pointer plus a member offset; `0x40xxxxxx` is a peripheral whose clock is off |
   | `IMPRECISERR` | A buffered write failed earlier. The stacked PC is *after* the culprit |
   | `INVSTATE` | Jump to an even address: corrupted function pointer or missing vector |
   | `UNDEFINSTR` | Executing data; often a smashed return address |
   | `NOCP` | FPU used before being enabled in `CPACR` |
   | `STKERR` / `MSTKERR` | Fault while pushing the frame: stack overflow, and the frame is unreliable |
   | `UNALIGNED` | `LDRD`/`LDM` or a trap on a cast pointer, even on cores that allow unaligned `LDR` |

5. **Make imprecise faults precise** on M3/M4 by setting `DISDEFWBUF` (bit 1) in `ACTLR` at `0xE000E008`, then reproduce. It slows writes, so use it in debug only. The M7 has no equivalent; there, add `DSB` instructions to bisect.
6. **Enable the specific handlers** at boot with `SCB->SHCSR |= SCB_SHCSR_USGFAULTENA_Msk | SCB_SHCSR_BUSFAULTENA_Msk | SCB_SHCSR_MEMFAULTENA_Msk`. Otherwise everything escalates to HardFault, with `FORCED` set in HFSR.
7. **Trap null writes** with an MPU no-access region over the first bytes of address zero, where the memory map allows it. A read of address 0 on STM32 returns flash contents and does not fault at all.

## Pitfalls

- **The compiler's prologue in a C handler moves the stack pointer.** Capture MSP/PSP in a `naked` assembly wrapper and pass it to C.
- **Cortex-M0/M0+ has no CFSR, BFAR or separate fault handlers.** Only the stacked frame is available, and unaligned access always faults.
- **CFSR bits are sticky** and cleared by writing 1. A stale bit from an earlier, handled fault misleads you.
- **`Default_Handler` is not a fault.** It usually means an enabled interrupt without a handler. Read `SCB->ICSR & 0x1FF` and subtract 16 for the IRQ number; a misspelt C++ handler without `extern "C"` is the usual reason.
- **The faulting line is often a victim.** If the bad pointer came from a struct, set a hardware watchpoint on that field and run again.

## Verify

- Trigger each class on purpose: null call, write to `0xCCCCCCCC`, division by zero with `DIV_0_TRP` set. The saved record must name the right function each time.
- Confirm that the record survives a reset in no-init RAM and is symbolised with the ELF of that exact build ID.
- Reproduce the original trigger on the board for ten times its former mean time to failure. QEMU raises some faults differently and never raises imprecise ones.

## References

- [Arm: Cortex-M4 devices generic user guide, fault handling](https://developer.arm.com/documentation/dui0553/latest/)
- [Memfault: how to debug a HardFault on an ARM Cortex-M](https://interrupt.memfault.com/blog/cortex-m-hardfault-debug)
