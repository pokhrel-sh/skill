---
name: build-custom-linux-images-with-yocto-or-buildroot
description: Choose between Yocto and Buildroot and produce a reproducible, updatable embedded Linux image with your own board support and packages. Use when creating a product image, when a config change has no effect in Buildroot, when Yocto reports layer incompatibility or "S = WORKDIR/git" errors after an upgrade, or builds take hours. Not for the update mechanism itself; see implement-safe-firmware-updates.
license: MIT
metadata:
  subcategory: linux
  technologies: yocto, buildroot, bitbake, u-boot, linux
  stage: implement
  level: senior
  environment: embedded linux
  tools: bitbake, make, kas, qemu
  outputs: layer or external tree, image, sbom, build documentation
  related: implement-safe-firmware-updates, emulate-hardware-with-qemu, write-linux-kernel-modules, fit-firmware-in-constrained-memory, build-hardware-in-the-loop-rigs
  version: '1.0'
  provenance: original
---

# Build custom Linux images with Yocto or Buildroot

End state: one command on a clean machine produces the same image from pinned sources, and your changes live outside the upstream tree.

## Decisions

| | Buildroot | Yocto |
|---|---|---|
| Fits | One product, one or two boards, small team | Product families, several teams, packages updated in the field |
| Output | A root file system image | Images plus package feeds and an SDK |
| Rebuild after a change | Often a full `make clean all` | Incremental through shared state |
| First useful image | Hours | Days, with a longer learning curve |
| Vendor support | Some boards | Most silicon vendors ship a layer |

Pick the release by support window. Yocto LTS releases get four years of support: scarthgap (5.0) and wrynose (6.0) are LTS; 6.1 is not. A vendor layer pinned to an older release usually decides this for you.

## Workflow

1. **Boot the emulated target first** (`qemux86-64` or a `qemu_*_defconfig`). This separates host problems from board problems.
2. **Keep your work in its own tree.** Buildroot: a `BR2_EXTERNAL` directory with defconfig, overlay, packages and `post-build.sh`. Yocto: your own layer with a distro, a machine and an image recipe. Never edit upstream recipes; use `.bbappend`.
3. **Pin everything**: a commit per layer, through `kas` or `bitbake-setup`, and `SRCREV` hashes instead of `${AUTOREV}`. Mirror downloads (`BR2_DL_DIR`, `DL_DIR` plus own mirrors), since upstream tarballs disappear.
4. **Bring up in order**: bootloader over UART, kernel with device tree, an initramfs shell, then the real root file system.
5. **Harden**: read-only root, no default password, signed boot chain, separate data partition.
6. **Speed up**: shared `SSTATE_DIR` and `DL_DIR` for CI, `INHERIT += "rm_work"` when disk is short, `BR2_CCACHE=y` for Buildroot.

## Pitfalls

**Buildroot**

- It does not track dependencies between configuration and built files. Disabling a package leaves its files in `target/`. After such a change run `make clean`; for one package use `make PKG-dirclean` then `make`.
- `make menuconfig` edits only `.config`. Without `make savedefconfig` the change is lost to colleagues and CI.

**Yocto**

- `IMAGE_INSTALL:append = " foo"` needs the leading space. Without it the name fuses with the previous package and you get `Nothing RPROVIDES`.
- Overrides use a colon since honister (3.4). An old `do_install_append` is silently treated as an unrelated function.
- From 5.3, `S = "${WORKDIR}/git"` is an error: git sources unpack to the default `S`, so delete the line. The poky repository's master branch is also frozen; clone `bitbake`, `openembedded-core` and `meta-yocto` separately or use `bitbake-setup`.
- From 5.2, `debug-tweaks` is gone. Choose `allow-empty-password`, `allow-root-login` and similar features explicitly, and only in development images.
- `LAYERSERIES_COMPAT` edited to silence the warning hides real breakage. Read the migration notes instead.
- Unexpected values: `bitbake -e RECIPE | grep '^VAR='` shows the final value, and the lines above it show every file that set it.

## Verify

- Build twice from scratch in two containers with networking disabled after the fetch (`BB_NO_NETWORK = "1"`), then compare images.
- The board boots 100 times in a row from power-off, including with power cut during boot.
- `make legal-info` or the Yocto SPDX output lists each component and licence. Review GPLv3 entries before shipping.
- `buildhistory` or an image size diff in CI flags a package that crept in.
- `cat /etc/os-release` on the device identifies the exact commit it was built from.

## References

- [Yocto migration guides](https://docs.yoctoproject.org/migration-guides/index.html)
- [Yocto release process and LTS](https://docs.yoctoproject.org/dev/ref-manual/release-process.html)
- [Buildroot user manual](https://buildroot.org/downloads/manual/manual.html)
