---
name: build-lorawan-devices
description: Design and debug LoRaWAN end devices covering join, airtime budget, data rates, downlinks and persistence. Use when OTAA joins work once and then fail with "DevNonce has already been used", when uplinks vanish on US915, payloads are rejected as too long, downlinks never arrive, or a report interval must be checked against duty-cycle rules. Not for battery sizing; see estimate-battery-life.
license: MIT
metadata:
  subcategory: connectivity
  technologies: lorawan, lora, zephyr, c
  stage: implement
  level: senior
  environment: battery-powered device firmware
  tools: python, gateway or network server console, spectrum analyzer
  outputs: airtime budget, join and persistence logic, payload format
  related: estimate-battery-life, reduce-embedded-power-consumption, provision-iot-devices-securely, design-binary-wire-protocols
  version: '1.0'
  provenance: original
---

# Build LoRaWAN devices

End state: the node joins after any reset, stays within its regional and network limits at the slowest data rate, and loses nothing important when packets drop.

## Discover

- Region, LoRaWAN version registered on the server, and class. A device compiled for 1.0.3 but registered as 1.0.4 fails in ways that look like radio faults.
- Which stack. Semtech archived LoRaMac-node on 2 November 2026 and points new designs to its Unified Software Platform, which contains LoRa Basics Modem. In Zephyr 4.5, LoRaMac-node is still the default backend; the native one is Class A and covers fewer regions.

## Workflow

1. **Compute airtime before choosing an interval**, at the *worst* spreading factor:

   ```bash
   python3 scripts/lora_airtime.py --payload 12 --sf 7 12 --bw 125
   ```

   Payload means application bytes; the helper adds 13 bytes of LoRaWAN overhead. It also prints the uplinks per day allowed by a 1% duty cycle and by a 30 s daily allowance. The latter is the Fair Use limit on The Things Stack Sandbox, together with 10 downlinks a day.
2. **Persist the DevNonce.** From LoRaWAN 1.0.4 it is a counter that must never repeat, and servers reject old values. Write the next value to flash *before* sending the join request, so that a brownout in mid-join cannot reuse it. Zephyr handles this with `CONFIG_LORAWAN_NVM_SETTINGS=y`; the sample without it joins only once.
3. **Keep the session across resets** too: keys, both frame counters and the DevAddr. Rejoining on every wake wastes energy, consumes nonces and counts against duty cycle.
4. **On US915/AU915, restrict channels to the gateway's sub-band.** An 8-channel gateway hears one eighth of the 64. For The Things Network that is sub-band 2: channels 8-15 plus 65. Without the mask, most join attempts go unheard and the device appears to have poor range.
5. **Fit the payload to the slowest rate.** US915 DR0 allows 11 bytes and EU868 DR0 allows 51, and pending MAC commands shrink that further. Ask the stack for the current maximum (`lorawan_get_payload_sizes()` in Zephyr) before every send. Pack binary, never JSON.
6. **Enable ADR only for stationary devices.** A moving node gets a fast rate near the gateway and loses it a street later. For those, choose the data rate yourself.
7. **Use unconfirmed uplinks by default.** Each confirmation takes a downlink slot, during which a half-duplex gateway hears nobody. Repeat important values inside later messages instead.

## Pitfalls

- **Receive windows need an accurate clock.** RX1 opens 1 s after an ordinary uplink by default, but The Things Network uses 5 s and signals this in the join accept. A sleep oscillator with 1% error misses the window; raise the system's maximum receive error or use a crystal.
- **Joined does not mean heard.** Class A devices can receive only after transmitting, so a configuration downlink waits for the next uplink.
- **All devices on one mains supply** rejoin together after an outage and collide. Add a random delay of minutes.
- **ABP with counters reset to zero** makes the server drop everything silently until the old count is passed.
- **Zephyr 4.5's native backend** ignores data-rate and ADR settings made before `lorawan_start()`.

## Verify

- Reset the node 20 times in succession. Every join must succeed, with strictly increasing DevNonce in the server log.
- Force SF12 (or DR0) and confirm that the longest real payload is accepted and the interval still satisfies the limits.
- Walk the coverage edge logging RSSI and SNR per uplink, and compare received with sent frame counters.
- Test downlinks after an hour of sleep at the lowest temperature, where clock drift is largest.
- A bench link at 2 m saturates the receiver and says nothing about range; a conducted test with attenuators does.

Regional limits are set by regulators such as ETSI in Europe and the FCC in the US, and the product needs an accredited radio test before sale.

## References

- [LoRaWAN L2 1.0.4 specification](https://resources.lora-alliance.org/technical-specifications/ts001-1-0-4-lorawan-l2-1-0-4-specification)
- [The Things Network: duty cycle and fair use](https://www.thethingsnetwork.org/docs/lorawan/duty-cycle/)
- [LoRaMac-node repository and archive notice](https://github.com/Lora-net/LoRaMac-node)
