---
name: debug-i2c-bus-problems
description: Diagnose I2C failures from electrical level to driver level and add recovery for a stuck bus. Use when a scan finds nothing or every address, HAL_I2C returns HAL_BUSY forever, reads give 0xFF, a sensor works alone but not with others, ESP-IDF reports ESP_ERR_TIMEOUT, or the bus hangs after an MCU reset. Not for general scope technique; see use-logic-analyzers-and-oscilloscopes.
license: MIT
metadata:
  subcategory: peripherals
  technologies: i2c, stm32, esp32, linux, c
  stage: debug
  level: mid
  environment: microcontroller firmware
  tools: oscilloscope, logic analyzer, i2cdetect
  outputs: root cause, pull-up calculation, bus recovery routine
  related: use-logic-analyzers-and-oscilloscopes, drive-spi-devices, bring-up-custom-mcu-board, control-hardware-from-raspberry-pi
  version: '1.0'
  provenance: original
---

# Debug I2C bus problems

End state: the failure is assigned to one layer (idle level, edges, address, protocol, driver), fixed there, and the firmware recovers by itself from a slave holding SDA low.

## Workflow

1. **Measure idle levels first.** With no traffic, both lines must sit at the supply rail. A line at 0 V is held or unpowered; one at a middle voltage has no pull-up, or fights an unpowered device clamping it.
2. **Classify what you see:**

   | Observation | Look at |
   |---|---|
   | NACK on the address byte | 7-bit against 8-bit address, strap pins, device still in reset or boot |
   | Scan answers at *every* address | SDA stuck low, which reads as ACK everywhere |
   | Address ACKs, data is `0xFF` | register pointer never written, or a missing repeated start |
   | Fine at 100 kHz, fails at 400 kHz | rise time |
   | Fine alone, fails with others | duplicate address, or total capacitance |
   | Works until an MCU reset | slave stopped mid-byte (step 5) |

3. **Settle the address question.** Datasheets that list `0xD0`/`0xD1` include the R/W bit; the 7-bit address is `0x68`. STM32 HAL wants the shifted form (`0x68 << 1`); Arduino, Zephyr, Linux and ESP-IDF want `0x68`.
4. **Compute pull-ups from capacitance**, then check rise time on a scope between 30% and 70%. `Rmax = t_r / (0.8473 * C_bus)`. For fast mode (300 ns) and 200 pF, that is about 1.8 k, so the habitual 4.7 k is too weak. The lower bound is `(Vdd - 0.4 V) / 3 mA`, about 970 ohm at 3.3 V. Count the resistors on every breakout board, because they add in parallel.
5. **Recover a stuck bus at boot and after any timeout.** A slave interrupted while sending a 0 holds SDA until it is clocked:
   1. Switch both pins to open-drain GPIO.
   2. Pulse SCL up to nine times at about 100 kHz, stopping once SDA reads high.
   3. Drive a STOP: SDA low, SCL high, SDA high.
   4. Return the pins to the peripheral and reset it.
   5. If SDA is still low, power-cycle the slave with a load switch. Nothing else will release it.
6. **Reset the controller as well.** On STM32F1/F2/F4 the `BUSY` flag can latch from a glitch at start-up and survives re-initialisation. Toggle `SWRST` in `CR1`, and see the "BUSY" item in the errata sheet of your part.

## Decisions

- *Two devices with one fixed address:* a TCA9548A-style mux or a second controller. Bit-banging a second bus is acceptable for slow sensors.
- *Clock stretching slave* (many sensors and MCU-based slaves): check controller support and raise the timeout. ESP-IDF has `scl_wait_us` per device. The Raspberry Pi hardware controller before the Pi 5 mishandles stretching at some points; lower the clock or use the `i2c-gpio` overlay.
- *Cable longer than about 50 cm:* use a differential extender or change bus. Slowing the clock only hides the noise.

## Pitfalls

- **Internal pull-ups are 30-50 k**, which works on the bench at 100 kHz with one short wire and fails in the product. ESP-IDF's `i2c_master_probe` needs real ones, or returns a timeout rather than "not found".
- **`i2cdetect` can disturb devices.** Its default mix of quick-write and read-byte probes may corrupt some EEPROMs or lock some parts. Use `-r`, or skip it on production hardware.
- **Mixed voltage.** A 5 V pull-up on a 3.3 V bus back-feeds sensors through their protection diodes and looks like random NACKs.
- **Printing from inside a transaction** stretches it past a sensor's own timeout (SMBus parts reset at 25-35 ms).

## Verify

- Short SDA to ground during a read, then release it. Firmware must return an error within its timeout and succeed at the next poll.
- Reset the MCU 1,000 times at random moments during traffic, and count boots where the sensor fails to answer.
- Capture edges at the farthest device, at the lowest supply voltage. A logic analyser cannot show slow edges or a 0.9 V "low".
- Host mocks of the driver validate retry logic only.

## References

- [TI SLVA689: I2C pull-up resistor calculation](https://www.ti.com/lit/an/slva689/slva689.pdf)
- [ESP-IDF I2C driver](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/i2c.html)
- [Linux kernel: I2C fault codes](https://docs.kernel.org/i2c/fault-codes.html)
