---
name: provision-iot-devices-securely
description: Give each device a unique identity in the factory and get it onto the customer's network and account without shared secrets. Use when every unit ships with the same API key or certificate, a claim certificate must be exchanged for a device one, Wi-Fi onboarding over BLE or SoftAP is needed, or devices must survive resale and re-registration. Not for locking down the chip itself; see protect-firmware-secrets-and-debug-ports.
license: MIT
metadata:
  subcategory: connectivity
  technologies: x.509, esp-idf, aws iot, secure elements, tls
  stage: design
  level: senior
  environment: factory line and connected device firmware
  tools: openssl, espefuse, factory test station
  outputs: identity scheme, factory procedure, onboarding flow, ownership reset
  related: protect-firmware-secrets-and-debug-ports, connect-devices-with-mqtt, manage-certificate-lifecycle, implement-secure-boot-chain
  version: '1.0'
  provenance: original
---

# Provision IoT devices securely

End state: each unit has a private key that never existed outside it, the backend knows which serial numbers are genuine, and ownership can be transferred or revoked per device.

## Workflow

1. **Generate the key on the device** or in its secure element, and export only a CSR. If the line must inject keys, treat the station as a certificate authority: no internet, logged access, keys wiped after each unit.
2. **Wait for real entropy.** On ESP32 chips the hardware RNG is only truly random while the radio is on, or between `bootloader_random_enable()` and `bootloader_random_disable()`. Keys made early in `app_main` with neither can be predictable.
3. **Choose how certificates are issued:**

   | Method | Condition |
   |---|---|
   | Signed at the factory by your intermediate CA | The line has a reliable signing service; strongest traceability |
   | Pre-provisioned secure elements | Volume justifies the part; the vendor supplies a manifest of public keys |
   | Claim certificate exchanged at first connect (AWS fleet provisioning, Azure DPS) | The line is not trusted or is offline |

4. **If you use a claim certificate, assume it leaks**, since it is identical in all units. Restrict its policy to the provisioning topics, and check the serial number against the production list in a pre-provisioning hook. Reject serials already activated.
5. **Order the factory steps so that failures are recoverable:** functional test, identity creation, CSR signing, read-back and TLS connection test, record upload, and *then* irreversible fuses. A unit that fails after the fuses are blown is scrap.
6. **Onboard with proof of possession.** Print a per-device code on the label and use it to authenticate the BLE or SoftAP session. In ESP-IDF 6 the component is `espressif/network_provisioning`; security versions 0 and 1 are now off by default, leaving version 2 (SRP6a).
7. **Separate three states:** manufactured, claimed by an owner, operational. A factory reset erases Wi-Fi credentials and the owner's binding but keeps the device identity. The backend must unbind too, or a resold unit still reports to its first owner.

## Pitfalls

- **MAC addresses and serial numbers are not secrets.** Anything derived from them with a formula in the firmware can be computed for all devices.
- **Certificates that expire in the drawer.** A one-year certificate issued at production may be dead at first use. Use a long-lived identity certificate that serves only to obtain short operational ones.
- **No clock at first boot.** Certificate validation needs time, but trusted time needs a connection. Embed the build date as a lower bound and fetch time before the first TLS call.
- **Hard-coded root CA without an update path.** When the server changes its chain, every device goes offline together. Ship two roots, and make the store updatable.
- **Open SoftAP onboarding** exposes the home Wi-Fi password to anyone nearby. Encrypt at the application layer even on an open network.
- **Contract manufacturers overbuild.** Reconcile certificates issued with units received.

## Verify

- Dump flash from two units and diff. No private key or token may be equal, and none may appear in the firmware image.
- Try to register a cloned identity while the original is online. The backend must alert on it.
- Revoke one device and confirm that it is refused within the time you promised, while others are unaffected.
- Run the complete process on 50 units on the real line, including a power cut at each step; every interrupted unit must resume or be rejected cleanly.

## References

- [AWS IoT fleet provisioning](https://docs.aws.amazon.com/iot/latest/developerguide/provision-wo-cert.html)
- [ESP-IDF random number generation](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/random.html)
- [RFC 8995: BRSKI bootstrapping](https://datatracker.ietf.org/doc/html/rfc8995)
