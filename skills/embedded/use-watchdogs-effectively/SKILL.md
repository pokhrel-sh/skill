---
name: use-watchdogs-effectively
description: Design watchdog supervision that detects real hangs, leaves diagnostic evidence and does not reset healthy devices. Use when a device freezes in the field despite a watchdog, resets in a loop after an update, logs "Task watchdog got triggered", resets only in sleep, or the watchdog is fed from a timer interrupt. Not for analysing the crash itself; see diagnose-hard-faults-on-cortex-m.
license: MIT
metadata:
  subcategory: reliability
  technologies: freertos, zephyr, esp-idf, stm32, c
  stage: implement
  level: mid
  environment: microcontroller firmware
  tools: debugger, reset reason registers
  outputs: supervision design, timeout budget, reset reason telemetry
  related: design-freertos-task-architecture, diagnose-hard-faults-on-cortex-m, implement-safe-firmware-updates, reduce-embedded-power-consumption
  version: '1.0'
  provenance: original
---

# Use watchdogs effectively

End state: the hardware timer is fed only when every critical activity has recently proved progress, and each reset arrives at your backend with a cause.

## Discover

- `grep` for every feed call. A feed in a timer ISR, the idle hook or a dedicated high-priority task proves only that this one context runs.
- Find out whether the timer can be stopped. STM32 IWDG and the Nordic WDT cannot be disabled or reconfigured until reset, and that includes the case where the bootloader started them.
- Read the reset-cause register at boot. If the code never clears it, all past causes accumulate and the log is worthless.

## Workflow

1. **List what must make progress**, with the longest legitimate gap for each: control loop 10 ms, radio task 30 s, storage 2 s.
2. **Have each task check in after finishing useful work**, not at the top of its loop. A task that loops around a failing driver call still reaches the top.
3. **Let one supervisor feed the hardware** only if all check-ins are fresh:

   ```c
   #define ALL_TASKS (TASK_CONTROL | TASK_RADIO | TASK_STORAGE)
   if ((atomic_exchange(&alive, 0) & ALL_TASKS) == ALL_TASKS) {
       HAL_IWDG_Refresh(&hiwdg);
   }
   ```

   Zephyr offers this as `task_wdt_add()` channels, with `CONFIG_TASK_WDT_HW_FALLBACK` covering a dead scheduler.
4. **Set the timeout from the slowest legitimate path**, flash erase and TLS handshake included, at 2-3 times the measured worst case. Then check the oscillator: IWDG runs from the LSI, whose frequency can vary by tens of percent between parts and over temperature.
5. **Save evidence before the reset.** Use an early-warning interrupt (WWDG, or a callback on a task watchdog) to store the program counter, task name and stale check-in bits in no-init RAM. Report them after boot. The IWDG on many STM32 parts resets with no warning, so run a slightly shorter software deadline ahead of it.
6. **Escalate on repeats.** Count consecutive watchdog resets in retained memory. After three or so, start a minimal mode that keeps the update path alive.

## Platform behaviour that surprises

| Platform | Behaviour |
|---|---|
| ESP-IDF | The task watchdog only *prints* by default; set `CONFIG_ESP_TASK_WDT_PANIC=y` to reset. By default it watches the idle tasks, so it reports CPU hogging and not your stuck, blocked task. Subscribe yours with `esp_task_wdt_add()` |
| Zephyr 4.4+ | `CONFIG_WDT_DISABLE_AT_BOOT=n` no longer starts a watchdog for you, and options such as `CONFIG_IWDG_STM32_INITIAL_TIMEOUT` are gone. Set it up in code or lose protection silently on upgrade |
| MCUboot on Zephyr | Can install a watchdog at boot with a five-minute default. The application inherits it and has to feed it |
| STM32 IWDG | Keeps counting in Stop and Standby unless the option bytes freeze it |

## Pitfalls

- **Debug halts trip the timer.** Set the `DBG_IWDG_STOP` bit in debug builds. Do not compile the watchdog out, or it is first exercised in production.
- **Feeding inside a long loop to "fix" a reset** turns off protection for exactly that loop. Bound the loop first.
- **Windowed mode** also resets on an early feed. This catches runaway code, but only suits strictly periodic feeders.
- **An internal watchdog cannot reset an external modem or sensor.** A device that comes back while its modem is latched up is still offline. Give those parts a switchable supply.

## Verify

- Build a hidden command per failure: suspend each critical task, spin with interrupts masked, deadlock two mutexes, stop the system clock. Each must reset within its budget, and with the right recorded cause.
- Run the longest legitimate operations back to back for a day with zero resets.
- Test at temperature extremes, where the LSI drifts, and across sleep cycles.
- Emulators may not implement the independent oscillator, so a timing pass there does not count.

## References

- [ESP-IDF watchdogs](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/wdts.html)
- [Zephyr task watchdog](https://docs.zephyrproject.org/latest/services/task_wdt/index.html)
- [Memfault: a guide to watchdog timers](https://interrupt.memfault.com/blog/firmware-watchdog-best-practices)
