---
name: fit-firmware-in-constrained-memory
description: Reduce flash and RAM use of microcontroller firmware by measuring the map file and removing the largest causes first. Use when the linker says "region FLASH overflowed by N bytes" or "will not fit in region RAM", an OTA slot is too small, or adding one printf or std::string costs tens of kilobytes. Not for runtime leaks or stack crashes; see debug-freertos-stack-and-heap.
license: MIT
metadata:
  subcategory: reliability
  technologies: c, c++, gcc, arm cortex-m, linker scripts
  stage: optimize
  level: mid
  environment: microcontroller firmware
  tools: arm-none-eabi-nm, arm-none-eabi-size, bloaty
  outputs: size report, reduced image, ci size budget
  related: debug-freertos-stack-and-heap, implement-safe-firmware-updates, shrink-rust-build-times-and-binaries, reduce-memory-footprint
  version: '1.0'
  provenance: original
---

# Fit firmware in constrained memory

End state: the image fits with headroom for the next release, each saving has a before and after number, and CI fails when the budget is exceeded.

## Workflow

1. **Get a baseline that sums correctly.** Flash use is `.text + .rodata + .data`; RAM is `.data + .bss` plus stacks and heap. Initialised variables are charged twice.

   ```bash
   arm-none-eabi-size -A build/app.elf
   arm-none-eabi-nm -C -S --size-sort -r build/app.elf | head -40
   arm-none-eabi-nm -C -S --size-sort -r build/app.elf | grep -i ' [bd] ' | head -20
   ```

   Add `-Wl,--print-memory-usage,-Map=build/app.map` to the link step.
2. **Ask why a large symbol is present.** The section "Archive member included to satisfy reference by file (symbol)" at the top of the map names the caller that dragged in each library object.
3. **Work through the usual causes, largest first:**

   | In the map | Remedy |
   |---|---|
   | `_dtoa_r`, `_printf_float`, `_svfprintf_r` | link with `--specs=nano.specs`, print scaled integers, drop `-u _printf_float` |
   | `__aeabi_dadd`, `__aeabi_ddiv` on an FPU part | accidental `double`; compile with `-Wdouble-promotion`, write `1.0f` |
   | `__cxa_demangle`, `_Unwind_*` | C++ exceptions: `-fno-exceptions -fno-rtti`, and override `__gnu_cxx::__verbose_terminate_handler` |
   | `__cxa_guard_acquire` | `-fno-threadsafe-statics`, if statics are initialised before threads start |
   | Large tables in `.data` | missing `const`; it moves them to flash and frees RAM |
   | Many path strings | `__FILE__` in assertions: use `-fmacro-prefix-map` or `__FILE_NAME__`, or log line and module IDs |

4. **Then compiler flags:** `-Os`, `-ffunction-sections -fdata-sections` with `-Wl,--gc-sections`. Vendor startup projects often omit the last one. Rebuild libraries with them too.
5. **Try `-flto`,** and test interrupts afterwards. With weak aliases defined in an assembly vector table, LTO may drop your C handler and leave the default; mark handlers `__attribute__((used))`.
6. **For RAM, account for stacks.** Compile with `-fstack-usage`, inspect the `.su` files, and combine them with run-time high-water marks. Overlay buffers that are never used at once in a `union`, with one owner enforced by the state machine.
7. **Set a CI budget** below the hard limit, such as 90% of the slot. Report the change per pull request.

## Decisions

- *Log strings dominate:* deferred formatting (Zephyr dictionary logging, `defmt` in Rust, Trice in C) keeps the text on the host.
- *TLS dominates:* limit cipher suites and curves, and shrink record buffers only if you control the server's maximum fragment size.
- *Still over by more than a third:* price a larger pin-compatible part before spending weeks. Many families offer the same package with twice the flash.

## Pitfalls

- **`--gc-sections` removes the vector table or registration arrays** unless they are wrapped in `KEEP()` in the linker script. The build is smaller and does not boot.
- **`-Os` changes timing.** Software delay loops and bit-banged protocols break; so does code with missing `volatile`.
- **The `.bin` may be larger than the sum** when sections are far apart, because the gap is filled. Check that load addresses are contiguous.
- **`nano.specs` prints `%lld` and `%zu` wrongly** in many builds, and `%f` prints nothing. Look for output that is silently empty.

## Verify

- Compare `size -A` before and after each change and keep only those that pay for themselves.
- Run the complete hardware regression on the final flags, with every interrupt source exercised at least once.
- Measure the worst-case stack again; inlining under LTO makes individual frames larger.
- Host builds use other type sizes and another libc, so their size figures do not transfer.

## References

- [GNU ld: section garbage collection and KEEP](https://sourceware.org/binutils/docs/ld/Input-Section-Keep.html)
- [GCC optimisation options](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html)
- [Zephyr dictionary-based logging](https://docs.zephyrproject.org/latest/services/logging/index.html)
