---
name: build-zephyr-applications
description: Build and configure Zephyr RTOS applications with west, devicetree overlays, Kconfig and sysbuild, and upgrade them between releases. Use when linking fails with "undefined reference to __device_dts_ord_", a CONFIG option "was assigned the value y but got the value n", an overlay seems ignored, or a move to Zephyr 4.4 or 4.5 breaks the build. Not for defining new board hardware from scratch; see bring-up-custom-mcu-board.
license: MIT
metadata:
  subcategory: rtos
  technologies: zephyr, devicetree, kconfig, cmake, c
  stage: implement
  level: mid
  environment: zephyr firmware
  tools: west, cmake, dtc
  outputs: zephyr application, overlays, pinned workspace manifest
  related: bring-up-custom-mcu-board, build-ble-peripheral-firmware, implement-safe-firmware-updates, unit-test-firmware-on-host
  version: '1.0'
  provenance: original
---

# Build Zephyr applications

End state: a T2 workspace whose manifest pins Zephyr, hardware described in overlays, features in Kconfig fragments, and generated output you have read rather than assumed.

## Discover

- `west topdir`, `west list zephyr`, and `cat zephyr/VERSION`. Forks such as nRF Connect SDK trail or patch upstream, so check which documentation applies.
- Is the application in its own manifest repository, or sitting inside the Zephyr tree? The second cannot pin a version.

## Workflow

1. **Pin Zephyr to a tag** in your `west.yml`, and use `name-allowlist` for modules. That turns a very large `west update` into the few HALs you need.
2. **Build with the full board target**, qualifiers included, and sysbuild if there is a bootloader or second core:

   ```bash
   west build -p auto -b nrf5340dk/nrf5340/cpuapp --sysbuild app
   west build -d build/app -t rom_report
   ```

3. **Describe hardware in `boards/BOARD_QUALIFIERS.overlay`**, with `/` in the name replaced by `_`. Fetch devices with `DEVICE_DT_GET(DT_NODELABEL(...))` and check `device_is_ready()` before use.
4. **Read the generated files when something is ignored.** `build/app/zephyr/zephyr.dts` is the merged tree, and `build/app/zephyr/.config` is the final configuration. If your node or symbol is absent there, no application code can help.
5. **Pass options to the right image.** Under sysbuild, `-DCONFIG_FOO=y` goes to the main application, `-Dmcuboot_CONFIG_FOO=y` to MCUboot, and `SB_CONFIG_*` belongs in `sysbuild.conf`.
6. **Upgrade one minor release at a time**, reading each migration guide:
   - 4.4 requires Zephyr SDK 1.0 and Python 3.12, and moves NVS and ZMS headers to `zephyr/kvss/`.
   - 4.5 drops C standards older than C17, requires the `zephyr/` include prefix by default, needs CMake 3.28, and removes `ninja flash` and `ninja debug` in favour of `west flash` and `west debug`.

## Decisions

| Error | Meaning |
|---|---|
| `undefined reference to __device_dts_ord_N` | The node exists but no driver instance was compiled. Look up N in `devicetree_generated.h`, then check `status = "okay"` and the driver's Kconfig, bus driver included |
| `CONFIG_X was assigned the value 'y' but got the value 'n'` | An unmet dependency. Open `west build -t menuconfig`, search with `/`, read "Depends on" |
| `DT_N_..._P_... undeclared` | The property or label is not in the merged tree; often an overlay for a different board name |

## Pitfalls

- **Editing an overlay's file name, or adding a new one, needs a pristine build.** CMake caches the list of overlays found at first configure.
- **Setting a symbol with no prompt** in `prj.conf` has no effect. It is only ever selected or defaulted by others.
- **The system workqueue is shared with subsystems.** A blocking call in a `k_work` handler stalls them; create your own queue.
- **`printk` and deferred logging lose the final lines before a crash.** Set `CONFIG_LOG_MODE_IMMEDIATE=y` while debugging one, and accept that timing changes.
- **`k_sleep(K_MSEC(1))` can last longer than expected** when `CONFIG_SYS_CLOCK_TICKS_PER_SEC` is low, because sleeps round up to whole ticks.

## Verify

- Delete the workspace, run `west init -l app && west update`, and build. An untracked change to the Zephyr tree is the usual reason this fails.
- `west build -t hardenconfig` before release, reviewing every line it reports.
- Run `west twister -T app -p native_sim` for logic, then the same suite with `--device-testing --hardware-map map.yml`. `native_sim` executes instantly in simulated time, so a race or a missed interrupt deadline cannot appear there.

## References

- [Zephyr devicetree HOWTOs](https://docs.zephyrproject.org/latest/build/dts/howtos.html)
- [Zephyr sysbuild](https://docs.zephyrproject.org/latest/build/sysbuild/index.html)
- [Migration guide to Zephyr 4.4](https://docs.zephyrproject.org/latest/releases/migration-guide-4.4.html)
