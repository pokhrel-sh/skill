---
name: build-hardware-in-the-loop-rigs
description: Build automated test rigs that flash real boards, stimulate inputs, cut power and report results to CI. Use when firmware passes in simulation and fails on devices, releases depend on manual bench testing, hardware tests are flaky because serial ports swap, or several teams share a few boards. Not for logic that can run without hardware; see unit-test-firmware-on-host.
license: MIT
metadata:
  subcategory: testing
  technologies: labgrid, pytest, zephyr twister, esp-idf, python
  stage: test
  level: senior
  environment: test lab and ci
  tools: labgrid, pytest, west twister, uhubctl
  outputs: test rig, hardware map, ci job, flake report
  related: unit-test-firmware-on-host, debug-firmware-with-jtag-swd, use-logic-analyzers-and-oscilloscopes, implement-safe-firmware-updates
  version: '1.0'
  provenance: original
---

# Build hardware-in-the-loop rigs

End state: a pull request is flashed onto real boards without human help, a wedged board recovers by itself, and a failure says whether product or rig is at fault.

## Workflow

1. **Start with power control**, before any test. A board that cannot be power-cycled remotely will hang the rig the first weekend. Use a relay or a USB hub with real per-port switching (`uhubctl` lists which ones have it). Switch the *board's* supply, and make sure that the serial adapter does not keep it alive through its I/O pins.
2. **Name devices by stable identity.** `/dev/ttyUSB0` changes with enumeration order. Use `/dev/serial/by-id/`, or by-path when adapters share a serial number, and select probes by serial number.
3. **Choose the framework by what the firmware uses:**

   | Situation | Tool |
   |---|---|
   | Zephyr | Twister with a hardware map |
   | ESP-IDF | `pytest-embedded` |
   | Mixed boards, shared lab, remote access | labgrid, with a coordinator and place locking |
   | One board, one team | plain pytest fixtures around the flasher and `pyserial` |

   For Zephyr:

   ```bash
   west twister --generate-hardware-map map.yml
   west twister --device-testing --hardware-map map.yml -T tests/ --integration
   ```

   Declare the wiring as a `fixture` in the map, so that tests needing a loopback or a sensor run only where one is fitted.
4. **Give each test a known start:** power-cycle, flash, wait for a boot banner that contains the build ID, then test. Checking the ID catches the case in which flashing failed silently and the old image passed.
5. **Stimulate through the real interface**: a DAC or digital potentiometer for sensors, a second MCU as a bus peer, a relay for buttons, a programmable supply for brownout ramps. Isolate rig grounds from high-current loads.
6. **Lock boards per job** and release them on timeout. Two CI jobs that share a probe produce failures nobody can explain.
7. **Self-test the rig nightly** with a golden image on each station. If the golden image fails, disable the station and mark it as a rig problem.

## Decisions

- *Per pull request:* smoke test under ten minutes on one board per MCU family.
- *Nightly:* complete peripheral suite, power-cut loop, sleep-current limit.
- *Before release:* update from the oldest fielded version, soak for a few days, temperature chamber.
- *Untrusted forks:* never run them on the rig without approval. The job has physical access to your lab network.

## Pitfalls

- **Automatic retries hide real races.** Record the first-attempt pass rate per test, and quarantine by policy, not by rerunning until green.
- **Fixed sleeps after reset.** Wait for the prompt with a deadline; boards differ by hundreds of milliseconds.
- **Flash wear.** Fifty CI runs a day reach a 10,000-cycle endurance in under seven months. Log cycles per board and treat boards as consumables.
- **Cable and connector fatigue** appears as rising flakiness on one station. Compare stations before debugging firmware.
- **An opened serial port can reset the board** through DTR and RTS on many dev kits, in the middle of the test.

## Verify

- Seed three defects: a wrong pin, a missed interrupt, a boot loop. The rig must fail each with a readable message.
- Unplug a board during a run. The job should end as "rig error" within its timeout, and the next job should go elsewhere.
- Run the same commit 100 times. Set the flake budget from the result and publish it.
- State what the rig does not cover, such as RF environment, production tolerances and enclosure heat.

## References

- [labgrid getting started](https://labgrid.readthedocs.io/en/latest/getting_started.html)
- [Zephyr Twister, running tests on hardware](https://docs.zephyrproject.org/latest/develop/twister/index.html)
- [pytest-embedded](https://docs.espressif.com/projects/pytest-embedded/en/latest/)
