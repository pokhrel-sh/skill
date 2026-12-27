---
name: bring-up-custom-mcu-board
description: Take a newly assembled microcontroller PCB from first power to a trusted blinky, console and peripheral checklist without destroying it. Use when boards come back from assembly, the debugger says "no target connected" or "target voltage 0.0V", a rail is hot, or firmware runs on the dev kit but not the custom board. Not for clock tree setup on a board that already runs; see configure-stm32-clocks-and-peripherals.
license: MIT
metadata:
  subcategory: platforms
  technologies: arm cortex-m, stm32, zephyr, c
  stage: test
  level: senior
  environment: electronics bench
  tools: bench supply, multimeter, oscilloscope, swd probe, openocd
  outputs: bring-up log, board definition, rework list
  related: configure-stm32-clocks-and-peripherals, debug-firmware-with-jtag-swd, use-logic-analyzers-and-oscilloscopes, build-zephyr-applications
  version: '1.0'
  provenance: original
---

# Bring up a custom MCU board

End state: each power rail, the debug link, the clock source and every peripheral has a recorded pass or a rework note, and the evidence came from the board, not from the schematic.

## Discover

- Get the schematic PDF, the assembly variant (which parts are DNP), and the silicon errata sheet. Errata are per die revision, so read `DBGMCU_IDCODE` before trusting any workaround.
- List the straps: BOOT pins, reset pull-up, regulator enables, level-shifter OE. Straps cause more dead boards than bad silicon.
- Keep two or three boards. A fault on one is assembly; the same fault on all of them is design.

## Workflow

1. **Unpowered:** measure resistance from every rail to ground on two boards and compare. A low reading that differs between boards is a solder bridge. A low reading on both may just be the core supply of a large MCU.
2. **First power** through a bench supply with the limit just above the expected idle current; start at 50-100 mA for a small MCU board. If it hits the limit, look with a thermal camera or isopropyl alcohol film rather than raising the limit.
3. **Rails:** check voltage, then ripple and ramp on a scope with a ground spring. Check the core-regulator pin (`VCAP` on STM32F4/F7/H7) as well: a missing or wrong capacitor there gives random lockups that look like firmware bugs.
4. **Debug link before firmware.** Read the ID with the core held in reset, so nothing in flash can interfere.

   ```bash
   STM32_Programmer_CLI -c port=SWD mode=UR freq=1000
   openocd -f interface/stlink.cfg -f target/stm32f4x.cfg -c "init; reset halt; mdw 0xE0042000; shutdown"
   ```

5. **Blink from the internal oscillator** with no RTOS, no HAL clock config and no external crystal. This separates "the MCU runs" from "the clock tree works".
6. **External clock:** route HSE to the MCO pin and measure there. Probing the crystal pins adds enough capacitance to stop a marginal oscillator, or to start one that fails unprobed.
7. **Console, then one peripheral at a time**, reading a fixed identity register (WHO_AM_I, JEDEC ID) from each before writing a driver.
8. **Write the board definition last**, from verified facts. For Zephyr (hardware model v2, 3.7+) that is an out-of-tree `boards/VENDOR/BOARD/` with `board.yml`; since 4.4 a new board entry must also set `full_name`.

## Decisions

- *Probe reports 0 V:* `VTref` is not wired to the target rail. Most probes sense it and do not supply it.
- *Probe sees the target only sometimes:* drop SWD to 100 kHz-1 MHz. If that fixes it, suspect the ground return or series resistors before the MCU.
- *Works on USB, fails on battery:* scope the rail at the moment the radio or motor starts.

## Pitfalls

- **Phantom powering.** A UART adapter or debugger driving an I/O pin feeds an unpowered MCU through its protection diodes. The board then "runs" with its regulator off, and resets look random.
- **STM32H7 supply configuration.** Calling `HAL_PWREx_ConfigSupply` with a mode that does not match the LDO/SMPS wiring can leave the part unreachable by SWD until it is power-cycled with `BOOT0` high.
- **Firmware that reuses SWDIO/SWCLK or sleeps at once** locks out a normal attach. Leave a 2 s startup delay in prototype builds and keep NRST on the debug header.
- **Reworking before recording.** Photograph and note the unmodified measurement, or the next respin repeats the defect.

## Verify

- Ten cold power cycles, with the rail allowed to fall to 0 V between them, all reach the console. Reset-button cycles do not test the power ramp.
- Bring-up passes at the minimum and maximum input voltage, not only nominal.
- MCO frequency agrees with the configured divider within the crystal's ppm tolerance.
- Simulation or a dev kit shows none of this: rail sequencing, strap levels and oscillator margin exist only on the assembled board.

## References

- [Zephyr board porting guide](https://docs.zephyrproject.org/latest/hardware/porting/board_porting.html)
- [OpenOCD reset configuration](https://openocd.org/doc/html/Reset-Configuration.html)
