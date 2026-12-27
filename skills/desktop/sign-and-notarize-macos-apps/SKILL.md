---
name: sign-and-notarize-macos-apps
description: Sign nested code in the right order, notarize with notarytool, staple, and prove Gatekeeper accepts the download on another Mac. Use when users see "is damaged and can't be opened" or "Apple could not verify", notarization returns Invalid, an app crashes only after signing with the hardened runtime, or CI signing hangs on a keychain prompt.
license: MIT
metadata:
  subcategory: distribution
  technologies: codesign, notarytool, macos
  stage: release
  level: mid
  environment: macos
  tools: codesign, notarytool, stapler, spctl
  outputs: signed and stapled artifact, ci signing steps, gatekeeper evidence
  related: implement-desktop-auto-updates, sign-windows-binaries-and-build-msix, build-appkit-swiftui-mac-applications, manage-certificate-lifecycle, secure-electron-applications
  version: '1.0'
  provenance: original
---

# Sign and notarize macOS apps

End state: a file downloaded through a browser on a Mac that has never seen the app opens with only the standard first-launch dialog, even offline.

## Workflow

1. **Find what needs signing**: every Mach-O file, framework, helper app, XPC service and native module in the bundle.

   ```bash
   find "$APP" -type f -exec sh -c 'file -b "$1" | grep -q Mach-O && echo "$1"' _ {} \;
   ```

2. **Sign from the inside out**, the app last. Each outer signature seals the inner ones.

   ```bash
   codesign --force --options runtime --timestamp \
     --sign "Developer ID Application: $TEAM_NAME ($TEAM_ID)" "$HELPER"
   codesign --force --options runtime --timestamp \
     --entitlements app.entitlements \
     --sign "Developer ID Application: $TEAM_NAME ($TEAM_ID)" "$APP"
   ```

   Do not sign with `--deep`. It applies the app's entitlements to every helper and misses code in unusual places. It is fine for verification.
3. **Archive with `ditto -c -k --keepParent "$APP" app.zip`.** Plain `zip` without symlink support breaks framework signatures.
4. **Submit and wait**, with an App Store Connect API key in CI:

   ```bash
   xcrun notarytool submit app.zip --wait \
     --key "$KEY_P8" --key-id "$KEY_ID" --issuer "$ISSUER_ID"
   xcrun notarytool log "$SUBMISSION_ID" --key "$KEY_P8" --key-id "$KEY_ID" --issuer "$ISSUER_ID"
   ```

   Read the log even on success. Warnings there become rejections later.
5. **Staple, then package again.** A zip cannot be stapled: staple the `.app`, then create the final zip. For a disk image, sign it, submit the image itself, and staple the image. One submission covers the nested app, but staple the app before building the image if you want both to work offline.
6. **Add entitlements only for observed crashes.** JIT engines need `com.apple.security.cs.allow-jit`. `disable-library-validation` is needed only for loading plugins signed by other teams, and it weakens the app against library injection.

## Pitfalls

- **"Damaged" usually means a broken seal, not missing notarization.** Something changed the bundle after signing: a build number stamped late, a file written inside the bundle at run time, or an archive tool that rewrote symlinks. `codesign --verify --deep --strict --verbose=2` names the file.
- **`com.apple.security.get-task-allow` in a release build** fails notarization. It arrives with Debug-configuration exports.
- **Testing on the build machine proves nothing**: there is no quarantine attribute. Gatekeeper checks happen on downloaded files.
- **CI hangs at `codesign`** when the key needs a UI prompt. After importing into a temporary keychain, run `security set-key-partition-list -S apple-tool:,apple: -s -k "$KEYCHAIN_PASSWORD" "$KEYCHAIN"`, and add the keychain to the search list.
- **Users told to right-click and choose Open.** Since macOS 15 that no longer bypasses Gatekeeper, so an unsigned beta now needs a trip to System Settings.
- **Missing `--timestamp`** makes the signature stop validating when the certificate expires. With a secure timestamp, already shipped versions keep running.

## Verify

- `spctl --assess --type execute --verbose=4 "$APP"` prints `accepted` and `source=Notarized Developer ID`.
- `xcrun stapler validate "$DMG"` succeeds.
- Download the published URL with Safari on a separate Mac or fresh VM, disconnect the network, and open it.
- Exercise features that load code or access hardware (plugins, scripting engines, camera), since hardened runtime failures appear only when used.

## References

- [Notarizing macOS software before distribution](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
- [Customizing the notarization workflow](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow)
- [Hardened Runtime](https://developer.apple.com/documentation/security/hardened-runtime)
- [Resolving common notarization issues](https://developer.apple.com/documentation/security/resolving-common-notarization-issues)
