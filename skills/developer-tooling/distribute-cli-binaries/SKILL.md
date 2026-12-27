---
name: distribute-cli-binaries
description: Ship prebuilt command-line binaries through GitHub Releases, Homebrew, npm and install scripts with checksums, signing and safe upgrades. Use when users report GLIBC_2.xx not found, "Killed 9" or "cannot be opened" on macOS, a postinstall download that never runs, or when setting up GoReleaser. Not for library packages; see publish-packages-to-npm-and-pypi.
license: MIT
metadata:
  subcategory: cli
  technologies: go, rust, homebrew, npm, github actions, goreleaser
  stage: release
  level: senior
  environment: ci
  tools: goreleaser, codesign, notarytool, gh, objdump
  outputs: release pipeline, platform matrix, install and upgrade instructions
  related: sign-and-notarize-macos-apps, sign-windows-binaries-and-build-msix, sign-artifacts-with-sigstore, publish-packages-to-npm-and-pypi, build-multi-architecture-images
  version: '1.0'
  provenance: original
---

# Distribute CLI binaries

End state: one tag produces verified binaries for each supported platform, every channel points at the same files, and the tool never fights the package manager that installed it.

## Workflow

1. **Fix the platform floor before building.** A dynamically linked Linux binary needs at least the glibc symbol versions it was linked with. Either link statically (`CGO_ENABLED=0` in Go, a `musl` target in Rust) or build on the oldest distribution you support. Confirm the floor from the artefact:

   ```bash
   objdump -T ./tool | grep -o 'GLIBC_[0-9.]*' | sort -Vu | tail -1
   ```

2. **Build once, publish many.** Channels reference release assets by URL and SHA-256. Rebuilding per channel gives users different binaries under one version.
3. **Sign for macOS.** Apple silicon refuses to run unsigned code. Linkers add an ad-hoc signature, but `strip` or patching afterwards invalidates it and the process dies with `Killed: 9`. Strip first, sign last. A Developer ID signature plus notarization is what satisfies Gatekeeper for files downloaded in a browser. A bare executable cannot be stapled, so first launch needs network; ship a `.pkg` or `.dmg` if offline installs matter.
4. **Publish checksums and provenance**, and document the check: `gh attestation verify ./tool.tar.gz --repo OWNER/REPO`.
5. **Wire up the channels below**, then test installs on clean machines before announcing.
6. **Make upgrades channel-aware.** A `self-update` command must detect a Homebrew, npm or distro path and print that manager's command instead of overwriting its file.

## Decisions

| Channel | What to know |
|---|---|
| Homebrew tap | Since Homebrew 6.0.0 non-official taps need explicit trust. Document the fully qualified `brew install OWNER/TAP/TOOL`, which trusts only that item. With `brew tap` and a short name, users must also run `brew trust` |
| GoReleaser to Homebrew | `brews` is deprecated since v2.10 in favour of `homebrew_casks`. `homebrew/cask` requires passing Gatekeeper checks, so plan for signing |
| Homebrew core | Expects open-source CLI tools as formulae built from source |
| npm | One package per platform with `os`, `cpu` and `libc` fields, listed as `optionalDependencies` of a thin launcher |
| Install script | Wrap everything in a function called on the last line, so a truncated download executes nothing |

## Pitfalls

- **npm `postinstall` downloaders no longer work by default.** npm 12 and current pnpm block dependency lifecycle scripts until the consuming project approves them, so the install "succeeds" and the command is missing. Use platform packages.
- **`npm ci` with a lockfile made on another OS** may lack your platform's optional package. The launcher should detect that and say how to fix it.
- **Overwriting a signed binary in place on macOS** can get the new version killed, because the kernel caches signature state for the existing file. Write to a temporary name and rename over the old one. On Windows, rename the running `.exe` aside first; it cannot be overwritten.
- **Users who fetched with `curl` never see Gatekeeper**, since only quarantine-aware apps set the attribute. Your own testing by `curl` proves nothing about browser downloads.
- **Alpine users get "not found" for a file that exists.** The missing piece is the glibc loader named inside the binary.

## Verify

- In containers of the oldest supported Debian or RHEL and of Alpine, download the released asset and run `tool --version`.
- On macOS, download through a browser, then run `spctl -a -vvv -t install ./tool` and `codesign --verify --strict --verbose=2 ./tool`.
- Install through each channel, then upgrade from the previous release through the same channel.
- Corrupt one byte of an archive and confirm the install script refuses it.

## Rollback

Do not replace assets under an existing version; caches and checksums will disagree. Publish a higher patch version with the previous code and point every channel at it.

## References

- [Homebrew tap trust](https://docs.brew.sh/Tap-Trust)
- [GoReleaser deprecations](https://goreleaser.com/deprecations/)
- [Apple: notarizing macOS software](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
- [GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
