---
name: control-hardware-from-raspberry-pi
description: Drive GPIO, PWM, I2C, SPI and serial devices from Linux on Raspberry Pi with interfaces that work across Pi models and survive reboots. Use when RPi.GPIO raises "Cannot determine SOC peripheral base address" on a Pi 5, gpiochip4 is missing, sysfs GPIO is gone, servos jitter, or serial output is garbled. Not for hard real-time control on a microcontroller; see generate-precise-timing-with-timers.
license: MIT
metadata:
  subcategory: platforms
  technologies: raspberry pi, linux, python, libgpiod
  stage: implement
  level: junior
  environment: raspberry pi os
  tools: gpiodetect, pinctrl, i2cdetect, systemd
  outputs: gpio control service, device tree configuration, wiring limits
  related: debug-i2c-bus-problems, drive-spi-devices, generate-precise-timing-with-timers, write-linux-kernel-modules
  version: '1.0'
  provenance: original
---

# Control hardware from a Raspberry Pi

End state: a supervised service that finds its pins by name rather than by chip number, leaves outputs in a safe state, and offloads anything timing-critical.

## Discover

- `cat /proc/device-tree/model`, `uname -r` and `gpiodetect`. On a Pi 5 the header hangs off the RP1 chip, so libraries that poke BCM registers (`RPi.GPIO`, `pigpio`) cannot work.
- `gpiodetect --version`. libgpiod v1 and v2 have incompatible command-line options and Python APIs.
- `pinctrl get 17` shows the live mux, pull and level of a pin, whichever driver owns it. It replaces `raspi-gpio`.

## Workflow

1. **Choose the library.** `gpiozero` for ordinary devices; `gpiod` (v2) for edges, bias and bulk lines. `rpi-lgpio` is a drop-in when you must keep `RPi.GPIO` code, but uninstall the original package because both provide the same module name.
2. **Find the chip by label.** The Pi 5 header was `gpiochip4` on early kernels and is `gpiochip0` on later ones, so a hard-coded number breaks on an update.

   ```python
   import glob
   import gpiod
   from gpiod.line import Direction, Value

   def header_chip():
       for path in sorted(glob.glob("/dev/gpiochip*")):
           with gpiod.Chip(path) as chip:
               if chip.get_info().label in ("pinctrl-rp1", "pinctrl-bcm2711", "pinctrl-bcm2835"):
                   return path
       raise RuntimeError("header GPIO chip not found")

   settings = gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE)
   with gpiod.request_lines(header_chip(), consumer="relay", config={17: settings}) as req:
       req.set_value(17, Value.ACTIVE)
   ```

3. **Enable buses in configuration**, in `/boot/firmware/config.txt` since Bookworm (previously `/boot/config.txt`): `dtparam=i2c_arm=on`, `dtparam=spi=on`. In scripts, `raspi-config nonint do_i2c 0` *enables* it, because 0 means yes.
4. **Use hardware PWM for servos and motors** through `dtoverlay=pwm-2chan` and `/sys/class/pwm`. Software PWM from Python jitters with every scheduler delay. On models before the Pi 5, analogue audio uses the same PWM block.
5. **Run it under systemd** as a non-root user in the `gpio`, `i2c` and `spi` groups, with `Restart=on-failure`, and drive outputs to safe levels in `ExecStopPost`.

## Pitfalls

- **Pins are 3.3 V and not 5 V tolerant.** An HC-SR04 echo line or a 5 V I2C pull-up damages the input slowly, so "it worked for a week" is no evidence.
- **Boot-time glitches.** Before your service starts, GPIO0-8 default to pull-up and the rest of the header to pull-down. An active-low relay on a pulled-down pin fires at every boot. Set the state in firmware with `gpio=17=op,dh` in `config.txt`, or fit an external resistor.
- **Released lines keep their last value** on Raspberry Pi kernels, unlike upstream Linux, unless `dtparam=strict_gpiod` is set. A crashed script leaves the heater on.
- **The mini UART on Pi 3 and 4 is clocked from the core**, so its baud rate moves with frequency scaling. Use `dtoverlay=disable-bt` to give the header the PL011.
- **SD cards die from logging.** Send telemetry off the device, or mount a write-back filesystem in RAM.

## Decisions

If a missed deadline of 10 ms matters, give that loop to an RP2040 or similar over USB or UART and let Linux send set-points. PREEMPT_RT narrows latency but does not make Python deterministic.

## Verify

- Reboot with the load disconnected and a scope on the output. Record the level from power-on until the service takes over.
- `kill -9` the process and confirm that the actuator reaches its safe state.
- Run `stress-ng --cpu 4` while measuring PWM pulse width on the pin.
- Test on each Pi model you support. Mock pin factories check logic and nothing electrical.

## References

- [Raspberry Pi config.txt GPIO options](https://www.raspberrypi.com/documentation/computers/config_txt.html)
- [libgpiod documentation](https://libgpiod.readthedocs.io/)
- [gpiozero documentation](https://gpiozero.readthedocs.io/en/stable/)
