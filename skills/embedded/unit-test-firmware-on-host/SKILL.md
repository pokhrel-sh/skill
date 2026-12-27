---
name: unit-test-firmware-on-host
description: Run firmware logic as fast native tests on a PC with Unity, Ceedling, GoogleTest, Zephyr native_sim or the ESP-IDF linux target. Use when every change needs flashing to try it, driver calls make code untestable, vendor headers will not compile on x86, or host tests pass but the same code misbehaves on target. Not for electrical, timing or interrupt behaviour; see build-hardware-in-the-loop-rigs.
license: MIT
metadata:
  subcategory: testing
  technologies: c, c++, unity, zephyr, esp-idf
  stage: test
  level: mid
  environment: developer workstation and ci
  tools: ceedling, gcc, west twister, idf.py
  outputs: hardware seams, host test suite, sanitizer build
  related: build-hardware-in-the-loop-rigs, find-memory-bugs-with-sanitizers, characterize-legacy-code-before-change, fuzz-test-parsers-and-apis
  version: '1.0'
  provenance: original
---

# Unit test firmware on the host

End state: parsers, state machines, control math and error handling run in seconds under sanitizers, and a short list states what is left to hardware tests.

## Discover

- `grep -rl "stm32\|esp_\|zephyr/drivers" src/` shows how far vendor headers have spread. Files without them are testable today.
- Find logic hidden in ISRs and register writes. That is what to extract first.

## Workflow

1. **Cut a seam at the operation, not at the register.** `sensor_read(&sample)` survives an MCU change; a mock of `HAL_I2C_Mem_Read` ties the tests to call order and breaks on every refactor. Link a fake at build time in C, or pass a struct of function pointers where several variants coexist.
2. **Inject time and randomness.** Functions take `now_ms` as an argument. A test then covers a 49-day counter wrap in microseconds.
3. **Pick the runner:**

   | Project | Runner |
   |---|---|
   | Plain C | Unity, with CMock through Ceedling, or `fff` for small fakes |
   | C++ | GoogleTest |
   | Zephyr | ztest on `native_sim`, run by Twister |
   | ESP-IDF | `idf.py --preview set-target linux`, still marked experimental; CMock needs Ruby |

4. **Build with sanitizers and target-like semantics:**

   ```bash
   gcc -std=c17 -Wall -Wextra -Wconversion -fsanitize=address,undefined \
     -fno-sanitize-recover=all -funsigned-char -Isrc -Itest/fakes \
     src/parser.c test/test_parser.c unity/unity.c -o test_parser
   ./test_parser
   ```

   Plain `char` is unsigned on Arm and signed on x86, hence `-funsigned-char`. On Zephyr set `CONFIG_ASAN=y` and `CONFIG_UBSAN=y`.
5. **Test the failure paths**, which the bench rarely exercises: the bus error at each step of a multi-step initialisation, a full queue, a corrupt settings page, a truncated frame.
6. **Record real data.** Dump sensor or bus traffic from the board into a file, and replay it. Invented inputs are too clean.
7. **Run the same test sources on the target** periodically. Unity and ztest both build for the device, and disagreement between the two is a finding.

## Where host and target differ

- **Type sizes:** `long`, `size_t` and pointers are 64-bit on the PC. Try `-m32` or `native_sim` (32-bit by default; the 64-bit variant is `native_sim/native/64`). Use fixed-width types in formats that leave the device.
- **Alignment:** x86 tolerates a misaligned cast that faults on Cortex-M0. UBSan's alignment check reports it.
- **Floating point:** a single-precision FPU and flush-to-zero settings change the last digits. Compare with a tolerance.
- **Concurrency:** `native_sim` runs threads in simulated time, and code takes zero time. Races, priority problems and missed deadlines cannot occur there.

## Pitfalls

- **Mocks that restate the implementation.** A test that expects five calls in order proves that the code is the code. Assert on outcomes held in the fake.
- **Fakes that never fail** or answer instantly teach the wrong contract. Give each one an error injection knob, and check it against a hardware capture.
- **`#ifdef UNIT_TEST` in production files** tests something you do not ship. Move the boundary instead.
- **Static state between tests.** Firmware modules are full of file-level variables; without a reset function, results depend on order.
- **Coverage from host runs counts only code compiled there.** Report drivers separately as uncovered.

## Verify

- Break the code on purpose, by inverting a comparison or dropping a bounds check, and confirm that a test fails.
- Shuffle the test order and run 20 times.
- Keep the suite under ten seconds, or developers will skip it.
- For each bug found on hardware, note whether a host test could have caught it. If so, add it before fixing.

## References

- [Unity test framework](https://www.throwtheswitch.org/unity)
- [Zephyr native_sim](https://docs.zephyrproject.org/latest/boards/native/native_sim/doc/index.html)
- [ESP-IDF applications on host](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-guides/host-apps.html)
