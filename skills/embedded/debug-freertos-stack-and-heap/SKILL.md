---
name: debug-freertos-stack-and-heap
description: Find stack overflows, heap exhaustion and fragmentation in FreeRTOS firmware and size memory from measurements. Use when vApplicationStackOverflowHook fires, pvPortMalloc returns NULL with free heap remaining, xTaskCreate fails, a crash moves when code changes, or ESP32 prints "Stack canary watchpoint triggered". Not for decoding fault registers; see diagnose-hard-faults-on-cortex-m.
license: MIT
metadata:
  subcategory: rtos
  technologies: freertos, c, esp-idf, arm cortex-m
  stage: debug
  level: mid
  environment: rtos firmware
  tools: gdb, map file, freertos
  outputs: stack budget, heap diagnosis, runtime memory checks
  related: design-freertos-task-architecture, diagnose-hard-faults-on-cortex-m, fit-firmware-in-constrained-memory, prevent-c-undefined-behavior
  version: '1.0'
  provenance: original
---

# Debug FreeRTOS stack and heap

End state: the task or allocation responsible is named with evidence, stack sizes come from high-water marks, and the checks stay on in field builds.

## Discover

- Which heap: search the build for `heap_1.c` to `heap_5.c`. `heap_2` never merges adjacent free blocks, so it fragments by design; `heap_4` merges.
- Stack units. `xTaskCreate` takes *words* in upstream FreeRTOS (512 means 2 KB on a Cortex-M) and *bytes* in ESP-IDF. Code ported between them is wrong by a factor of four, and only one direction crashes.
- Whether newlib's `malloc` is also linked. It uses the linker-script heap, separate from `configTOTAL_HEAP_SIZE`, so one can be exhausted while the other looks healthy.

## Workflow

1. **Turn on every check at once:**

   ```c
   #define configCHECK_FOR_STACK_OVERFLOW       2
   #define configUSE_MALLOC_FAILED_HOOK         1
   #define configUSE_TRACE_FACILITY             1
   #define INCLUDE_uxTaskGetStackHighWaterMark  1
   #define configASSERT(x) do { if (!(x)) { taskDISABLE_INTERRUPTS(); __BKPT(0); } } while (0)
   ```

2. **Read `pcTaskName` in the overflow hook under a debugger**, and treat it as a hint. The check runs at context switch, after the damage, and the overwritten neighbour may be the name itself.
3. **Catch the write as it happens.** Method 2 looks only at the last few bytes, so a large local array can jump over them. Put a hardware watchpoint on the lowest stack word, or on ESP-IDF set `CONFIG_FREERTOS_WATCHPOINT_END_OF_STACK`. RISC-V ESP chips have `CONFIG_ESP_SYSTEM_HW_STACK_GUARD`, enabled by default, which checks the stack pointer itself. On Armv8-M ports, `PSPLIM` raises a `STKOF` usage fault.
4. **Measure while exercising the worst path**: TLS handshake, error logging with `%f`, the deepest parser input. `uxTaskGetStackHighWaterMark(NULL)` returns the minimum ever free, in the units described above.
5. **Size from the measurement.** Keep about 20-25% headroom, more if the path under test was not the worst one you can construct.
6. **For heap, compare three numbers** from `vPortGetHeapStats`: total free, `xSizeOfLargestFreeBlockInBytes`, and `xMinimumEverFreeBytesRemaining`.

   | Pattern | Diagnosis |
   |---|---|
   | Free falls steadily | leak; log allocations by caller |
   | Free is stable, largest block shrinks | fragmentation; pool or allocate at start-up |
   | Minimum-ever is near zero, current is fine | transient peak; stagger the operations |

   On ESP-IDF use `heap_caps_get_largest_free_block(MALLOC_CAP_8BIT)`, per capability. A DMA allocation can fail while plenty of other heap remains.

## Pitfalls

- **ISRs do not use task stacks on Cortex-M.** They run on the main stack sized in the linker script (`_Min_Stack_Size`). An overflow there corrupts globals, and none of the FreeRTOS checks see it.
- **`printf("%f")` calls `malloc`** in newlib and wants over a kilobyte of stack. Adding a debug print to a tight task is a common way to create the bug you are chasing.
- **`-O0` builds use much more stack than `-Os`**, so high-water marks from debug builds do not transfer.
- **Heap corruption shows up at the next `pvPortMalloc` or `vPortFree`**, not at the bad write. `configENABLE_HEAP_PROTECTOR` in V11 validates block pointers there and moves detection closer to the cause.

## Verify

- Write past the end of a test task's stack deliberately. The hook must fire and the reset reason must be recorded.
- Run a 24-hour soak that logs all high-water marks and heap minima. The last six hours should be flat.
- Repeat the measurement with the release compiler flags on the target. Host ports use pthread stacks, so their high-water numbers mean nothing.

## References

- [FreeRTOS stack usage and overflow checking](https://www.freertos.org/Documentation/02-Kernel/02-Kernel-features/09-Memory-management/02-Stack-usage-and-stack-overflow-checking)
- [FreeRTOS heap memory management](https://www.freertos.org/Documentation/02-Kernel/02-Kernel-features/09-Memory-management/01-Memory-management)
- [ESP-IDF minimising RAM usage](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-guides/performance/ram-usage.html)
