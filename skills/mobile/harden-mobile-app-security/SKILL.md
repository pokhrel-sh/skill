---
name: harden-mobile-app-security
description: Protect a mobile app's stored secrets, traffic, entry points and API against realistic attacks on iOS and Android. Use when a penetration test reports hardcoded keys, exported components, insecure storage or missing pinning, EncryptedSharedPreferences is deprecated, tokens survive reinstall, or bots call your mobile API. Not for login protocol design; see implement-oauth-authorization-code-with-pkce.
license: MIT
metadata:
  subcategory: quality
  technologies: ios, android, keychain, android keystore
  stage: implement
  level: senior
  environment: ios and android
  tools: mobsf, jadx, frida, burp suite
  outputs: threat-ranked findings, hardened storage and network configuration, attestation rollout
  related: threat-model-with-stride, implement-oauth-authorization-code-with-pkce, implement-passkeys-webauthn, shrink-android-apps-with-r8, pass-app-store-review
  version: '1.0'
  provenance: original
---

# Harden mobile app security

End state: the server assumes the client can be modified, credentials are bound to device hardware where possible, and each control answers a named threat.

## Decisions

Rank findings by who can exploit them:

| Attacker | Priority | Control |
|---|---|---|
| Anyone on the internet calling the API | First | Server-side authorisation, rate limits, attestation |
| Another app on the device | High | Component exports, link validation, intent checks |
| Someone holding an unlocked or backed-up phone | Medium | Keychain or Keystore policy, screen protection |
| The user with a rooted phone | Low | Raises cost only; never the sole defence |

## Workflow

1. **Remove shared secrets from the binary.** Anything shipped can be read with `jadx` or `strings`. Put privileged calls behind your backend. For keys that must ship, such as maps, restrict them by package name and signing certificate or bundle ID.
2. **Storage on iOS.** Keep tokens in the Keychain with `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`, or the `AfterFirstUnlock` form if background tasks need them.
3. **Storage on Android.** `EncryptedSharedPreferences` is deprecated. Encrypt with an AES-GCM key held in Android Keystore and store the ciphertext in DataStore. Exclude it from backup.
4. **Entry points.** List exported activities, services, receivers and providers in the *merged* manifest. Treat every deep-link parameter as hostile. Use verified HTTPS links for login callbacks, since any app can claim a custom scheme.
5. **Traffic.** Disallow cleartext in the Network Security Config and keep App Transport Security on. Pin only where the threat justifies it, and always with a backup key you control.
6. **Web views.** Load only your own origins, disable file access, and expose no JavaScript bridge to third-party content.
7. **Attestation.** Verify Play Integrity and App Attest **on the server**, bound to a server nonce or request hash. Run in report-only mode first, then use the result as one risk signal.
8. **Sensitive screens.** `FLAG_SECURE` on Android; on iOS cover the window when the scene resigns active.

## Pitfalls

- **Keychain items survive uninstalling the app.** Detect a first launch and clear them, or a new owner of the account state inherits a session.
- **Restored Android backups** contain ciphertext without its Keystore key. Catch the decryption failure and sign in again instead of crashing.
- **Biometric checks that return a Boolean** can be bypassed by hooking. Bind the prompt to a key: `CryptoObject` on Android, access control flags on a Keychain item on iOS.
- **Pinning a leaf certificate** breaks at renewal. Pin public keys, and have a way to disable pins that does not depend on the pinned connection.
- **Strict device integrity blocks real customers.** Strong integrity on Android 13 and later also requires a security update from the last year.
- **App Attest is not available everywhere.** Check `isSupported`, and do not treat its absence as proof of fraud.
- **Logs and crash reports** often contain tokens. Redact in the network logger, not at each call.

## Verify

- Decompile the *release* artifact and search for keys, internal hostnames and test accounts.
- Send crafted intents with `adb shell am start` to each exported component.
- Replay a captured API call from `curl` with another user's ID. The server must refuse it.
- Intercept with a user-installed certificate; the release build rejects the connection.
- Rehearse pin rotation in staging with the currently shipped app version.

## References

- [OWASP MASVS](https://mas.owasp.org/MASVS/)
- [Android Keystore](https://developer.android.com/privacy-and-security/keystore)
- [Establishing your app's integrity](https://developer.apple.com/documentation/devicecheck/establishing-your-app-s-integrity)
- [Play Integrity verdicts](https://developer.android.com/google/play/integrity/verdicts)
