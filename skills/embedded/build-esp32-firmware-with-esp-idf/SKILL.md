---
name: build-esp32-firmware-with-esp-idf
description: Structure, configure, build and migrate ESP32-family firmware on ESP-IDF 5.x and 6.x. Use when idf.py builds break after an upgrade ("json component not found", missing mqtt_client.h, legacy driver warnings, orphan section errors), when sdkconfig.defaults edits are ignored, or when a board boot-loops with a brownout or strapping problem. Not for Arduino-framework projects; see structure-arduino-projects-beyond-sketches.
license: MIT
metadata:
  subcategory: platforms
  technologies: esp32, esp-idf, freertos, c, cmake
  stage: implement
  level: mid
  environment: esp32 firmware
  tools: idf.py, esptool, menuconfig
  outputs: esp-idf project, sdkconfig defaults, pinned dependencies
  related: implement-safe-firmware-updates, debug-freertos-stack-and-heap, provision-iot-devices-securely, structure-arduino-projects-beyond-sketches
  version: '1.0'
  provenance: original
---

# Build ESP32 firmware with ESP-IDF

End state: a clean clone builds the same image from pinned tools and dependencies, configuration lives in reviewed defaults files, and the board boots reliably on its own supply.

## Discover

- `idf.py --version` and the `idf_component.yml` constraints. Facts below are for v6.0-v6.1 unless marked.
- `grep CONFIG_IDF_TARGET= sdkconfig`, plus the chip revision that `idf.py flash` prints. Feature availability depends on both.
- Whether `sdkconfig` is committed alongside `sdkconfig.defaults`. Having both hides which one is in charge.

## Workflow

1. **Make defaults authoritative.** Commit `sdkconfig.defaults` and `sdkconfig.defaults.esp32s3`-style overrides, and ignore `sdkconfig`. Defaults apply only when `sdkconfig` does not exist, so an edited defaults file does nothing until you delete it. Use `idf.py save-defconfig` to extract the minimal set.
2. **Pin dependencies.** Commit `dependencies.lock`, which the Component Manager writes, and build in the `espressif/idf` Docker image with an exact tag.
3. **Declare the components you use.** `REQUIRES` is public and `PRIV_REQUIRES` is not. The monolithic `driver` component no longer re-exports its parts in v6.0, so name `esp_driver_gptimer`, `esp_driver_spi` and so on.
4. **Migrate to v6 in this order**, building after each step:

   | Symptom | Change |
   |---|---|
   | `json` component missing | `idf.py add-dependency "espressif/cjson"`, drop `json` from `REQUIRES` |
   | `mqtt_client.h` not found | `idf.py add-dependency espressif/mqtt`; the API is unchanged |
   | `wifi_prov_*` undefined | component `espressif/network_provisioning`, functions renamed `network_prov_*` |
   | `driver/adc.h`, `driver/mcpwm.h` missing | removed; use `esp_adc/` headers and `driver/mcpwm_prelude.h` |
   | `portTICK_PERIOD_MS` undeclared after a driver include | driver headers no longer pull in FreeRTOS; include it yourself |
   | Linker error about orphan sections | place the section with a linker fragment, rather than downgrading the check |
   | `mbedtls_sha256_*` and similar undefined | Mbed TLS 4: move to the PSA Crypto API |

5. **Partition for updates now.** Changing the partition table in the field is far riskier than leaving a gap. Reserve two OTA slots, `otadata`, and a coredump partition from the first release.
6. **Look at size per component**: `idf.py size-components`, and `idf.py size --format json2` in CI. The older `json` format was replaced in v6.0.

## Pitfalls

- **`idf.py set-target` deletes the build directory and regenerates `sdkconfig`.** Uncommitted menuconfig choices go with it.
- **Fast reflash (v6.1).** `idf.py flash` writes only the regions that differ from the last flashed files in `build/`. After swapping boards, or after an OTA changed the flash contents, run `idf.py flash --all`.
- **GPIO12 (MTDI) high at reset on the original ESP32** selects 1.8 V flash and the chip fails to boot. An external pull-up on that pin breaks only some boards, depending on eFuse settings.
- **ADC2 is unusable while Wi-Fi is active on the original ESP32.** Put battery sensing on ADC1.
- **`Brownout detector was triggered` when Wi-Fi starts** is a supply problem. Radio peaks run to several hundred mA; add bulk capacitance near the module instead of disabling the detector.
- **Picolibc is the default C library since v6.0.** Prebuilt archives compiled against Newlib headers that touch `struct reent` can corrupt the stack.

## Verify

- Delete `build/`, `sdkconfig` and `managed_components/`, rebuild, and compare the ELF SHA-256 shown in the boot log with `CONFIG_APP_REPRODUCIBLE_BUILD=y`.
- Power the board from its production supply, not a USB hub, and run 50 cold boots with Wi-Fi association.
- Read `esp_reset_reason()` at start-up and send it to your logs. Any `ESP_RST_BROWNOUT` or `ESP_RST_PANIC` in the soak fails the build.
- The `linux` target and QEMU check logic only. Neither reproduces RF current peaks, strapping or cache-disabled windows.

## References

- [ESP-IDF 5.x to 6.0 migration guides](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/migration-guides/release-6.x/6.0/index.html)
- [ESP-IDF build system](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-guides/build-system.html)
- [IDF Component Manager documentation](https://docs.espressif.com/projects/idf-component-manager/en/latest/)
