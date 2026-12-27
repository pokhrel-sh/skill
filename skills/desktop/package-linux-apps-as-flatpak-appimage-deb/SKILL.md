---
name: package-linux-apps-as-flatpak-appimage-deb
description: Choose and build Linux desktop packages that run beyond the build machine, covering glibc baselines, sandbox permissions, desktop metadata and repository updates. Use when a binary fails with "version GLIBC_2.xx not found", an AppImage says "AppImages require FUSE to run", a Flatpak cannot see files, or an icon and launcher do not appear.
license: MIT
metadata:
  subcategory: distribution
  technologies: flatpak, appimage, deb, linux
  stage: release
  level: mid
  environment: linux
  tools: flatpak-builder, dpkg-deb, lintian, appstreamcli
  outputs: package manifests, desktop and appstream metadata, clean-vm test matrix
  related: implement-desktop-auto-updates, register-file-associations-and-deep-links, choose-desktop-application-framework, sign-artifacts-with-sigstore
  version: '1.0'
  provenance: original
---

# Package Linux apps as Flatpak, AppImage or deb

End state: one primary format users can install and update, tested on machines that resemble theirs, with correct launcher, icon and file associations.

## Decisions

| | Flatpak | AppImage | deb plus apt repository |
|---|---|---|---|
| Choose when | GUI app for many distributions, sandboxing acceptable | Portable single file, no install rights, quick betas | Debian and Ubuntu fleets, system integration, services, CLI tools |
| Updates | Repository such as Flathub | Your own updater | `apt upgrade` through your repository |
| Host dependency risk | Lowest, the runtime is pinned | High, uses the host's glibc and drivers | Tied to each release's libraries |
| Awkward for | Dev tools that must run host programs | Integration with menus, SELinux or locked-down hosts | Every other distribution family |

Ship one well, then add others on demand. Three half-tested formats generate more support work than one.

## Workflow

1. **Set the glibc floor.** Build native code on the oldest distribution you support, in a container. Check the result; this prints the newest symbol version required:

   ```bash
   objdump -T "$BINARY" | grep -o 'GLIBC_[0-9.]*' | sort -Vu | tail -1
   ```

2. **Write the metadata once for all formats**: a reverse-DNS app ID used unchanged for the `.desktop` file, icon name and AppStream `metainfo.xml`. Validate with `desktop-file-validate` and `appstreamcli validate`. When the running window's app ID or `WM_CLASS` does not match, docks show a generic second icon; set `StartupWMClass` where needed.
3. **Flatpak**: the build sandbox has no network, so pre-declare every dependency with checksums using the flatpak-builder-tools generators for npm, cargo or pip. Grant `--socket=wayland` together with `--socket=fallback-x11`, plus `--share=ipc` and `--device=dri`. Avoid `--filesystem=home`; file dialogs go through the portal and need no permission.
4. **AppImage**: bundle everything except glibc, graphics drivers and libraries on the project's exclude list. Use a runtime that does not need `libfuse2`, since Ubuntu 22.04 and later do not install it. Users who are stuck can run with `--appimage-extract`.
5. **deb**: compute dependencies with `dpkg-shlibdeps` instead of listing them by hand, keep maintainer scripts idempotent, and never write under `/home`. Run `lintian`.
6. **Publish an apt repository with a scoped key**: install the key to `/etc/apt/keyrings/` and reference it with `Signed-By`. `apt-key` is gone from current Debian and Ubuntu, and a key in the global trust store could sign packages for any repository.

## Pitfalls

- **Bundling `libstdc++` or Mesa pieces in an AppImage** works on your machine and breaks GPU drivers on newer hosts, which need the host's newer version.
- **Electron and Chromium apps fail to start on Ubuntu 23.10 and later** outside packages that install an AppArmor profile, because unprivileged user namespaces are restricted. Ship a profile in the deb. Adding `--no-sandbox` removes the renderer's main protection.
- **Opened files look like `/run/user/1000/doc/...` in Flatpak.** The document portal exposes only that file, so sibling lookups such as sidecar metadata fail. Ask for the folder instead.
- **Config marked as conffile and also edited by the app** triggers prompts on every upgrade. Keep generated settings in `/var/lib` or the user's config directory.
- **Icons missing until logout** when caches were not refreshed; packages should rely on distribution triggers rather than call cache tools themselves.

## Verify

- Start the package on a fresh VM of the oldest and newest supported releases, on both Wayland and X11, and on NVIDIA and Mesa drivers if you render on the GPU.
- Install, upgrade from the previous version, remove and purge. No files remain outside user data.
- `flatpak info --show-permissions APP_ID` lists only what you can justify to a reviewer.
- Open a file by double-click from the file manager in each format.

## References

- [Flatpak sandbox permissions](https://docs.flatpak.org/en/latest/sandbox-permissions.html)
- [AppImage and FUSE](https://docs.appimage.org/user-guide/troubleshooting/fuse.html)
- [Debian policy: maintainer scripts](https://www.debian.org/doc/debian-policy/ch-maintainerscripts.html)
- [AppStream metainfo quickstart](https://www.freedesktop.org/software/appstream/docs/chap-Quickstart.html)
