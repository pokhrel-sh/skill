---
name: write-safe-interrupt-handlers
description: Write short, correct interrupt service routines and share data with them safely on Cortex-M, AVR and ESP32. Use when an ISR fires twice, a flag set in an interrupt is never seen, configASSERT trips in a FromISR call, "Interrupt wdt timeout" or "Cache disabled but cached memory region accessed" appears, or counters read by main are corrupt. Not for transferring bulk data; see configure-dma-transfers.
license: MIT
metadata:
  subcategory: peripherals
  technologies: arm cortex-m, esp32, avr, freertos, c
  stage: implement
  level: mid
  environment: bare-metal or rtos firmware
  tools: gdb, oscilloscope
  outputs: interrupt handlers, priority map, latency measurements
  related: configure-dma-transfers, design-freertos-task-architecture, use-atomics-and-memory-ordering, diagnose-hard-faults-on-cortex-m
  version: '1.0'
  provenance: original
---

# Write safe interrupt handlers

End state: each handler acknowledges its source, moves the minimum of data and leaves; the priority map is written down; worst-case latency has been measured.

## Workflow

1. **Draw the priority map first.** On Cortex-M a *lower* number is more urgent, and every interrupt resets to 0, the most urgent. With FreeRTOS, any handler that calls a `...FromISR` function must have a number equal to or greater than `configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY`. Forgetting `NVIC_SetPriority` therefore puts the handler in the forbidden zone.
2. **Set priority grouping to all-preemption bits** on STM32 before starting the kernel: `NVIC_SetPriorityGrouping(0)` or `HAL_NVIC_SetPriorityGrouping(NVIC_PRIORITYGROUP_4)`.
3. **Clear the source early**, then handle it. If the clear is the last instruction, the write may still be in the bus buffer at exception return and the handler runs again. When it has to be last, follow it with `__DSB()`.
4. **Clear write-1-to-clear flags with `=`, not `|=`.** The read-modify-write in `EXTI->PR |= EXTI_PR_PR3` writes back every pending bit and discards other interrupts.
5. **Hand over and leave:**

   ```c
   void EXTI3_IRQHandler(void)
   {
       BaseType_t woken = pdFALSE;
       EXTI->PR = EXTI_PR_PR3;
       vTaskNotifyGiveFromISR(button_task, &woken);
       portYIELD_FROM_ISR(woken);   /* without this the task waits for the next tick */
   }
   ```

6. **Share data deliberately.** `volatile` stops the compiler caching a value and gives neither atomicity nor ordering between variables. One aligned 32-bit store is atomic on Cortex-M; `counter++`, 64-bit values and structs are not. Use a single-producer ring buffer, or a critical section around the reader.
7. **Save and restore the mask** instead of enabling unconditionally, so that nested critical sections work:

   ```c
   uint32_t primask = __get_PRIMASK();
   __disable_irq();
   snapshot = shared;
   __set_PRIMASK(primask);
   ```

## Decisions

- *Mechanical inputs:* do not debounce in an edge interrupt. Disable the interrupt, start a 10-20 ms timer, sample the level, re-enable; or poll every 5 ms from a timer.
- *ESP-IDF handler that must run during flash writes:* register with `ESP_INTR_FLAG_IRAM` and keep code *and* constants in internal memory. Without the flag, the handler is postponed while flash is erased, which can take tens to hundreds of milliseconds.
- *Zero-latency control loop:* give it a priority above the kernel's mask and call no RTOS function from it. Pend a second, lower-priority interrupt to signal tasks.

## Pitfalls

- **`IRAM_ATTR` on the handler alone is not enough.** A `switch` compiled to a jump table, a `const` array or a called library function may still be in flash. The crash then occurs only when an NVS write coincides with the interrupt.
- **Cortex-M0/M0+ has no `BASEPRI`.** FreeRTOS critical sections there disable everything, so "above the kernel" priorities do not exist.
- **Breakpoints hide missing-clear bugs**, because the peripheral flag settles while halted.
- **Floating point in an ISR on M4F/M7** is legal, but it triggers lazy stacking of 18 extra words on the interrupted stack. Budget for that in each task.

## Verify

- Raise a GPIO on entry and lower it on exit. Trigger a scope from the external event and use infinite persistence to read worst-case latency and duration under full load.
- Fire the interrupt from a signal generator at 1.5 times the maximum expected rate and compare a hardware count with the software count.
- Keep `configASSERT` defined; it checks interrupt priority inside every `FromISR` call.
- QEMU and host mocks deliver interrupts at convenient boundaries, so torn reads must be hunted on silicon.

## References

- [FreeRTOS on Cortex-M: interrupt priorities](https://www.freertos.org/Documentation/02-Kernel/03-Supported-devices/04-Demos/ARM-Cortex/RTOS-Cortex-M3-M4)
- [ESP-IDF interrupt allocation](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/intr_alloc.html)
- [CMSIS-Core NVIC functions](https://arm-software.github.io/CMSIS_6/latest/Core/group__NVIC__gr.html)
