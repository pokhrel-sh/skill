---
name: communicate-over-bluetooth-le
description: Build a dependable Bluetooth Low Energy central on iOS and Android covering permissions, scanning, connection, GATT queues, MTU and reconnection. Use when Android reports GATT status 133 or 19, writes vanish, notifications never arrive, scans return nothing, transfers are slow, or the link dies in the background. Not for writing the device firmware; see build-ble-peripheral-firmware.
license: MIT
metadata:
  subcategory: device
  technologies: bluetooth le, core bluetooth, android, ios
  stage: implement
  level: senior
  environment: ios and android
  tools: nrf connect, packetlogger, btsnoop
  outputs: connection state machine, serialized gatt queue, reconnection policy
  related: build-ble-peripheral-firmware, model-state-machines-explicitly, reduce-mobile-battery-drain, design-binary-wire-protocols, read-and-write-nfc-tags
  version: '1.0'
  provenance: original
---

# Communicate over Bluetooth LE

End state: a state machine owns the connection, one GATT operation is in flight at a time, and the app recovers from a lost link without user action.

## Discover

- Get the GATT table from the firmware team: UUIDs, properties, whether bonding is required, and the maximum ATT MTU. Confirm with nRF Connect before writing code. If that app cannot do it, yours cannot either.
- Decide whether background operation is a requirement. It changes the design on both platforms.

## Workflow

1. **Permissions.** Android 12 and later: `BLUETOOTH_SCAN` with `usesPermissionFlags="neverForLocation"` if you do not derive location, plus `BLUETOOTH_CONNECT`. On Android 11 and earlier scanning needs fine location permission *and* location services switched on. iOS: `NSBluetoothAlwaysUsageDescription`, and wait for `.poweredOn` before any call.
2. **Scan with a service UUID filter and a time limit.** Stop scanning before connecting.
3. **Serialise GATT.** Android allows one outstanding operation per connection. A second call returns `false` and is dropped, which is where writes disappear. Queue every read, write, descriptor write and MTU request, and advance only in the matching callback or on timeout.
4. **Connect in order**: connect, request MTU, discover services, enable notifications, then exchange application data.
5. **Enable notifications completely.** On Android `setCharacteristicNotification` is local only. Also write `0x0001` to the `0x2902` descriptor. iOS does both in `setNotifyValue`.
6. **Size writes from the negotiated value.** iOS: `maximumWriteValueLength(for:)`. Android 14 always asks for 517 and ignores later requests, so use the callback's value capped by what the firmware supports, less the header.
7. **Write without response needs flow control.** On iOS check `canSendWriteWithoutResponse` and wait for `peripheralIsReady`. On Android wait for `onCharacteristicWrite`.
8. **Reconnect** with a direct connection first, then `autoConnect = true` for a device that may return later. On iOS `connect` never times out, so a pending call is itself the wait.

## Pitfalls

- **Status 133 is a generic failure.** Usual causes are leaked `BluetoothGatt` objects or connecting while scanning. Call `close()` after every disconnect, wait briefly, and retry a few times.
- **More than five scan starts in 30 seconds** and Android silently returns nothing. Keep one scan running instead of toggling.
- **Cached services after a firmware update** show old handles. Have the firmware send Service Changed, or bond state will preserve the stale table.
- **iOS peripheral identifiers are per phone.** They are not MAC addresses, so put a serial number in the advertisement to identify a device on a server.
- **iOS background scanning** requires explicit service UUIDs and reports each device once. For relaunch, set a restore identifier and implement `willRestoreState`.
- **Lost bonds.** Android 17 tries to re-pair by itself and sends `ACTION_KEY_MISSING` only if that fails. On iOS the user must forget the device in Settings.

## Verify

- Run 200 connect, transfer and disconnect cycles unattended on at least three phone vendors, and report the success rate.
- Walk out of range mid-transfer and return. Check that data has no gaps or duplicates, using sequence numbers.
- Toggle Bluetooth, revoke permission, and reboot the peripheral at each state.
- Capture an HCI log with Android's snoop log or Apple's PacketLogger when app logs and firmware logs disagree.

## References

- [CBCentralManager](https://developer.apple.com/documentation/corebluetooth/cbcentralmanager)
- [Android BLE in the background](https://developer.android.com/develop/connectivity/bluetooth/ble/background)
- [Find BLE devices on Android](https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices)
