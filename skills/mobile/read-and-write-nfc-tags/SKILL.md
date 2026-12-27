---
name: read-and-write-nfc-tags
description: Read, write and lock NFC tags on iOS and Android, choosing between NDEF, background reading and raw tag commands. Use when a tag opens the wrong app, Android NFC intents stop arriving on version 16 or 17, iOS says "Missing required entitlement", TagLostException interrupts a write, or tags must resist cloning. Not for continuous wireless links; see communicate-over-bluetooth-le.
license: MIT
metadata:
  subcategory: device
  technologies: nfc, ndef, core nfc, android
  stage: implement
  level: mid
  environment: ios and android
  tools: nfc tools app, adb
  outputs: tag content plan, reader flow, provisioning and lock procedure
  related: communicate-over-bluetooth-le, register-file-associations-and-deep-links, harden-mobile-app-security
  version: '1.0'
  provenance: original
---

# Read and write NFC tags

End state: a tap reaches the right screen with or without the app installed, provisioning verifies each tag before locking it, and the server does not trust an identifier that can be copied.

## Decisions

| Goal | Approach |
|---|---|
| Tap opens a page or app from the home screen | NDEF URI record with an HTTPS universal link and App Link |
| Tap while your screen is open | iOS reader session; Android `enableReaderMode` |
| Read a card's own protocol, such as ISO 7816 | Tag session with declared application identifiers |
| Prove the tag is genuine | Tag with cryptographic authentication, for example NTAG 424 DNA, verified on the server |

Payload space is small: NTAG213 holds 144 bytes, 215 holds 504 and 216 holds 888. Store a short ID in a URL and keep the data on the server.

## Workflow

1. **Set up links first.** Publish `apple-app-site-association` and `assetlinks.json`. iOS background reading handles a universal link in the first URI record and ignores custom schemes.
2. **iOS.** Add the NFC Tag Reading capability and `NFCReaderUsageDescription`. Declare application identifiers for ISO 7816 tags in `Info.plist`; without them the tag is never reported. Start a session only from a user action, and call `invalidate` when finished so the sheet closes.
3. **Android in the foreground.** Use reader mode in `onResume` and disable it in `onPause`:

   ```kotlin
   nfcAdapter.enableReaderMode(
       this, { tag -> onTag(tag) },
       NfcAdapter.FLAG_READER_NFC_A or NfcAdapter.FLAG_READER_NFC_B,
       null,
   )
   ```

   The callback runs off the main thread, which is where tag I/O belongs.
4. **Android from the background, version 16 and later.** An `http` or `https` tag now arrives as `ACTION_VIEW`, not `ACTION_NDEF_DISCOVERED`. On Android 17 the system first shows an "open link" notification. Handle it as an App Link.
5. **Targeting API 37**, protect the activity that receives NFC intents with `android:permission="android.permission.DISPATCH_NFC_MESSAGE"`, or it receives none. `ACTION_TAG_DISCOVERED` is deprecated.
6. **Provision in order**: check capacity, write, read back and compare, then lock.

## Pitfalls

- **Locking is permanent.** `makeReadOnly()` on Android and `writeLock` on iOS cannot be undone. Read back first, and use password protection if content must change later.
- **The tag's UID is not proof of anything.** Writable-UID tags are cheap. A link that unlocks value needs a signed, one-time code from an authenticating tag.
- **`TagLostException` is normal.** Hands move. It is an `IOException`; prompt for another tap and make the write restartable. A half-written NDEF message can leave a tag unreadable until reformatted.
- **An old `Tag` object** fails with "is out of date" once the tag leaves the field. Never store one across taps.
- **Metal surfaces detune ordinary stickers.** Order ferrite-backed tags for machines.
- **Users can disallow your app** in Android 16 after the first scan. Check `isTagIntentAllowed()` and offer `ACTION_CHANGE_TAG_INTENT_PREFERENCE`.
- **iOS background reading is off** while the camera or Wallet is open, in airplane mode, or before the first unlock.

## Verify

- Test each tag type with the app absent, installed but stopped, in the background, and on the scanning screen. Android 17 does not dispatch NFC intents to a stopped app.
- Pull the tag away halfway through a write ten times. Every tag must recover on the next attempt.
- Scan one tag 50 times with a thick case on, mounted on the real surface.
- Copy the NDEF content to a blank tag and confirm that the server rejects it wherever cloning matters.

## References

- [Building an NFC tag-reader app](https://developer.apple.com/documentation/corenfc/building-an-nfc-tag-reader-app)
- [Android NFC basics](https://developer.android.com/develop/connectivity/nfc/nfc)
- [Android advanced NFC](https://developer.android.com/develop/connectivity/nfc/advanced-nfc)
