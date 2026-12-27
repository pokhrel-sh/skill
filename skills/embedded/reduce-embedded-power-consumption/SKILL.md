---
name: reduce-embedded-power-consumption
description: Cut average current of battery-powered firmware by measuring the current profile and removing leakage, long wake times and blocked sleep states. Use when sleep current is hundreds of microamps instead of single digits, battery life is far below the datasheet figure, the chip never enters Stop or deep sleep, or current only drops with the debugger unplugged. Not for turning a profile into a lifetime figure; see estimate-battery-life.
license: MIT
metadata:
  subcategory: power
  technologies: stm32, esp32, nrf52, zephyr, freertos
  stage: optimize
  level: senior
  environment: battery-powered device firmware
  tools: power profiler, multimeter, oscilloscope
  outputs: current profile, sleep-state fixes, power regression limit
  related: estimate-battery-life, design-freertos-task-architecture, build-ble-peripheral-firmware, bring-up-custom-mcu-board
  version: '1.0'
  provenance: original
---

# Reduce embedded power consumption

End state: a recorded current trace where each plateau and spike is attributed to a cause, with the sleep floor near the sum of the datasheet figures.

## Workflow

1. **Measure at the battery terminals** with an instrument that spans microamps to hundreds of milliamps, such as a Nordic PPK2 or Joulescope. A multimeter's microamp range drops enough voltage across its shunt to brown out the radio, and its average hides spikes.
2. **Disconnect everything that lies:** debugger, USB-serial adapter, power LED. An attached debugger keeps clocks alive in Stop mode, and the state persists until a power cycle, so a reset is not enough.
3. **Establish the board's floor.** Flash firmware that only configures pins and enters the deepest state. If this image already draws too much, stop looking at the application.
4. **Split a high floor by category:**

   | Extra current | Suspect |
   |---|---|
   | 5-100 uA, stable | regulator quiescent current, battery divider, pull-ups against a low pin |
   | Changes when you touch the board | floating inputs; set unused pins to analog or pulled |
   | 100-600 uA | UART receiver or high-frequency clock still on; a sensor left in active mode |
   | More than 1 mA | the MCU never sleeps; an interrupt is pending |

5. **Find what blocks sleep.** On Zephyr, a console UART with receive enabled is the common one. Suspend it with `CONFIG_PM_DEVICE_RUNTIME`, or build without the console. On ESP-IDF, `esp_pm_dump_locks(stdout)` lists the lock holders, and `CONFIG_PM_PROFILING` adds how long each was held. On FreeRTOS, `configUSE_TICKLESS_IDLE` does nothing while any task polls at a short period.
6. **Then shorten the awake time**, because active charge usually dominates once the floor is right. Run fast and sleep early: leakage and regulator overhead are paid per second, so a lower clock rarely saves energy. Lower it only while waiting on a peripheral that cannot be handled by DMA.
7. **Batch radio use.** Connection set-up often costs more than the payload. Sending ten readings together approaches a tenfold saving of radio energy.

## Pitfalls

- **External parts are back-powered through signal lines.** Cutting a sensor's supply while SDA or CS stays high feeds it through its protection diodes. Drive those lines low, or make them high-impedance, first.
- **ESP32 pins with fixed pull resistors** leak in deep sleep if the board pulls the other way. GPIO12 on WROVER modules is an example; call `rtc_gpio_isolate(GPIO_NUM_12)`.
- **STM32 wakes from Stop on an internal oscillator.** Code that forgets to restore clocks runs slowly, stays awake longer and raises the average.
- **SPI flash draws tens of microamps in standby** until told to enter deep power-down (`0xB9`), and takes `tRES1` to come back.
- **An LDO at light load can beat a buck converter.** Compare quiescent current at the sleep load, not peak efficiency.

## Verify

- Log one complete duty cycle, including the rare events: retries with the access point off, a daily sync, a low-battery warning.
- Compare the charge per cycle (uC) before and after each change; average current alone depends on how long you recorded.
- Repeat at the highest rated temperature, where leakage can multiply.
- Add a limit to the hardware test rig, for example "sleep below 6 uA after 10 s", so that a new driver cannot regress it. No simulator predicts leakage through pins and external parts.

## References

- [Zephyr device runtime power management](https://docs.zephyrproject.org/latest/services/pm/device_runtime.html)
- [ESP-IDF sleep modes](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/sleep_modes.html)
