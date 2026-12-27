---
name: build-ble-peripheral-firmware
description: Build Bluetooth LE peripheral firmware with a sound GATT design, throughput, pairing and phone-friendly connection parameters. Use when iPhones disconnect or refuse parameter updates, notifications stop at 20 bytes, bt_gatt_notify returns -ENOMEM, bonds are lost after a reboot, advertising will not restart after a disconnect, or a phone shows old services. Not for the phone side; see communicate-over-bluetooth-le.
license: MIT
metadata:
  subcategory: connectivity
  technologies: bluetooth le, zephyr, esp32, nrf52, c
  stage: implement
  level: senior
  environment: wireless device firmware
  tools: nrf connect app, ble sniffer, power profiler
  outputs: gatt schema, connection policy, pairing configuration
  related: communicate-over-bluetooth-le, build-zephyr-applications, reduce-embedded-power-consumption, protect-firmware-secrets-and-debug-ports
  version: '1.0'
  provenance: original
---

# Build BLE peripheral firmware

End state: the device connects to current iOS and Android phones, sustains the throughput it needs, reconnects with its bond after a reboot, and meets its current budget while idle.

## Workflow

1. **Design the GATT table around commands and streams.** One write characteristic plus one notify characteristic with a small framed protocol ages better than thirty characteristics. Use 128-bit UUIDs of your own; 16-bit ones are assigned by the Bluetooth SIG.
2. **Set connection parameters that phones accept.** Apple's published rules: minimum interval at least 15 ms in 15 ms steps, maximum at least 15 ms above it, latency up to 30, `max * (latency + 1)` at most 2 s, and supervision timeout between 2 s and 6 s and above three times that product. **Zephyr's default preferred timeout is 420 ms, which breaks them:**

   ```text
   CONFIG_BT_PERIPHERAL_PREF_MIN_INT=24      # 1.25 ms units: 30 ms
   CONFIG_BT_PERIPHERAL_PREF_MAX_INT=36      # 45 ms
   CONFIG_BT_PERIPHERAL_PREF_LATENCY=0
   CONFIG_BT_PERIPHERAL_PREF_TIMEOUT=400     # 10 ms units: 4 s
   ```

3. **Raise MTU and link-layer length together.** The first alone still fragments into 27-byte packets:

   ```text
   CONFIG_BT_L2CAP_TX_MTU=247
   CONFIG_BT_BUF_ACL_RX_SIZE=251
   CONFIG_BT_BUF_ACL_TX_SIZE=251
   CONFIG_BT_CTLR_DATA_LENGTH_MAX=251
   ```

   The central starts the exchange, so read the negotiated value with `bt_gatt_get_mtu(conn)` and send at most that minus 3.
4. **Apply flow control to notifications.** `-ENOMEM` means the buffers are full, not that something broke. Use `bt_gatt_notify_cb()` and send the next packet from the completion callback.
5. **Persist bonds.** Set `CONFIG_BT_SETTINGS=y` with a storage partition and call `settings_load()` *after* `bt_enable()`. Without that call pairing appears to work until the first reboot, after which the phone fails with an encryption error until the user forgets the device.
6. **Protect characteristics by permission**, such as `BT_GATT_PERM_WRITE_AUTHEN`. That makes the phone start pairing by itself when it touches one.
7. **Advertise in two phases:** 20-30 ms intervals for about 30 s after a button press or disconnect, then 1 s or slower. Put the service UUID in the advertising packet; iOS cannot scan in the background without it.

## Pitfalls

- **Restarting advertising inside the `disconnected` callback fails**, because the connection object is not yet free. Restart from the `recycled` callback, or raise `CONFIG_BT_MAX_CONN`.
- **iOS caches the GATT table of bonded devices.** After an update that changes services, keep the Service Changed characteristic enabled, or phones use stale handles.
- **"Just Works" pairing gives no protection against an active attacker.** Since Zephyr 4.4, legacy passkey entry no longer counts as authenticated either, and existing bonds made with it are downgraded. Require LE Secure Connections with numeric comparison or out-of-band data for anything sensitive.
- **The 31-byte advertising limit** includes three bytes of flags and two bytes of header per field. A 128-bit UUID and a name longer than 8 characters do not fit together; move the name to the scan response.
- **Encryption, flash erase and radio share time.** A page erase during a connection event may drop the link if the timeout is short.

## Verify

- Test on at least one recent iPhone, one Pixel and one low-cost Android phone. Record the interval, MTU and PHY that each one negotiated.
- Reboot both ends in each order and check that the encrypted reconnect takes place without a prompt.
- Stream for ten minutes at the target rate and count sequence gaps, near the body and at 10 m.
- Capture one session with a sniffer when something is unexplained. BabbleSim runs the real stack against simulated radio, but not phone behaviour or antenna loss.

## References

- [Apple QA1931: advertising and connection parameters](https://developer.apple.com/library/archive/qa/qa1931/_index.html)
- [Zephyr Bluetooth LE host](https://docs.zephyrproject.org/latest/services/connectivity/bluetooth/bluetooth-le-host.html)
- [Migration guide to Zephyr 4.4, Bluetooth](https://docs.zephyrproject.org/latest/releases/migration-guide-4.4.html)
