---
name: build-hobby-kernel-boot-path
description: Get a freestanding x86-64 kernel from firmware to a C or Rust entry point with a stack, serial output, GDT and IDT, using Limine or Multiboot2. Use when a toy OS triple faults, reboots in a loop, shows a black screen in QEMU, or GRUB says "no multiboot header found". Not for mapping memory afterwards; see implement-page-tables-and-paging.
license: MIT
metadata:
  subcategory: kernel
  technologies: x86-64, limine, multiboot2, qemu, c, rust
  stage: implement
  level: senior
  environment: qemu or bare metal
  tools: qemu, gdb, cross compiler, objdump
  outputs: bootable image, linker script, early serial log, exception handlers
  related: implement-page-tables-and-paging, implement-kernel-physical-allocator, emulate-hardware-with-qemu, debug-with-gdb-and-lldb
  version: '1.0'
  provenance: original
---

# Build a hobby kernel boot path

End state: the machine reaches your entry function in 64-bit mode, prints over serial, and any later fault prints a register dump instead of resetting.

## Decisions

| Protocol | You receive | Choose when |
|---|---|---|
| Limine | 64-bit mode, paging on, higher-half mapping, memory map | You want to write a kernel, not mode-switch assembly |
| Multiboot2 | 32-bit protected mode, paging off, no usable stack | You need GRUB, or want to learn the transition |
| UEFI stub | 64-bit, firmware identity map, boot services alive | You need no separate loader |

## Workflow

1. **Compile for no runtime**: `-ffreestanding -fno-stack-protector -fno-pic -mno-red-zone -mgeneral-regs-only -mcmodel=kernel`. The last flag is only valid if you link in the top 2 GiB (`0xffffffff80000000` and up); elsewhere it yields `relocation truncated to fit`.
2. **Place the header.** Multiboot2 is searched only in the first 32,768 bytes of the file, 8-byte aligned, so put its section first and mark it `KEEP`, or `--gc-sections` drops it. Check with `grub-file --is-x86-multiboot2 kernel.elf`.
3. **With Limine, declare a base revision tag.** An executable without one is treated as revision 0, which is deprecated and has different mappings. The loader zeroes the tag's third word when it honours the request; halt if it did not.
4. **With Multiboot2, enter long mode in this order**: set up a stack, load `CR3`, set `CR4.PAE`, set `EFER.LME`, set `CR0.PG`, then far-jump to a 64-bit code descriptor. Until that jump the CPU runs 32-bit compatibility code.
5. **Bring up COM1 (`0x3F8`) before any framebuffer work.** `-serial stdio` then works even when graphics are wrong.
6. **Load your own GDT, TSS and IDT** before touching memory management. Give double fault its own IST stack, otherwise a kernel stack overflow escalates to a triple fault with no output.
7. **Remap or mask the legacy PIC** before `sti`. Its power-on vectors 8-15 overlap CPU exceptions, so a timer tick looks like a double fault.

## Pitfalls

- **QEMU `-kernel` speaks Multiboot 1, not 2.** A 64-bit ELF fails with `Error loading uncompressed kernel without PVH ELF Note`. Boot an ISO instead.
- **The red zone.** Interrupts push onto the current stack and overwrite locals in leaf functions. The symptom is random corruption that disappears at `-O0`.
- **Compiler-emitted SSE.** A struct copy becomes `movaps` and raises #UD while `CR4.OSFXSR` is clear.
- **Entry stack alignment.** Jumping to C, rather than calling it, leaves RSP 8 bytes off the ABI expectation.
- **Vectors 8, 10-14, 17, 21 push an error code; most others do not.** One stub for both shifts the whole frame.

## Verify

Run with TCG so that every exception is logged. Under KVM, `-d int` shows almost nothing.

```bash
qemu-system-x86_64 -cdrom os.iso -serial stdio -no-reboot -no-shutdown \
  -accel tcg -d int,cpu_reset -D qemu.log -device isa-debug-exit,iobase=0xf4,iosize=0x04
```

- Read `qemu.log` upwards from `Triple fault`: the first exception in the chain is the bug, and `CR2` holds the address for `v=0e`.
- Trigger `ud2`, a bad pointer write and unbounded recursion. Each prints its own vector and RIP.
- For CI, write a value to port `0xf4`; QEMU exits with `(value << 1) | 1`, so success can never be exit code 0.
- Boot once with 128 MiB and once with 8 GiB of RAM.

## References

- [Limine boot protocol](https://github.com/limine-bootloader/limine-protocol/blob/trunk/PROTOCOL.md)
- [Multiboot2 specification](https://www.gnu.org/software/grub/manual/multiboot2/multiboot.html)
- [QEMU invocation options](https://www.qemu.org/docs/master/system/invocation.html)
