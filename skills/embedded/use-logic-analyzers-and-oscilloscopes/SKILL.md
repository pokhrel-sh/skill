---
name: use-logic-analyzers-and-oscilloscopes
description: Choose and set up a logic analyzer or oscilloscope so that captures of embedded signals are trustworthy and answer the question. Use when a protocol decoder prints nonsense, a signal looks fine on the analyzer but the bus fails, a scope shows ringing that may be the probe, a rare glitch must be caught, or timing between firmware events needs proof. Not for I2C-specific causes; see debug-i2c-bus-problems.
license: MIT
metadata:
  subcategory: testing
  technologies: sigrok, oscilloscope, any
  stage: debug
  level: junior
  environment: electronics bench
  tools: logic analyzer, oscilloscope, sigrok-cli
  outputs: annotated captures, decoded traffic, signal measurements
  related: debug-i2c-bus-problems, drive-spi-devices, generate-precise-timing-with-timers, build-hardware-in-the-loop-rigs
  version: '1.0'
  provenance: original
---

# Use logic analyzers and oscilloscopes

End state: a saved capture that shows the fault or rules out a layer, taken with settings that could have shown it.

## Decisions

| Question | Instrument |
|---|---|
| Which bytes, in which order, how long apart? | Logic analyser |
| Are levels, edges and supply healthy? | Oscilloscope |
| Does the bus fail when the supply dips? | Both, triggered together (mixed-signal) |
| What is the sleep current? | Neither; use a power profiler |

A logic analyser has already decided what is 0 and what is 1. If the electrical layer is in doubt, start with the scope.

## Workflow

1. **Connect ground first, and close to the signal.** Use one ground lead per few channels at high speed. Missing ground is the most common reason for random data.
2. **Set the sample rate from the fastest edge spacing.** At least 4 times the clock for decoding, 10 times for measuring intervals. A 24 MS/s USB analyser is good to about 6 MHz SPI, and less with all channels on.
3. **Set the threshold to the logic family.** A fixed 1.4 V threshold works for 3.3 V and is marginal for 1.8 V.
4. **Trigger on the event, not by hand**: chip select falling, a start condition, or a spare GPIO that firmware raises when it detects the error. Keep pre-trigger memory, since the cause lies before it.
5. **Decode with explicit parameters**, and keep the raw capture:

   ```bash
   sigrok-cli -d fx2lafw --config samplerate=8m --samples 16m \
     -C D0=scl,D1=sda -o capture.sr
   sigrok-cli -i capture.sr -P i2c:scl=scl:sda=sda -A i2c
   ```

6. **On the scope, use a 10x probe, compensated on the calibration output.** A 1x setting limits bandwidth to roughly 6-10 MHz and loads the circuit with about 100 pF.
7. **Pick bandwidth from rise time:** `0.35 / t_r`. A 2 ns edge needs 175 MHz to be seen properly, whatever its clock frequency.
8. **Instrument the firmware.** Toggle a GPIO at the entry and exit of the code in question, and correlate it with the bus on another channel.

## Pitfalls

- **Ringing caused by the ground clip.** The 15 cm lead is an inductor. Use a ground spring at the tip; if the overshoot disappears, it was never on the board.
- **The scope's ground clip is mains earth.** Clipping it to a node of a circuit powered from a grounded supply or USB can short that node through the instrument. Measure across floating points with two channels and subtraction, or a differential probe. Never touch mains circuits with a standard probe.
- **Aliasing at slow time bases.** The scope lowers its sample rate when memory runs out, and a fast clock appears as a clean slow one. Read the actual sample rate on the display.
- **The probe changes the circuit.** About 10 pF on a crystal pin or a high-impedance node can start or stop the fault.
- **AC coupling hides the DC level**, and a wrong supply voltage with it. Start with DC.
- **"Decoder error" is often mode or bit order.** Try the other CPHA and check that chip select is assigned before suspecting the device.

## Verify

- Capture a known-good signal with the same settings: the scope's calibration square wave, or a UART sending `0x55`.
- Measure the same edge with a second method (counter, timer capture) when a conclusion depends on under 1% accuracy.
- For intermittent faults, use infinite persistence or mask test overnight, and record the number of acquisitions. "Not seen" is meaningful only with a count.
- Store the capture file with the issue, including sample rate, threshold and probe setting.

## References

- [sigrok-cli documentation](https://sigrok.org/wiki/Sigrok-cli)
