---
name: implement-secure-boot-chain
description: Establish a hardware-rooted verified boot chain on microcontrollers with MCUboot or ESP32 Secure Boot v2, including keys, revocation and anti-rollback. Use when a device must refuse unsigned firmware, when a build still uses root-rsa-2048.pem, when burning eFuses for production, or when signing has to move out of a developer's laptop. Not for update delivery and revert logic; see implement-safe-firmware-updates.
license: MIT
metadata:
  subcategory: security
  technologies: mcuboot, esp-idf, zephyr, stm32
  stage: implement
  level: staff
  environment: device firmware and release pipeline
  tools: imgtool, espefuse, idf.py, hsm
  outputs: boot chain design, key ceremony, production fuse procedure
  related: implement-safe-firmware-updates, protect-firmware-secrets-and-debug-ports, rotate-cryptographic-keys, provision-iot-devices-securely
  version: '1.0'
  provenance: original
---

# Implement a secure boot chain

End state: immutable code verifies the bootloader, the bootloader verifies each image, keys can be revoked, and old vulnerable releases will not start.

## Discover

- **Find the immutable first stage.** MCUboot only checks what comes after it. If its own flash region is writable by the application or a debugger, the chain begins with nothing. On ESP32 the ROM is the anchor; on STM32 it is write protection plus a locked debug port, or the vendor's secure boot ROM on parts that have one.
- Search builds for development keys: `grep -r "root-rsa\|root-ec\|root-ed25519" build/`. MCUboot's private development keys are public in its repository.
- Chip revision. Secure Boot v2 on the original ESP32 needs v3.0 or later, and on ESP32-C3 v0.3 or later.

## Workflow

1. **Generate production keys in an HSM or KMS**, at least two, and keep the spare offline from the first day. Provisioning only one public key makes later rotation impossible.
2. **Give the bootloader your key.** With Zephyr sysbuild:

   ```text
   # sysbuild.conf
   SB_CONFIG_BOOTLOADER_MCUBOOT=y
   SB_CONFIG_BOOT_SIGNATURE_TYPE_ECDSA_P256=y
   SB_CONFIG_BOOT_SIGNATURE_KEY_FILE="/secure/path/signing.pem"
   ```

   If this is left out, the build succeeds and signs with the development key. Zephyr 4.5 accepts a comma-separated list, embedding several verification keys.
3. **Sign outside the build.** On ESP-IDF, disable `CONFIG_SECURE_BOOT_BUILD_SIGNED_BINARIES`, build, and sign the result in a restricted job:

   ```bash
   idf.py secure-sign-data --keyfile "$KEY" --output app-signed.bin build/app.bin
   imgtool sign --key "$KEY" --version 2.3.0 --align 4 --header-size 0x200 --slot-size 0x76000 app.bin app.signed.bin
   ```

4. **Rehearse without burning.** ESP-IDF's `CONFIG_EFUSE_VIRTUAL` keeps fuse writes in RAM, and `CONFIG_EFUSE_VIRTUAL_KEEP_IN_FLASH` lets them persist over resets. Then use sacrificial boards.
5. **Burn in the documented order.** On ESP32 enable flash encryption *before* Secure Boot v2. Secure boot write-protects the read-disable fuse to keep its digest readable, and afterwards the flash encryption key cannot be read-protected any more. Any other key that needs read protection must also come first.
6. **Revoke unused key slots.** On chips with three digest slots, an empty slot that is not revoked lets an attacker with fuse access add a key.
7. **Add anti-rollback last**, with a security counter separate from the marketing version (`imgtool --security-counter`, or `secure_version` on ESP-IDF). Raise it only for security fixes: the ESP32 field is a limited number of fuse bits, each usable once.

## Pitfalls

- **Bootloader updates become dangerous or impossible.** With ESP32 Secure Boot v2 a new one must be signed with a matching key, and power loss during its write bricks the device. Freeze its features before production.
- **MCUboot's plain `MCUBOOT_DOWNGRADE_PREVENTION` compares versions in software.** It does not stop someone who can write flash through the debug port; hardware counters do.
- **Setting `BOOT_VALIDATE_SLOT0=n` to boot faster** means the image is checked only at update. Whoever rewrites flash afterwards wins.
- **Signing covers integrity, not secrecy.** Strings and algorithms stay readable without encryption.
- **Aggressive key revocation** on ESP32 burns a key as soon as one verification fails. A glitch or corrupted flash then costs a key. Prefer the conservative mode.

## Verify

- Flash and attempt to boot: an unsigned image, one signed with the development key, one with a single flipped byte, and one with an older security counter. All four must be refused, and the device must keep running or recover.
- Read the fuses back on every production unit and compare them with a golden summary: `idf.py --port "$PORT" efuse-summary`.
- Sign a release using the spare key and boot it, before you ship.
- QEMU and virtual fuses prove the procedure. Only silicon proves that the ROM enforces it.

Destructive step: eFuse and option-byte writes cannot be undone. Have a second person confirm the serial port, key digest and unit count before each batch.

## References

- [ESP-IDF Secure Boot v2](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/security/secure-boot-v2.html)
- [ESP-IDF security enablement workflows](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/security/security-features-enablement-workflows.html)
- [MCUboot imgtool and keys](https://docs.mcuboot.com/imgtool.html)
- [NIST SP 800-193 platform firmware resiliency](https://csrc.nist.gov/pubs/sp/800/193/final)
