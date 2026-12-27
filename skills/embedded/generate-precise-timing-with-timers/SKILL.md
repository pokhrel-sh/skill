---
name: generate-precise-timing-with-timers
description: Produce accurate PWM, pulses, periodic triggers and time measurements from hardware timers instead of software delays. Use when PWM frequency is slightly off, a duty change glitches, complementary outputs stay dead on TIM1, LEDC reports "requested frequency and duty resolution can not be achieved", or timestamps jump backwards at overflow. Not for setting the clocks that feed the timer; see configure-stm32-clocks-and-peripherals.
license: MIT
metadata:
  subcategory: peripherals
  technologies: stm32, esp32, arm cortex-m, c
  stage: implement
  level: mid
  environment: microcontroller firmware
  tools: oscilloscope, logic analyzer
  outputs: timer configuration, register calculations, jitter measurement
  related: configure-stm32-clocks-and-peripherals, write-safe-interrupt-handlers, configure-dma-transfers, use-logic-analyzers-and-oscilloscopes
  version: '1.0'
  provenance: original
---

# Generate precise timing with timers

End state: every edge that matters is created or captured by a timer channel, with software only updating set-points between periods.

## Workflow

1. **Write the arithmetic beside the code.** On STM32, `f = f_tim / ((PSC + 1) * (ARR + 1))`. Forgetting the two "+1" terms gives an error small enough to blame on the crystal: 0.1% at ARR = 999. Take `f_tim` from the clock tree, not from the core frequency.
2. **Pick PSC as small as possible** so that ARR stays large. Duty resolution is `1 / (ARR + 1)`. At 170 MHz and 20 kHz, PSC = 0 with ARR = 8499 gives about 13 bits; PSC = 169 leaves only 50 steps.
3. **On ESP32 LEDC, check that `frequency * 2^bits` does not exceed the source clock.** With an 80 MHz source, 20 kHz allows 11 bits and not 12. Use MCPWM instead for dead time, fault inputs or synchronised channels.
4. **Turn on preload** for ARR and CCR (`ARPE`, `OCxPE`). Changes then take effect at the next update event. Without it, lowering ARR below the current count makes the counter run to its maximum: one very long period, seen as an occasional glitch.
5. **Generate an update event after configuring** (`TIMx->EGR = TIM_EGR_UG`), since the prescaler is buffered until then. Clear the update flag it sets, or your first interrupt fires at once.
6. **Advanced timers (TIM1, TIM8) need `MOE`** in `BDTR` before any output moves. HAL's `HAL_TIM_PWM_Start` sets it; register-level code usually forgets.
7. **Chain hardware instead of taking interrupts:** the timer's TRGO starts the ADC, DMA moves the result, and software sees whole blocks. The sampling instant then has no jitter from interrupt load.

## Measuring time

- **Free-running counter:** use a 32-bit timer (TIM2 or TIM5 on most STM32) and subtract unsigned values. One wrap cancels itself out.
- **Cycle counter:** set `CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk`, then `DWT->CYCCNT = 0` and `DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk`. It wraps every 25 s at 168 MHz, stops in sleep, and does not exist on Cortex-M0/M0+.
- **External edges:** input capture, never a timestamp taken in an ISR. The latch happens in hardware, so latency drops out.
- **Extending 16 bits in software** has a race at overflow. Read the high part, the counter, then the high part again, and retry if it changed. Also account for a pending update flag when interrupts are masked.

## Decisions

- *One-shot pulse:* one-pulse mode, with delay in CCR and width in ARR - CCR + 1.
- *Half bridge:* complementary outputs with hardware dead time and the break input wired to the overcurrent comparator. Never create dead time in code.
- *Motor current sampling:* centre-aligned PWM, triggering the ADC at the counter peak or valley, away from switching edges.
- *Tick slower than 1 kHz with no precision need:* use an RTOS timer and save the hardware channel.

## Pitfalls

- **Debugger halt freezes code, not the PWM pin.** A stopped CPU can leave a motor phase fully on. Set the `DBG_TIMx_STOP` bits and confirm the resulting output level.
- **`esp_timer` callbacks run in a task by default** and are delayed by higher-priority work. For edges that survive flash writes, use GPTimer with `CONFIG_GPTIMER_ISR_CACHE_SAFE` and keep the callback in IRAM.
- **Averaged frequency hides jitter.** A meter showing 20.000 kHz says nothing about the worst single period.

## Verify

- Measure frequency with the scope's counter and compare it with the crystal tolerance in ppm. A constant ratio error points at a prescaler; a small one at the missing "+1".
- Use infinite persistence with the trigger on the previous edge while the rest of the firmware runs at full load.
- Sweep duty from 0 to 100% and look at both ends. Many configurations emit a one-tick spike there.
- Check dead time on the gate pins, not only the MCU pins. Simulated timers show the ideal waveform, without driver delay or load ringing.

## References

- [ST AN4013: STM32 timer overview](https://www.st.com/resource/en/application_note/an4013-introduction-to-timers-for-stm32-mcus-stmicroelectronics.pdf)
- [ESP-IDF LEDC driver](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/ledc.html)
- [ESP-IDF GPTimer driver](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/gptimer.html)
