---
name: protect-firmware-secrets-and-debug-ports
description: Close debug and download interfaces and protect keys and code stored in microcontroller flash before shipping. Use when setting STM32 RDP, Nordic APPROTECT or ESP32 JTAG and download-mode fuses, when a pentest dumped the flash, when secrets show up in a firmware binary, or when returned units still have to be debuggable. Not for verifying signatures at boot; see implement-secure-boot-chain.
license: MIT
metadata:
  subcategory: security
  technologies: stm32, nrf52, esp32, tf-m, c
  stage: release
  level: senior
  environment: production device firmware
  tools: stm32cubeprogrammer, espefuse, nrfutil, strings
  outputs: port lockdown settings, secret inventory, failure analysis procedure
  related: implement-secure-boot-chain, provision-iot-devices-securely, debug-firmware-with-jtag-swd, threat-model-with-stride
  version: '1.0'
  provenance: original
---

# Protect firmware secrets and debug ports

End state: extracting one device yields nothing usable against others, the debug path is closed or authenticated, and your own failure analysis still works.

## Workflow

1. **Inventory the secrets first.** Run `strings -n 8 app.bin` and look at the partition dump. Move out whatever is shared by the fleet (API keys, private keys, update decryption keys). Read-out protection only raises the price of getting it: published glitching attacks exist against many general-purpose parts.
2. **Rank by blast radius:** per-device key, then fleet key, then code. A fleet-wide secret in flash is a design fault that no fuse repairs.
3. **Set the vendor lock, knowing its exact semantics:**

   | Part | Setting | Consequence |
   |---|---|---|
   | STM32 RDP level 1 (`-ob rdp=0xBB`) | flash unreadable while a debugger is attached | Going back to 0 mass-erases. RAM can still be read on many parts |
   | STM32 RDP level 2 (`-ob rdp=0xCC`) | debug port closed | **Permanent**, unless an OEM2 key was provisioned first on families with that feature, such as U5 |
   | nRF52 older revisions | write `UICR.APPROTECT` | open by default; the lock was shown to be defeatable by glitching |
   | nRF52840 build code Fx0 and other improved revisions | locked by default | Firmware *and* UICR must both open it. Old firmware on new silicon loses debug access |
   | ESP32 family | JTAG fuses, plus flash encryption in release mode | Enabling flash encryption also disables JTAG at first boot |

4. **Close the serial door too.** The ESP32 ROM download mode reads flash over UART unless it is disabled or switched to Secure Download Mode. On STM32, RDP covers the system bootloader; on Linux-class parts, check U-Boot's console.
5. **Encrypt external flash.** Anyone can clip onto a SPI NOR chip. Use a per-device key, so that a copied chip is useless on another board. ESP-IDF's *development* mode still allows plaintext reflashing; ship *release* mode.
6. **Put long-lived keys where code cannot read them:** a secure element, ESP32's DS or HMAC peripheral with read-protected fuses, or TF-M's PSA storage in the secure partition. The application asks for an operation, never for the key.
7. **Plan failure analysis** before locking: an authenticated debug unlock, a signed "service" image bound to one serial number, or simply sending diagnostics out by software.

## Pitfalls

- **Test points and unpopulated headers** reveal the interface. Removing them slows an attacker by minutes, so treat it as hygiene.
- **Core dumps and logs leak.** A crash report uploaded with RAM contents includes session keys. Restrict the regions that are captured.
- **The manufacturing test command** left on the console (`memread`, `setkey`) bypasses everything above. Compile it out, or gate it with a signed challenge.
- **RDP level 1 with a debugger attached** makes the device fault on flash access until a full power cycle. Engineers read this as dead hardware.
- **Flash encryption does not hide equality.** Identical plaintext at the same address is distinguishable between versions, and it gives no integrity without secure boot.
- **Locking in the same script as programming**, with no verification between, turns one bad image into a pallet of scrap.

## Verify

- On a production-locked unit, attempt with your own tools: attach over SWD, read flash through the ROM loader, read the external flash with a clip, and break into the console. Record each refusal.
- Search the shipped image for each inventoried secret, in raw, hex and base64 form.
- Check lock state per unit at the end of the line, after a power cycle, since several locks take effect only then.
- Take one locked unit through the failure analysis process end to end.

Test only devices you own or are authorised to assess. Setting level 2 or burning fuses is irreversible; try it on a sacrificial unit first.

## References

- [ST AN5156: introduction to STM32 security](https://www.st.com/resource/en/application_note/an5156-introduction-to-security-for-stm32-mcus-stmicroelectronics.pdf)
- [Nordic: working with the improved APPROTECT](https://devzone.nordicsemi.com/nordic/nordic-blog/b/blog/posts/working-with-the-nrf52-series-improved-approtect)
- [ESP-IDF flash encryption](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/security/flash-encryption.html)
