---
name: build-robust-uart-protocols
description: Design framed, checksummed, resynchronising serial protocols and lossless UART reception on microcontrollers. Use when bytes go missing at 115200 or above, reception stops permanently after noise on STM32, frames merge or split, RS-485 loses the last byte, or a cable unplug wedges the parser. Not for multi-node automotive buses; see implement-can-bus-communication.
license: MIT
metadata:
  subcategory: peripherals
  technologies: uart, rs-485, c, stm32, esp32
  stage: design
  level: mid
  environment: microcontroller firmware
  tools: logic analyzer, serial terminal, python
  outputs: frame format, receive driver, parser with fault tests
  related: configure-dma-transfers, design-binary-wire-protocols, implement-can-bus-communication, unit-test-firmware-on-host
  version: '1.0'
  provenance: original
---

# Build robust UART protocols

End state: after any corruption, disconnect or mid-stream start, the receiver is back in sync by the next frame boundary, and no byte is lost at the maximum rate with the CPU loaded.

## Workflow

1. **Receive without per-byte deadlines.** At 921600 baud a byte lands every 10.9 us, and one long critical section overruns the hardware. Use circular DMA plus the idle-line event on STM32:

   ```c
   HAL_UARTEx_ReceiveToIdle_DMA(&huart2, rx, sizeof rx);   /* DMA channel in circular mode */

   void HAL_UARTEx_RxEventCallback(UART_HandleTypeDef *h, uint16_t pos)
   {
       /* fires on half, full and idle; pos is the write index, not a count of new bytes */
       ring_publish(pos);
   }
   ```

   On ESP-IDF, install the driver with a ring buffer and an event queue, and handle `UART_FIFO_OVF` and `UART_BUFFER_FULL` as real events.
2. **Recover from line errors.** The HAL aborts reception on overrun, and in DMA mode on framing or noise errors too, and then stays silent. Restart reception in `HAL_UART_ErrorCallback`. This is the usual cause of "it stops until reboot".
3. **Frame with COBS** and a `0x00` delimiter. The delimiter cannot occur in the payload, so resynchronising means "skip to the next zero". The cost is one byte per 254, plus the delimiter. SLIP escaping can double the frame in the worst case, and length-prefixed formats lose sync when the length itself is corrupted.
4. **Check with CRC-16 up to a few hundred bytes, CRC-32 beyond that.** Name the variant completely: polynomial, initial value, reflection, final XOR. "CRC-16-CCITT" alone describes at least three incompatible ones. Put the check value of `"123456789"` in a unit test on both sides.
5. **Order the fields for the parser:** version, type, sequence number, payload, CRC. Reject by length bound first, then CRC, then version. Serialise fields explicitly; do not send a packed struct between different compilers.
6. **Add a session layer only if needed:** acknowledgement with sequence number, a timeout of several frame times, a retry cap, and a duplicate check, because a lost ACK makes the sender repeat a command that was already executed.

## Decisions

| Link | Setting |
|---|---|
| Above 230400 baud, or a bursty peer | RTS/CTS; software cannot throttle a peer fast enough |
| Different clock sources | keep total mismatch under about 2%; crystal on one side if the other is an RC oscillator |
| Over 1 m, or motors nearby | RS-485 or RS-422, terminated at both ends only |
| Humans also use the port | separate console UART, or a frame type that carries text |

## Pitfalls

- **RS-485 driver released too early.** TXE or "DMA complete" means the shift register is still sending. Wait for the TC flag, or use the hardware driver-enable pin.
- **Floating receive line.** With the cable unplugged, RX picks up noise and produces endless framing errors at interrupt priority. Enable the pull-up.
- **Parity as integrity check.** It misses any even number of bit errors and buys little once a CRC exists.
- **A parser that blocks waiting for "the rest of the frame"** hangs when it never comes. Feed bytes into a state machine and time out on inter-byte gaps.
- **USB-serial adapters batch data** (FTDI has a 16 ms latency timer by default), so a PC-side gap timeout of 5 ms misfires.

## Verify

- Host-side fuzz test: random bytes, truncated frames, flipped bits, two frames joined. The next valid frame must always parse, and nothing may be read out of bounds.
- On hardware, send ten million numbered bytes in both directions while flash erases and the radio run. Expect zero gaps and zero overrun counts.
- Pull and reinsert the connector during traffic, 50 times.
- Measure one bit time on both ends. A host test cannot reveal baud mismatch or overrun.

## References

- [COBS specification, IETF draft](https://datatracker.ietf.org/doc/html/draft-ietf-pppext-cobs-00)
- [CRC RevEng catalogue of parametrised CRC algorithms](https://reveng.sourceforge.io/crc-catalogue/all.htm)
- [ESP-IDF UART driver](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/uart.html)
