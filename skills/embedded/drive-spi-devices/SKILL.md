---
name: drive-spi-devices
description: Bring up SPI displays, flash, ADCs and radios with the right mode, chip-select timing, clock speed and bus sharing. Use when JEDEC ID reads 0x000000 or 0xFFFFFF, data is shifted by one bit, reads fail above a certain clock while writes work, or adding an SD card breaks another device. Not for open-drain multi-drop sensors; see debug-i2c-bus-problems.
license: MIT
metadata:
  subcategory: peripherals
  technologies: spi, stm32, esp32, zephyr, c
  stage: implement
  level: mid
  environment: microcontroller firmware
  tools: logic analyzer, oscilloscope
  outputs: spi driver, bus sharing scheme, verified clock margin
  related: configure-dma-transfers, debug-i2c-bus-problems, use-logic-analyzers-and-oscilloscopes, store-data-on-flash-with-wear-leveling
  version: '1.0'
  provenance: original
---

# Drive SPI devices

End state: a fixed identity register reads correctly 100,000 times at the shipping clock rate, with every device on the bus active.

## Workflow

1. **Derive the mode from the timing diagram**, not from a forum. Clock idle level gives CPOL. If data is sampled on the first edge after chip select, CPHA = 0; on the second, CPHA = 1. Devices that sample on the rising edge generally accept both mode 0 and mode 3.
2. **Start at 1 MHz** with software chip select and a one-register driver. Read an ID (`0x9F` on NOR flash, `WHO_AM_I` on sensors).
3. **Interpret a wrong answer:**

   | Read-back | Likely cause |
   |---|---|
   | All `0xFF` | MISO floating high: no power, chip select not reaching the part, or it is in deep power-down (send `0xAB` to NOR flash) |
   | All `0x00` | MISO shorted or not muxed; device held in reset |
   | Value shifted by one bit | wrong CPHA |
   | First byte wrong, rest right | that byte arrived during the command phase; discard it |
   | Correct slowly, wrong when fast | round-trip delay (step 5) |

4. **Hold chip select for the whole transaction**, command, address and data. STM32 hardware NSS deasserts between frames or when the peripheral is disabled, depending on family. A plain GPIO avoids that; release it only after the `BSY` flag clears, not when the last byte was written.
5. **Budget the read path.** The device drives MISO after `t_V` from the clock edge, and the controller samples half a period later. The maximum read clock is roughly `1 / (2 * (t_V + trace + input delay))`: a 12 ns `t_V` with 8 ns of the rest gives 25 MHz, even if the datasheet says 80 MHz. Writes do not have this limit, which is why displays run faster than sensors on the same bus.
6. **On ESP32, prefer the native IO_MUX pins.** Through the GPIO matrix the original chip is limited to 40 MHz, and reads to less. Set `input_delay_ns` so that the driver can compensate or refuse.

## Sharing the bus

- Pull every chip select high with a resistor. Before firmware configures the pins, a floating select lets two devices drive MISO against each other.
- Reapply mode, frequency and bit order per device, inside a lock. ESP-IDF does this with one `spi_device_handle_t` each, and Zephyr with `struct spi_dt_spec`.
- **SD cards misbehave as neighbours.** They need clocks with chip select high before initialisation, and may keep driving MISO until they receive one more byte after deselect. Send a dummy `0xFF` after raising the select, or give the card its own bus.

## Pitfalls

- **`HAL_SPI_Receive` transmits whatever was in the buffer** in full-duplex master mode. Some devices interpret it as commands. Use `HAL_SPI_TransmitReceive` with an explicit filler.
- **Data register access width on STM32F0/F3/L4/G4:** a 16-bit write to `DR` with 8-bit frames sends two frames. Cast to `*(volatile uint8_t *)&SPI1->DR`.
- **ESP32 (original): half-duplex transactions with both write and read phases do not work with DMA.** Use full duplex, or disable DMA for that device.
- **Ringing on SCK double-clocks the slave.** It looks like a mode error that comes and goes. A 22-33 ohm series resistor at the driver fixes it; lowering the frequency does not, because the edges stay as fast.

## Verify

- Loop the ID read at the target clock across the supply and temperature range. Then raise the clock by 20%; if it fails at once, there is no margin.
- Run traffic to all bus devices concurrently from their real tasks, comparing CRCs.
- Probe SCK at the slave pin with a ground spring and check for overshoot and extra crossings. An 8-channel analyser at 24 MS/s cannot judge a 20 MHz clock.
- A MOSI-MISO jumper test checks the controller but not mode, timing or select behaviour.

## References

- [ESP-IDF SPI master driver](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/spi_master.html)
- [Zephyr SPI API](https://docs.zephyrproject.org/latest/hardware/peripherals/spi.html)
