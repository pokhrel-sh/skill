---
name: structure-arduino-projects-beyond-sketches
description: Turn a sprawling Arduino .ino sketch into a reproducible, testable multi-file project with pinned cores and libraries. Use when the sketch only builds on one laptop, a library update broke it, delay() calls block everything, functions fail with "was not declared in this scope" after moving to .cpp, or the board freezes after days. Not for native ESP-IDF projects; see build-esp32-firmware-with-esp-idf.
license: MIT
metadata:
  subcategory: platforms
  technologies: arduino, platformio, c++, avr, esp32
  stage: maintain
  level: junior
  environment: arduino firmware
  tools: arduino-cli, platformio
  outputs: multi-file project, pinned build profile, host tests
  related: build-esp32-firmware-with-esp-idf, unit-test-firmware-on-host, model-state-machines-explicitly, fit-firmware-in-constrained-memory
  version: '1.0'
  provenance: original
---

# Structure Arduino projects beyond sketches

End state: one command builds the same binary on any machine, hardware access sits in thin files, and the logic runs in tests on a PC.

## Discover

- Record what builds today before touching anything: `arduino-cli core list`, `arduino-cli lib list`, and the board FQBN including its menu options.
- Search for `delay(`, `String`, `while (!Serial)`, and global objects whose constructors touch hardware. Those four account for most of the later work.

## Workflow

1. **Pin the toolchain first**, so that refactoring failures are yours and not a library's. With arduino-cli, put a `sketch.yaml` beside the sketch:

   ```yaml
   default_profile: uno
   profiles:
     uno:
       fqbn: arduino:avr:uno
       platforms:
         - platform: arduino:avr (1.8.6)
       libraries:
         - Adafruit BusIO (1.16.1)
   ```

   Then `arduino-cli compile --profile uno --warnings all`. Profile builds ignore globally installed libraries, which exposes hidden dependencies at once. The default warning level is `none`.
2. **Or use PlatformIO** when you need several boards or native tests. It has no lock file, so write exact versions (`lib_deps = bblanchon/ArduinoJson @ 7.2.1`). A caret range changes under you. Pin `platform` as well: `espressif32 @ 9.0.0` carries Arduino core 4.0.0 on ESP-IDF 6.1, a large jump from core 2.x.
3. **Move code out of the `.ino`.** The builder concatenates all `.ino` files and generates function prototypes for them, and does neither for `.cpp`. Every moved function therefore needs a header, and the file needs `#include <Arduino.h>`. In arduino-cli, only the sketch root and `src/` are compiled; other folders are ignored.
4. **Split by dependency, not by topic.** Drivers may include `Arduino.h`. Logic such as parsing, control and state machines may not, and takes time and readings as arguments.
5. **Replace `delay()` with elapsed-time checks**, using subtraction:

   ```cpp
   if (millis() - lastSample >= SAMPLE_MS) {   // correct across the 49.7-day rollover
     lastSample += SAMPLE_MS;                  // += keeps the average rate; = millis() drifts
     sample();
   }
   ```

6. **Add host tests** for the logic with a `[env:native]` environment and `pio test -e native`.

## Pitfalls

- **`if (millis() > next)` fails once every 49.7 days**, which reads as "it freezes after about seven weeks".
- **`while (!Serial);` on boards with native USB** (Leonardo, RP2040, many ESP32-S3) hangs forever without a PC attached. Bound it to a second or two.
- **`String` concatenation on a 2 KB AVR** fragments the heap until an allocation returns an empty string. No error is raised; text simply goes missing. Use fixed `char` buffers in long-running code.
- **Global constructors run before `setup()`**, in an unspecified order between files. Do hardware work in a `begin()` method.
- **Multi-byte variables shared with an ISR on 8-bit AVR** can be read half-updated even when `volatile`. Copy them inside `ATOMIC_BLOCK(ATOMIC_RESTORESTATE)`.
- **String literals consume RAM on AVR** unless wrapped in `F()`. On ESP32 and other cores with memory-mapped flash, `F()` saves nothing.

## Verify

- Build in a fresh container with only `arduino-cli` or `pio` installed.
- Compare flash and RAM use before and after the split. A pure restructure should move them by a few percent at most.
- Preload the time source near `0xFFFFFFF0` in a native test and step across zero.
- Leave the real board running for 48 hours and log free memory. A host test has gigabytes of heap and will never show fragmentation.

## References

- [Arduino sketch project file](https://docs.arduino.cc/arduino-cli/sketch-project-file/)
- [Arduino sketch build process](https://docs.arduino.cc/arduino-cli/sketch-build-process/)
- [PlatformIO unit testing](https://docs.platformio.org/en/latest/advanced/unit-testing/index.html)
