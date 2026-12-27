---
name: sign-windows-binaries-and-build-msix
description: Authenticode-sign Windows executables and installers, plan for SmartScreen reputation, and build MSIX packages whose publisher and updates stay consistent. Use when users see "Windows protected your PC", signtool fails with 0x8007000B, signatures expire with the certificate, EV pricing is being debated, or an MSIX update installs side by side.
license: MIT
metadata:
  subcategory: distribution
  technologies: signtool, msix, azure artifact signing
  stage: release
  level: mid
  environment: windows
  tools: signtool, makeappx
  outputs: signed binaries, msix package, signing pipeline, renewal calendar
  related: sign-and-notarize-macos-apps, implement-desktop-auto-updates, manage-certificate-lifecycle, build-winui-and-wpf-applications, sign-artifacts-with-sigstore
  version: '1.0'
  provenance: original
---

# Sign Windows binaries and build MSIX

End state: every executable file you ship carries a timestamped signature from one stable publisher identity, and package updates replace the old version.

## Decisions

| Situation | Choose |
|---|---|
| New app, Store acceptable | MSIX in the Microsoft Store, which re-signs it; no certificate and no SmartScreen prompt |
| Direct download, organisation in the US, Canada, EU or UK, or an individual in the US or Canada | Azure Artifact Signing (formerly Trusted Signing), no hardware token |
| Direct download elsewhere | OV certificate with a cloud HSM offering that CI can use |
| Managed company devices only | Private CA trusted through Intune or Group Policy |

Do not buy EV to silence SmartScreen. Microsoft removed the instant bypass in 2024, and EV files now build reputation like OV ones. Eligibility and pricing change, so check the options page first.

## Workflow

1. **Sign inner files before packaging**: your EXE and DLL files, then the uninstaller, then the installer. Leave third-party DLLs that already have a valid signature alone.
2. **Always set digest and RFC 3161 timestamp options.**

   ```text
   signtool sign /fd SHA256 /tr http://TIMESTAMP_SERVER /td SHA256 /sha1 CERT_THUMBPRINT app.exe
   ```

   `/t` is the legacy protocol. The timestamp is mandatory in practice: Artifact Signing certificates are valid for only 72 hours, and without one the signature dies with them.
3. **Keep one identity across releases.** SmartScreen scores the file hash and the publisher. A new hash starts at zero, and only a stable, reputable publisher carries trust to the next version.
4. **For MSIX, match the publisher exactly.** `Publisher` in `Identity` must equal the certificate's subject string, including order and spacing. A mismatch is the usual cause of `0x8007000B` from signtool.
5. **Treat `Name` and `Publisher` as permanent.** The package family name contains a hash of the publisher, so changing either yields a different app: a side-by-side install, a new data location and broken updates. If a legal name change forces it, use the persistent identity mechanism for MSIX and test it before the old certificate expires.
6. **Increase the four-part version every build**, keeping the last part at `0` for the Store.
7. **Renew on a calendar.** Code signing certificates issued since 1 March 2026 last at most 460 days, so the old three-year habit fails. Alert at 60 days.

## Pitfalls

- **Modifying a file after signing**: stamping resources, compressing with a packer, or a CDN that rewrites content. Sign last and publish hashes.
- **Private keys in CI variables.** Publicly trusted code signing keys must be on certified hardware or a cloud HSM since June 2023, so an exported PFX for such a certificate should not exist. Allow signing only from protected release branches.
- **Expecting MSIX to behave like an MSI.** The install directory is read-only and AppData writes are redirected, so apps that write next to their EXE fail at first save.
- **Unsigned helper scripts and DLLs.** Smart App Control on Windows 11 evaluates every executable file, not just the downloaded one.
- **Assuming a submission will speed up reputation.** There is no manual review route for consumer SmartScreen; warn early adopters and show the publisher name they should see.

## Verify

- `signtool verify /pa /all /v FILE` succeeds for each file in the *installed* directory, and the output shows a timestamp.
- Set a VM's clock two years ahead and verify again; timestamped signatures still pass.
- Install version N, create data, install N+1. One entry exists in Installed apps and the data is present.
- Download through a browser to a clean Windows 11 VM so the mark of the web is applied, then run it and record what the user sees.

## References

- [Code signing options for Windows developers](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options)
- [SmartScreen reputation](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)
- [SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool)
- [CA/Browser Forum code signing requirements](https://cabforum.org/working-groups/code-signing/requirements/)
