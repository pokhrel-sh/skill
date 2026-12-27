---
name: implement-safe-firmware-updates
description: Implement over-the-air and field firmware updates that survive power loss, bad images and failed connectivity, using MCUboot or ESP-IDF OTA. Use when designing A/B slots, when a device bricks after an update, when an image reverts on every reboot, or when a fleet rollout needs staged release and rollback. Not for establishing the hardware root of trust; see implement-secure-boot-chain.
license: MIT
metadata:
  subcategory: reliability
  technologies: mcuboot, zephyr, esp-idf, c
  stage: implement
  level: senior
  environment: connected device firmware
  tools: imgtool, west, idf.py, relay-switched supply
  outputs: slot layout, confirm logic, rollout plan, power-cut test report
  related: implement-secure-boot-chain, use-watchdogs-effectively, connect-devices-with-mqtt, store-data-on-flash-with-wear-leveling
  version: '1.0'
  provenance: original
---

# Implement safe firmware updates

End state: at every instant of an update there is one bootable image in flash, a new image has to prove itself before it becomes permanent, and the rollout can be halted.

## Workflow

1. **Lay out flash before the first shipment.** Bootloader and partition table are the pieces you cannot safely replace later. Reserve room for the image to grow by at least half, and a settings area that both slots share.
2. **Choose the update mode.**

   | Mode | Condition |
   |---|---|
   | MCUboot swap using offset | Default in Zephyr since 4.3. The secondary slot should be one sector *larger*, and the image is written starting at its second sector |
   | MCUboot swap using move | Devices already in the field with that bootloader; primary slot one sector larger |
   | Overwrite only | Flash is too tight for a revert, and a wired recovery path exists |
   | ESP-IDF two OTA slots | ESP32; boots in place, no copying |

3. **Sign, then verify before the reboot.** Check the digest and signature on the downloaded slot, plus hardware compatibility (board revision, minimum bootloader version) from the image metadata. A correct image for a different board is the classic self-inflicted brick.
4. **Boot on trial and confirm late:**

   ```c
   /* Zephyr */
   boot_request_upgrade(BOOT_UPGRADE_TEST);
   sys_reboot(SYS_REBOOT_COLD);
   /* after reboot: only once the device can reach the update server again */
   if (!boot_is_img_confirmed()) {
       boot_write_img_confirmed();
   }
   ```

   On ESP-IDF, `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE` is off by default. With it on, call `esp_ota_mark_app_valid_cancel_rollback()` after the self-test.
5. **Define "healthy" as "can be updated again".** The check must include the network path, TLS and the update client. An image that runs its sensors but cannot download is a brick.
6. **Arm a watchdog across the trial.** A hang without a reset never triggers the revert.
7. **Roll out in rings**: lab units, 1%, 10%, all. Gate each step on the confirmed-version count, revert count and reset reasons, and wait at least one full duty cycle of the device between steps.

## Pitfalls

- **Data format changes break rollback.** If the new image migrates settings in place, the old one cannot read them after a revert. Keep the old format readable for one release, or write the new format beside it and switch only after confirming.
- **Users power-cycle during the trial.** In ESP-IDF, any reset before the confirm call rolls back, including an innocent unplug. Keep the self-test short, and allow the server to offer the same version again.
- **Changing the MCUboot swap algorithm** requires bootloader, slot geometry and image offset to agree. An application-only update cannot make that change.
- **Zephyr 4.5 on Espressif chips** switched from overwrite-only and unsigned to swap and RSA-signed defaults, so the bootloader and application must be reflashed together.
- **Resumable downloads that trust old bytes.** Restart if the version or digest changed on the server, or two halves of different images get joined.
- **Delta updates** need the exact source image. Fall back to the full image when the source digest differs.

## Verify

- Cut power with a relay at random times throughout download, swap and first boot, at least 500 cycles on real flash. Every cycle must end in a bootable image.
- Ship a deliberately broken image to the lab ring for each case: crashes at start, hangs, has no network, wrong signature, wrong board. All must return to the previous version unaided.
- Update from the *oldest* version in the field, not only from the last one.
- `native_sim` or QEMU can exercise the state machine. Interrupted erase and brownout behaviour need physical flash.

## Rollback

Halt the rollout by withdrawing the manifest first. Then publish the previous code under a *higher* version number, because downgrade prevention will refuse the old one.

## References

- [MCUboot design: swap types and image trailer](https://docs.mcuboot.com/design.html)
- [ESP-IDF OTA and app rollback](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/ota.html)
- [RFC 9019: a firmware update architecture for IoT](https://datatracker.ietf.org/doc/html/rfc9019)
