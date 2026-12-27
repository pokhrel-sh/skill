---
name: configure-dma-transfers
description: Set up DMA for ADC, UART, SPI and memory transfers with correct buffer placement, cache handling and completion logic. Use when a DMA buffer stays all zeros, data is stale by one transfer, it works in debug but not with the D-cache on, a transfer error flag sets immediately on STM32H7, or circular buffers tear. Not for choosing what runs in the ISR itself; see write-safe-interrupt-handlers.
license: MIT
metadata:
  subcategory: peripherals
  technologies: stm32, arm cortex-m, esp32, c
  stage: implement
  level: senior
  environment: microcontroller firmware
  tools: gdb, map file, logic analyzer
  outputs: dma configuration, buffer placement rules, throughput measurement
  related: write-safe-interrupt-handlers, drive-spi-devices, build-robust-uart-protocols, configure-stm32-clocks-and-peripherals
  version: '1.0'
  provenance: original
---

# Configure DMA transfers

End state: buffers live in memory the controller can reach, ownership between CPU and DMA is explicit, and every error flag is handled.

## Discover

- Look up the buffer's address in the map file, then check the reference manual's bus matrix for the controller in use. Do this before reading any code.
- Is there a data cache? Cortex-M7 yes; M0-M4 no; M33 parts vary (STM32H5 and U5 cache external memory). `SCB->CCR` bit 16 tells you whether it is on.
- Note request routing: a fixed stream/channel table (F1, F4), or a DMAMUX or GPDMA (G4, H7, U5), where any request goes to any channel.

## Workflow

1. **Place the buffer.** On STM32H7, DMA1 and DMA2 cannot reach DTCM at `0x20000000`, which many default linker scripts use for all data. Give DMA its own section in D2 SRAM (`0x30000000`) and enable that SRAM's clock. BDMA reaches only D3 SRAM.
2. **Align and pad to the cache line**, 32 bytes on Cortex-M7, for both address and size. Otherwise invalidating the buffer also throws away a neighbouring variable's unsaved value.
3. **Maintain the cache in the right direction:**

   ```c
   /* CPU wrote tx, DMA will read it */
   SCB_CleanDCache_by_Addr((uint32_t *)tx, sizeof tx);
   __DSB();
   start_tx_dma();

   /* DMA wrote rx, CPU will read it: do this after completion */
   SCB_InvalidateDCache_by_Addr((uint32_t *)rx, sizeof rx);
   ```

   For buffers in constant use, an MPU region marked non-cacheable is simpler and hard to get wrong.
4. **Match widths and increments.** Peripheral width follows the data register, memory width follows the array type. A 12-bit ADC written as words into a `uint16_t` array overruns it by a factor of two.
5. **Configure while the stream is disabled**, and wait for the enable bit to read back 0. Clear all of its status flags before enabling. On F4, a leftover flag stops the stream from starting.
6. **For continuous data, use circular mode with half and full callbacks.** The CPU owns the half that was just completed. If processing takes longer than half a buffer, it will tear, so measure that time.

## Decisions

| Situation | Choice |
|---|---|
| Fewer than about 16 bytes, rare | Poll. DMA setup and the completion interrupt cost more than the copy |
| Variable-length UART receive | Circular DMA plus the idle-line interrupt |
| Processing time varies a lot | Double buffer or a queue of blocks, not one circular buffer |
| SRAM-to-SRAM copy | `memcpy` unless the CPU has other work; on many parts DMA is no faster |

## Pitfalls

- **Stack buffers.** A local array passed to a non-blocking start is reused before the transfer ends. The corruption lands in some unrelated function.
- **"It works when I single-step."** Halting gives the DMA time to finish and hides both missing completion checks and missing `DSB`.
- **On ESP32, a non-DMA-capable or unaligned buffer is silently copied** by several drivers, or rejected with `ESP_ERR_INVALID_ARG`. Allocate with `heap_caps_malloc(n, MALLOC_CAP_DMA)`.
- **The transfer-complete interrupt means the last write to the peripheral**, not the last bit on the wire. Releasing a chip select or an RS-485 driver at that point truncates the final byte.
- **Ignoring the error interrupt.** A bus error disables the stream, and the application merely sees data stop.

## Verify

- Fill the receive buffer with `0xA5` before the transfer. Remaining `0xA5` shows exactly how much arrived.
- Put known words directly before and after the buffer, and assert on them after an hour of traffic.
- Run once with the D-cache enabled and once disabled. Different results mean a coherency bug, not a peripheral fault.
- Compare the bus on a logic analyser with memory contents. Emulators generally model neither caches nor the bus matrix, so a pass there proves only the arithmetic.

## References

- [ST AN4839: L1 cache on STM32F7 and STM32H7](https://www.st.com/resource/en/application_note/an4839-level-1-cache-on-stm32f7-series-and-stm32h7-series-stmicroelectronics.pdf)
- [ST: DMA is not working on STM32H7 devices](https://community.st.com/t5/stm32-mcus/dma-is-not-working-on-stm32h7-devices/ta-p/49498)
