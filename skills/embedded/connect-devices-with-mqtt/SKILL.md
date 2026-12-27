---
name: connect-devices-with-mqtt
description: Implement device-side MQTT with correct sessions, QoS, last will, reconnect behaviour and topic layout. Use when devices flap online and offline every few seconds, commands arrive twice or replay after a reboot, messages vanish while offline, a TLS connect fails only right after boot, or a broker restart triggers a reconnect storm. Not for issuing the credentials a device connects with; see provision-iot-devices-securely.
license: MIT
metadata:
  subcategory: connectivity
  technologies: mqtt, esp-idf, zephyr, c, tls
  stage: implement
  level: mid
  environment: connected device firmware
  tools: mosquitto_sub, mosquitto_pub, wireshark
  outputs: topic scheme, connection state machine, offline queue policy
  related: provision-iot-devices-securely, implement-safe-firmware-updates, propagate-timeouts-and-deadlines, debug-tls-handshake-failures
  version: '1.0'
  provenance: original
---

# Connect devices with MQTT

End state: each device has a unique identity, its online state is accurate within a known time, commands execute once, and the fleet reconnects without overwhelming the broker.

## Discover

- Broker type and its limits. AWS IoT Core, for example, has no QoS 2, rejects payloads over 128 KB, treats a keep-alive below 30 s as 30 s, and applies 1,200 s when the client asks for 0 or more than that.
- Protocol version. MQTT 3.1.1 has `clean_session`; MQTT 5 separates Clean Start from Session Expiry Interval.
- How the client ID is made. This is the first suspect for flapping.

## Workflow

1. **Use one unique client ID per device**, derived from a hardware identifier. When a second client connects with the same ID, the broker must drop the first, which reconnects and drops the second. The log shows both flapping at the retry interval.
2. **Lay out topics by device and direction**, such as `v1/DEVICE_ID/up/telemetry` and `v1/DEVICE_ID/down/cmd`. Broker ACLs can then pin each device to its own subtree. No leading slash, and no wildcards in device subscriptions beyond its own branch.
3. **Pick QoS by message:**

   | Message | QoS | Retain |
   |---|---|---|
   | Periodic telemetry | 0 | no |
   | Alarms, meter totals | 1, with an ID for deduplication | no |
   | Commands | 1, with ID and expiry | **never** |
   | Desired configuration, online status | 1 | yes |

4. **Set the last will before connecting:** `offline`, retained, on the status topic. Publish `online`, retained, after connect. On an orderly shutdown publish `offline` yourself, since a clean DISCONNECT discards the will.
5. **Choose the keep-alive from the network path.** The broker declares a device dead after 1.5 intervals. Carrier NATs may drop idle TCP mappings after a few minutes, so an interval longer than that leaves half-open connections where downlinks disappear without an error.
6. **Reconnect with full-jitter exponential backoff**: random between 0 and `min(cap, base * 2^n)`, with a cap of minutes. Reset the counter only after the link has been stable for a while, not on CONNACK.
7. **Bound the offline queue.** Decide what is dropped first. In ESP-MQTT, `esp_mqtt_client_enqueue()` stores to the outbox without blocking, and `outbox.limit` bounds it; without a limit, a long outage ends in heap exhaustion.

## Pitfalls

- **QoS 1 duplicates are normal.** The DUP flag is not a deduplication tool; compare your own command ID, stored across reboots.
- **A retained command executes at every reconnect**, forever. Clear it by publishing an empty retained payload.
- **Persistent sessions need a stable subscription set.** Old filters survive on the broker after a firmware update stops using them. Unsubscribe explicitly.
- **TLS fails right after boot because the clock says 1970.** The certificate looks "not yet valid". Sync time first, or keep a last-known time in flash.
- **Blocking work in the MQTT event callback** delays PINGREQ and causes the disconnects you are investigating. Copy the message to a queue.
- **ESP-IDF 6 no longer bundles the client.** Add the managed component `espressif/mqtt`.

## Verify

- Block traffic with a firewall drop rule, not by closing the socket. Status must turn `offline` within 1.5 keep-alive intervals.
- Send a command, cut power before the PUBACK, and restore it. The action must take place exactly once.
- Restart the broker with simulated clients at fleet size, and plot connects per second.
- Leave a device offline past its queue limit, and confirm that memory is stable and the drop policy is what you wrote.
- A desktop client over Ethernet will not show NAT timeouts; repeat the first test on the production modem or access point.

## References

- [MQTT 5.0 specification](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html)
- [AWS IoT Core quotas](https://docs.aws.amazon.com/general/latest/gr/iot-core.html)
- [ESP-MQTT component](https://components.espressif.com/components/espressif/mqtt)
