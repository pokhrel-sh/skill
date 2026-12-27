---
name: implement-can-bus-communication
description: Bring up classic CAN or CAN FD nodes with correct bit timing, termination, filters, error handling and signal packing. Use when a node goes bus-off, a single node retransmits forever, nothing is received on STM32 although the bus is busy, candump shows ERRORFRAME, or adding an FD node breaks a classic network. Not for point-to-point serial links; see build-robust-uart-protocols.
license: MIT
metadata:
  subcategory: peripherals
  technologies: can, can fd, stm32, esp32, zephyr, socketcan
  stage: implement
  level: senior
  environment: microcontroller firmware
  tools: candump, cansend, oscilloscope
  outputs: bit timing table, can driver configuration, bus-off policy
  related: build-robust-uart-protocols, use-logic-analyzers-and-oscilloscopes, build-hardware-in-the-loop-rigs, design-binary-wire-protocols
  version: '1.0'
  provenance: original
---

# Implement CAN bus communication

End state: all nodes share one documented bit timing, error counters stay at zero under full load, and every node has a defined reaction to bus-off.

## Discover

- With power off, measure resistance between CANH and CANL. 60 ohm means two terminators, 120 ohm one is missing, 40 ohm there is one too many.
- Get the network's bit rate *and* sample point, plus the DBC file. Two nodes at the same bit rate with different sample points work on the bench and fail on a long harness.
- Transceiver standby or silent pin state. Loopback mode never touches the transceiver, so it passes with that pin wrong.

## Workflow

1. **Compute bit timing from the CAN kernel clock.** Pick a prescaler that gives an integer number of time quanta, 16-20 per bit if possible. Sample at 87.5% for classic CAN, as CiA recommends, unless the network specifies otherwise. For 500 kbit/s from 80 MHz: prescaler 10, 16 quanta, TSEG1 = 13, TSEG2 = 2, SJW = 2.
2. **Use a crystal.** Internal RC oscillators drift outside the tolerance of 500 kbit/s and above over temperature.
3. **Bring up with two nodes.** A lone transmitter gets no acknowledgement and retransmits forever. Its error counter stops at 128 (error-passive) and never reaches bus-off, which confuses people who expected it to.
4. **Add an independent listener:**

   ```bash
   sudo ip link set can0 up type can bitrate 500000 sample-point 0.875 restart-ms 0
   candump -e -t d can0
   ip -details -statistics link show can0
   ```

5. **Configure filters explicitly.** bxCAN on STM32 (F1, F4) receives *nothing* until at least one filter bank is active, even one that accepts everything.
6. **Decide the bus-off policy.** Recovery needs 128 occurrences of 11 recessive bits. Restarting at once in a loop lets a faulty node jam the network, so back off and give up after a limit. In Zephyr, `CONFIG_CAN_MANUAL_RECOVERY_MODE` leaves this to you.
7. **Assign identifiers by deadline.** The lowest ID wins arbitration. Keep planned bus load below about 50-60% and calculate worst-case latency for the lowest-priority message that matters.

## CAN FD differences

- Classic-only controllers treat FD frames as errors and destroy them. The original ESP32, S3 and C3 TWAI are classic only. An FD network needs every node to be FD-capable or FD-tolerant.
- Payload lengths jump: 8, 12, 16, 20, 24, 32, 48, 64. Pad and define the padding value.
- At data rates above about 1 Mbit/s, enable transmitter delay compensation. Without it the transmitter sees its own delayed bits as errors, while receivers are content.

## Pitfalls

- **ESP-IDF's legacy `driver/twai.h`** is deprecated; since 5.5 the node API (`twai_new_node_onchip`) replaces it. `enable_self_test` permits transmission without an ACK for single-node tests, and must not ship.
- **DBC byte order.** Motorola (big-endian) signals number bits differently from Intel ones. Generate pack and unpack code with `cantools generate_c_source` instead of writing shifts by hand.
- **Transmit priority inversion.** A low-priority frame in a FIFO blocks an urgent one behind it. Use ID-ordered mailboxes for mixed traffic.
- **Stubs longer than about 30 cm at 1 Mbit/s** reflect. Symptoms change with which node is unplugged.
- **CAN has no sender authentication.** Any node can send any ID; add counters and MACs where commands affect safety.

## Verify

- Run at full planned load for an hour. Both error counters read 0 on every node; "no frames lost" alone hides retransmissions.
- Short CANH to CANL for one second, then release. Each node must recover according to its policy.
- On a scope, check the differential signal at the two ends: at least 1.5 V dominant, and settled well before the sample point.
- `vcan` on Linux tests packing and message logic. It has no arbitration, timing or error frames.

## References

- [Linux SocketCAN documentation](https://docs.kernel.org/networking/can.html)
- [Zephyr CAN controller API](https://docs.zephyrproject.org/latest/hardware/peripherals/can/controller.html)
- [ESP-IDF TWAI driver](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/twai.html)
- [TI SLOA101: introduction to CAN](https://www.ti.com/lit/an/sloa101b/sloa101b.pdf)
