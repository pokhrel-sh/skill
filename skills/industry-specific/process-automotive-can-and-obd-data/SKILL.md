---
name: process-automotive-can-and-obd-data
description: Capture and decode vehicle CAN traffic and OBD-II diagnostics into correct physical signals without disturbing the vehicle. Use when decoded speed or torque looks random, a DBC gives wrong values, OBD requests return nothing on a newer car, multi-frame responses are cut off, or a logger triggers warning lights. Not for writing node firmware; see implement-can-bus-communication.
license: MIT
metadata:
  subcategory: aerospace-automotive
  technologies: python, can, obd-ii, dbc
  stage: implement
  level: mid
  environment: vehicle data logging
  tools: can-utils, python-can, cantools
  outputs: raw capture, decoded signal dataset, polling schedule
  related: implement-can-bus-communication, build-autosar-components, debug-heisenbugs-and-intermittent-failures, build-predictive-maintenance, minimize-and-classify-personal-data
  version: '1.0'
  provenance: original
---

# Process automotive CAN and OBD data

End state: raw frames are archived with timestamps, each decoded signal is checked against something physical, and logging cannot put frames on the bus.

## Workflow

1. **Connect listen-only first.** A node at the wrong bit rate in normal mode emits error frames, which can disturb the bus and set fault codes.

   ```bash
   sudo ip link set can0 down
   sudo ip link set can0 type can bitrate 500000 listen-only on
   sudo ip link set can0 up
   candump -L can0 > drive.log
   ip -details -statistics link show can0
   ```

   No frames and a rising error count means a wrong bit rate; try 250000. With python-can 4.7 or later, `can.Bus(..., listen_only=True)` makes `send()` raise `CanOperationError`. On `socketcan`, set the mode on the interface as above.
2. **Keep the raw log.** Signal definitions change, and undecoded frames are the only way back.
3. **Decode with a database file** and list the IDs it does not know:

   ```bash
   cantools decode vehicle.dbc < drive.log | head
   ```

4. **Validate each signal physically.** Compare speed with GPS, engine speed with OBD PID `0C`, and steering angle at both locks. A plausible range is not proof.
5. **Poll OBD separately from passive logging.** This needs transmit permission. Send functional requests to `0x7DF`; engine controllers answer at `0x7E8` and up on 11-bit systems. Ask for supported PIDs (`01 00`, `01 20` and so on) before requesting any.
6. **Reassemble ISO-TP.** Replies beyond 7 bytes, such as the VIN (`09 02`), begin with a first frame and wait for your flow-control frame. If you do not send it, you see one frame and then nothing.

## Decoding traps

- **Byte order.** Motorola (big-endian) signals number the start bit differently from Intel ones, and tools disagree on conventions. A value that jumps by 256 at intervals has swapped bytes.
- **Multiplexed messages** carry different signals under one ID, chosen by a selector. Ignoring it interleaves unrelated values.
- **Sentinels:** all ones usually means "not available" (`0xFF` or `0xFFFF` in SAE J1939). Unfiltered, it becomes 655.35 in averages.
- PID `0C` engine speed is `(256*A + B) / 4`. A reading four times too high means the division was forgotten.

## Decisions

- **OBD or native CAN:** OBD is portable but slow, a few to some tens of values per second in total. Use broadcast CAN for anything dynamic.
- **Gateway:** many newer vehicles filter the diagnostic connector, so no broadcast traffic appears there. That is by design, not a wiring fault. Get data from the manufacturer or a documented tap, not by defeating the gateway.
- **Newer protocols:** California's OBD rules (13 CCR 1968.2) move vehicles to SAE J1979-2, OBD over UDS, with 2027 as the broad transition year. Classic service `01` requests may go unanswered; use a library that supports both. SAE documents are paywalled.

## Pitfalls

- Negative response `0x78` means "still working", not failure. Extend the timeout and wait for the real reply.
- Cheap ELM327 clones drop frames and invent support for commands. Do not judge data quality with one.
- Never send control or diagnostic-write frames to a moving vehicle or to one you lack permission to test.
- VIN with location and time is personal data in the EU. Pseudonymise before sharing.

## Verify

- Compare the interface's receive counter with lines in the log; missing frames invalidate rate calculations.
- Replay the log on a virtual interface with `canplayer` and obtain identical decoded output.
- Cross-plot wheel speed and GPS speed: a straight line through the origin is expected.
- Check each message's observed cycle time against its nominal period.

## References

- [Linux SocketCAN documentation](https://docs.kernel.org/networking/can.html)
- [python-can bus API, listen-only mode](https://python-can.readthedocs.io/en/stable/bus.html)
- [cantools documentation](https://cantools.readthedocs.io/en/latest/)
- [California Air Resources Board J1979-2 guidance](https://ww2.arb.ca.gov/sae-j1979-2-guidance)
