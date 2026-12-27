---
name: manage-ios-code-signing
description: Set up and repair iOS certificates, provisioning profiles and entitlements locally and in CI. Use when a build fails with "No signing certificate found", "Provisioning profile doesn't include the entitlement", errSecInternalComponent, "Missing private key", or when an archive signs on one Mac but not on the build server. Not for Developer ID and notarization; see sign-and-notarize-macos-apps.
license: MIT
metadata:
  subcategory: ios
  technologies: ios, xcode, fastlane
  stage: release
  level: mid
  environment: macos
  tools: codesign, security, xcodebuild
  outputs: signing setup, ci keychain script, expiry calendar
  related: sign-and-notarize-macos-apps, pass-app-store-review, manage-certificate-lifecycle, build-reusable-github-actions
  version: '1.0'
  provenance: original
---

# Manage iOS code signing

End state: any clean machine can produce a signed archive from version-controlled configuration plus secrets, and nobody revokes a certificate to fix a build.

## Discover

Four things must agree: a certificate **with its private key**, an App ID with capabilities, a profile naming both, and the entitlements in the binary. Print each one instead of guessing.

```bash
security find-identity -v -p codesigning
security cms -D -i "$PROFILE" > profile.plist
/usr/libexec/PlistBuddy -c "Print :Entitlements" profile.plist
codesign -d --entitlements - --xml "$APP_PATH" | plutil -p -
```

Xcode 16 and later keep profiles in `~/Library/Developer/Xcode/UserData/Provisioning Profiles`. Scripts that write to the old `MobileDevice` folder can appear to install a profile that a build never sees.

## Decisions

- **Small team, one app:** automatic signing with an App Store Connect API key. In CI pass `-allowProvisioningUpdates` with `-authenticationKeyPath`, `-authenticationKeyID` and `-authenticationKeyIssuerID`.
- **Several apps or many machines:** one shared identity with manual profiles, for example fastlane `match` in read-only mode on CI.
- **Never** let each CI run create a certificate. The per-team limit is small, and hitting it tempts someone to revoke one in use.

## Workflow

1. Give each target its own App ID: the app, every extension and App Clip. Extension identifiers must be prefixed with the app's identifier.
2. Enable capabilities on the App ID, then regenerate profiles. A profile captures capabilities at creation and does not update itself.
3. In CI, create a temporary keychain and allow Apple's tools to use the key:

   ```bash
   security create-keychain -p "$KC_PASS" build.keychain
   security set-keychain-settings -lut 21600 build.keychain
   security unlock-keychain -p "$KC_PASS" build.keychain
   security import dist.p12 -k build.keychain -P "$P12_PASS" -T /usr/bin/codesign
   security set-key-partition-list -S apple-tool:,apple: -s -k "$KC_PASS" build.keychain
   security list-keychains -d user -s build.keychain login.keychain
   ```

4. Archive once, then export with an options plist. Current method names are `app-store-connect`, `release-testing`, `enterprise` and `debugging`.
5. Delete the keychain in an always-run step, and put expiry dates in a shared calendar.

## Pitfalls

- **`errSecInternalComponent` over SSH or CI** is almost always a locked keychain or a missing partition list, not a bad certificate.
- **A `.cer` downloaded from the portal has no private key.** Only the Mac that created the request has it. Export a `.p12` from there.
- **"Doesn't include signing certificate"** after renewal: profiles bind to specific certificates, so regenerate them.
- **Revocation differs by channel.** App Store installs keep working because Apple re-signs them. Ad hoc and enterprise installs signed with that certificate stop launching.
- **Hand-signing with `codesign --deep`** applies the app's entitlements to nested code. Sign inner frameworks and extensions first, then the app.
- **APNs `.p8` keys are unrelated** to signing. Regenerating certificates does not repair push, though a debug build's `aps-environment` of `development` explains many failures.

## Verify

- `codesign --verify --deep --strict --verbose=2 "$APP_PATH"` succeeds on the exported app, not only on the archive.
- Diff the entitlements of the exported binary with those in the profile for each extension.
- Build from a fresh clone on a machine with an empty login keychain.
- Validate the exported package with App Store Connect before release day.

## References

- [TN3125: Inside code signing, provisioning profiles](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles)
- [Sharing your team's signing certificates](https://developer.apple.com/documentation/xcode/sharing-your-teams-signing-certificates)
- [fastlane match](https://docs.fastlane.tools/actions/match/)
