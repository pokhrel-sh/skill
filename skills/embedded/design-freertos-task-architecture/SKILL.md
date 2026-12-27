---
name: design-freertos-task-architecture
description: Decide task boundaries, priorities, communication primitives and stack budgets for FreeRTOS firmware so deadlines hold under load. Use when a design has one task per feature, high-priority work misses deadlines, vTaskDelay(1) starves the idle task on ESP32, two tasks fight over a peripheral, or mutex use causes priority inversion. Not for tracking down an existing overflow; see debug-freertos-stack-and-heap.
license: MIT
metadata:
  subcategory: rtos
  technologies: freertos, c, esp-idf, arm cortex-m
  stage: design
  level: senior
  environment: rtos firmware
  tools: systemview, tracealyzer
  outputs: task table, priority assignment, inter-task interface design
  related: debug-freertos-stack-and-heap, write-safe-interrupt-handlers, use-watchdogs-effectively, model-state-machines-explicitly
  version: '1.0'
  provenance: original
---

# Design a FreeRTOS task architecture

End state: a one-page table listing each task with its trigger, period or deadline, worst-case execution time, priority, stack and blocking calls, which the code and a trace both agree with.

## Discover

- `FreeRTOSConfig.h`: `configTICK_RATE_HZ`, `configMAX_PRIORITIES`, `configUSE_TIME_SLICING`, `configTIMER_TASK_PRIORITY`, and `configMAX_SYSCALL_INTERRUPT_PRIORITY`.
- Vendor tasks you do not control. On ESP32 the Wi-Fi task and `esp_timer` run above most application priorities; `vTaskList()` shows them all.
- Every shared peripheral, and every function that can block with `portMAX_DELAY`.

## Workflow

1. **Create a task only for a distinct deadline or a distinct blocking source.** Two activities with the same period and no blocking belong in one task. Each extra task costs a control block, a stack and a race to reason about.
2. **Give each peripheral one owner task.** Others send it requests through a queue. This removes most mutexes, and with them most priority inversion.
3. **Assign priorities by deadline, shortest highest**, not by importance. "Safety is critical" does not make a 1 Hz check outrank a 1 kHz loop. As a first filter, add up execution time divided by period. Below about 69% total, rate-monotonic priorities meet every deadline for independent periodic tasks; above that, do a response-time calculation.
4. **Pick the cheapest primitive that fits:**

   | Need | Primitive |
   |---|---|
   | Wake one known task from an ISR | direct-to-task notification |
   | Bytes, exactly one writer and one reader | stream buffer |
   | Fixed-size messages, many writers | queue; send a pointer only with a clear owner |
   | Exclusive access in task context | mutex, which has priority inheritance |
   | Count or signal between contexts | semaphore, which has *no* inheritance |

5. **Drive periodic work with `vTaskDelayUntil`** (or `xTaskDelayUntil`, whose return value reports an overrun). `vTaskDelay` measures from the call, so the period grows by the execution time.
6. **Budget the timer service task.** All software timer callbacks share one task and one stack. A callback that blocks delays every other timer in the system.
7. **Bound every wait** outside of idle workers, and define what the task does on timeout.

## Pitfalls

- **`pdMS_TO_TICKS(1)` is 0 at a 100 Hz tick**, the ESP-IDF default. `vTaskDelay(0)` only yields to equal or higher priority, so the idle task starves and the task watchdog fires. Raise `CONFIG_FREERTOS_HZ` or block on an event.
- **Notification index 0 is used internally by stream and message buffers.** A task that blocks on one while also receiving plain notifications gets false wake-ups. Use the indexed API with another slot.
- **Inherited priority drops only when the task has released all its mutexes.** Holding two at once keeps the low task boosted longer than you expect.
- **Two cores (ESP32, RP2040) invalidate "higher priority means exclusive".** The lower task runs simultaneously on the other core. Protect the data or pin both tasks to the same core.
- **Deleting tasks relies on the idle task** to free dynamic memory. Create tasks at start-up and keep them.

## Verify

- Record a SystemView or Tracealyzer trace on target at maximum load, and read worst-case response per task off it, not the average.
- Toggle a GPIO at the start of the tightest loop and view its jitter on a scope with infinite persistence for ten minutes.
- Inject a stall in each low-priority task. Tasks with higher priority must keep their deadlines.
- The FreeRTOS POSIX and Windows ports check message flow only. Their timing has no relation to the target.

## References

- [FreeRTOS direct-to-task notifications](https://www.freertos.org/Documentation/02-Kernel/02-Kernel-features/03-Direct-to-task-notifications/01-Task-notifications)
- [ESP-IDF FreeRTOS (SMP differences)](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/freertos_idf.html)
- [Liu and Layland, scheduling algorithms for hard real-time](https://doi.org/10.1145/321738.321743)
