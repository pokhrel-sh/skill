---
name: configure-stm32-clocks-and-peripherals
description: Configure STM32 clock trees, pins and peripherals with CubeMX, HAL or LL so frequencies, baud rates and timers are what you intended. Use when UART prints garbage, a timer runs at twice or half the expected rate, HAL_Delay hangs, SystemClock_Config ends in Error_Handler, or CubeMX regeneration deleted code. Not for a board that has never been powered; see bring-up-custom-mcu-board.
license: MIT
metadata:
  subcategory: platforms
  technologies: stm32, stm32cube, c
  stage: implement
  level: mid
  environment: stm32 firmware
  tools: stm32cubemx, arm-none-eabi-gcc, oscilloscope
  outputs: clock configuration, peripheral init code, measured frequencies
  related: bring-up-custom-mcu-board, generate-precise-timing-with-timers, configure-dma-transfers, build-robust-uart-protocols
  version: '1.0'
  provenance: original
---

# Configure STM32 clocks and peripherals

End state: every bus and kernel clock is derived from one documented source, confirmed on a pin, and survives the next CubeMX regeneration.

## Discover

- Check whether the `.ioc` is committed and still matches the code. If someone edited generated files outside `USER CODE` blocks, regenerating will silently revert them, so diff first.
- Read the crystal frequency off the board, then grep `HSE_VALUE`. The HAL default for many families is 25 MHz or 8 MHz and it is only a number used in arithmetic; nothing checks it against the hardware.
- Look up whether the family has *independent kernel clocks* (L4, G0, G4, H7, U5) or derives them from PCLK (F1, F4). The baud-rate formula differs.

## Workflow

1. **Pick SYSCLK from the constraints**, usually USB at 48 MHz, CAN bit timing and the ADC maximum, and only then speed. The top frequency often cannot also produce an exact 48 MHz.
2. **Order the switch correctly.** Going faster: raise the voltage scale, wait for its ready flag, raise flash latency, read the latency back, then switch SYSCLK. Going slower is the reverse. The wrong order gives faults that move around when you add a `printf`.
3. **Compute timer clocks with the APB rule:** when an APB prescaler is anything other than 1, its timers run at 2 x PCLK. This explains nearly every factor-of-two timer error on F1/F4.
4. **Enable the peripheral clock, then touch the peripheral.** The HAL macros read the RCC register back to insert the needed delay. Hand-written code must do the same, because the first register write after an enable can be lost.
5. **Initialise DMA before the peripherals that use it.** Check that `MX_DMA_Init()` precedes `MX_USARTx_UART_Init()` in `main.c`. Some CubeMX versions have generated the reverse, and DMA then does nothing without reporting an error. Set the order in Project Manager > Advanced Settings.
6. **With FreeRTOS, move the HAL time base to a basic timer** (SYS > Timebase Source). The kernel takes SysTick, and `HAL_Delay` called from a context that masks it never returns.
7. **Expose the result:**

   ```c
   /* STM32F4: PA8 outputs PLL/4. Measure it, then compare with HAL_RCC_GetSysClockFreq()/4. */
   HAL_RCC_MCOConfig(RCC_MCO1, RCC_MCO1SOURCE_PLLCLK, RCC_MCODIV_4);
   ```

## Decisions

| Need | Use |
|---|---|
| Nucleo board, clock from the on-board ST-LINK | `RCC_HSE_BYPASS`, not `RCC_HSE_ON`; there is no crystal to start |
| UART only, wide temperature range | HSE. HSI drift plus the other side's error can exceed the roughly 2-3% total a UART tolerates |
| USB device without a crystal | HSI48 with the clock recovery system synced to USB SOF, on families that have it |
| Tight interrupt handlers | LL or registers for that path; keep HAL for initialisation |

## Pitfalls

- **`HAL_RCC_GetSysClockFreq()` agreeing with your plan proves nothing.** It computes from `HSE_VALUE`, so a wrong constant yields a confident wrong answer.
- **`SystemClock_Config` runs again after Stop mode.** The part wakes on HSI or MSI, and every UART is off-frequency until you restore the PLL.
- **GPIO alternate-function numbers are per pin, per package.** Copying an AF number from another pin of the same peripheral compiles and stays silent.
- **HAL handles are not re-entrant.** `HAL_BUSY` from two tasks sharing one handle looks like a hardware fault.

## Verify

- Scope the MCO pin and one timer output, and record both against the computed values.
- Send a stream of `0x55` and measure a bit width. At 115200 baud it should be 8.68 us.
- Regenerate from the `.ioc` in a clean checkout. `git diff` should be empty.
- Repeat the measurement after a Stop-mode wake, on real silicon; Renode and QEMU do not model PLL lock or flash wait states.

## References

- [STM32CubeF4 HAL and LL source](https://github.com/STMicroelectronics/STM32CubeF4)
- [ST RM0090: STM32F4 reference manual, RCC chapter](https://www.st.com/resource/en/reference_manual/rm0090-stm32f405415-stm32f407417-stm32f427437-and-stm32f429439-advanced-armbased-32bit-mcus-stmicroelectronics.pdf)
