---
name: implement-desktop-auto-updates
description: Ship desktop updates that verify signatures, roll out in stages and can be corrected when a release is bad. Use when wiring electron-updater, Sparkle or the Tauri updater, when users are stuck on an old version, when latest.yml or an appcast is cached, or after a broken build reached everyone at once. Not for device firmware; see implement-safe-firmware-updates.
license: MIT
metadata:
  subcategory: distribution
  technologies: electron-updater, sparkle, tauri, winget
  stage: release
  level: senior
  environment: windows, macos, linux
  tools: electron-builder, generate_appcast, tauri cli
  outputs: updater integration, staged release procedure, recovery plan, upgrade tests
  related: implement-safe-firmware-updates, sign-and-notarize-macos-apps, sign-windows-binaries-and-build-msix, package-linux-apps-as-flatpak-appimage-deb, manage-feature-flag-lifecycle
  version: '1.0'
  provenance: original
---

# Implement desktop auto-updates

End state: clients accept only builds you signed, a new build reaches a small share first, and there is a rehearsed way to fix a bad release.

## Workflow

1. **Pick the updater that matches the packaging.** electron-updater supports NSIS, AppImage, deb, rpm and macOS builds, but not Squirrel.Windows. Sparkle suits native Mac apps. Apps from a store, Flatpak, apt or managed deployment must disable their own updater and leave it to that channel.
2. **Separate two signatures.** Platform signing proves the publisher to the OS. The updater's own key (Sparkle EdDSA, Tauri minisign) proves the update to the old client, so a compromised web host cannot push code. Back up that key offline: with Tauri, losing it means installed copies can never update again.
3. **Publish in this order**: artifacts under immutable versioned names, then a check that every URL returns the expected hash, and the metadata file (`latest.yml`, appcast or `latest.json`) last. Serve metadata with a short cache time and artifacts with a long one.
4. **Stage the rollout.** In electron-updater set `stagingPercentage: 10` in the channel file; Sparkle has phased rollout intervals. Raise it only when crash-free sessions and update success match the previous version over a full day of use.
5. **Know how to go back.** Clients ignore lower versions, so a rollback is a *higher* version containing the old code. Keep the last good source buildable, and stop the staged file first.
6. **Install at a safe moment.** Download in the background, apply on quit, and never close a window with unsaved work. For urgent security fixes show a reason and a deadline.
7. **Make data changes survivable.** The first launch after updating should back up the user database before migrating, and an older build must refuse a newer schema with a clear message.
8. **Report outcomes**: version from, version to, stage reached and error. Otherwise "stuck" clients are invisible.

## Pitfalls

- **macOS app run from the disk image or Downloads.** Translocation places it on a read-only mount and the update fails each time. Offer to move it to `/Applications` at first launch.
- **Missing zip target on macOS.** electron-updater needs the zip as well as the DMG, or `latest-mac.yml` is not produced.
- **Per-machine installs under standard users** prompt for administrator rights on each update. Prefer per-user installs unless IT requires otherwise.
- **Updater broken in version N strands those users for good.** Treat the updater as the most critical feature: test N to N+1 with the real release candidate, not only N-1 to N.
- **Files locked on Windows** by a tray agent, shell extension or second user session leave a half-replaced directory. Stop helpers through their service manager first.
- **Whole-fleet checks at the top of the hour.** Add random delay per client, and exponential back-off on failure.
- **Certificate or key rotation.** Clients that skipped the transitional release cannot validate later ones; keep a stepping-stone version available and point old clients to it.

## Verify

- On clean VMs update from the previous release, from one about six months old, and from the oldest supported version.
- Change one byte in a staged artifact: the client refuses it and keeps running the old version.
- Cut the network and kill the process during download and during install. The next launch works.
- Rehearse the recovery on a private channel: publish a deliberately broken build at 10%, stop it, ship the higher version, and time the whole exercise.

## References

- [electron-builder auto update](https://www.electron.build/v26/docs/features/auto-update)
- [Sparkle: publishing an update](https://sparkle-project.org/documentation/publishing/)
- [Tauri updater](https://v2.tauri.app/plugin/updater/)
