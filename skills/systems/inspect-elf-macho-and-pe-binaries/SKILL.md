---
name: inspect-elf-macho-and-pe-binaries
description: Answer questions about a compiled binary (architecture, dependencies, minimum OS or glibc, exports, hardening, symbols, size, signature) with the right tool per format. Use when a program says No such file or directory although it exists, GLIBC_2.xx not found, bad CPU type, wrong architecture, or when checking a release artifact. Not for changing exports; see control-symbol-visibility-and-linking.
license: MIT
metadata:
  subcategory: native
  technologies: elf, mach-o, pe
  stage: discover
  level: mid
  environment: any
  tools: readelf, objdump, otool, dyld_info, dumpbin
  outputs: binary report, release checks
  related: control-symbol-visibility-and-linking, harden-c-builds-with-compiler-flags, debug-native-crashes-from-core-dumps, design-stable-c-abi-libraries, shrink-rust-build-times-and-binaries
  version: '1.0'
  provenance: original
---

# Inspect ELF, Mach-O and PE binaries

End state: the question is answered from the file itself, without running it, and the same check guards release artifacts in CI.

## Workflow

1. Identify the format with `file BINARY`. PIE executables are described as "pie executable" or "shared object", so do not infer "library" from that.
2. Ask the question with the matching command:

   | Question | ELF | Mach-O | PE |
   |---|---|---|---|
   | Architecture | `readelf -h` | `lipo -archs` | `dumpbin /headers` |
   | Direct dependencies | `readelf -d` (`NEEDED`) | `otool -L` | `dumpbin /dependents` |
   | Search paths | `readelf -d` (`RUNPATH`) | `otool -l`, `LC_RPATH` | not stored |
   | Exports | `nm -D --defined-only` | `dyld_info -exports` | `dumpbin /exports` |
   | Imports | `nm -D --undefined-only` | `dyld_info -imports` | `dumpbin /imports` |
   | Minimum system | highest `GLIBC_` version | `otool -l`, `LC_BUILD_VERSION` `minos` | subsystem version in headers |
   | Match with debug info | `readelf -n`, build ID | `dwarfdump --uuid` | PDB GUID and age |
   | Sections and size | `readelf -SW`, `bloaty` | `size -m` | `dumpbin /summary` |

   `llvm-readobj`, `llvm-objdump` and `llvm-nm` read all three formats on any host, which is convenient in cross-platform CI.

3. Do not use `ldd` on untrusted files: it may run the program's loader. `readelf -d` or `objdump -p` lists the same direct dependencies safely.

## Common symptoms

- **"No such file or directory" for a file that exists**: the *interpreter* is missing. `readelf -l BINARY | grep interpreter` shows, say, `/lib64/ld-linux-x86-64.so.2`, which Alpine (musl) lacks. Build for musl, link statically, or use a glibc image.
- **`version 'GLIBC_2.38' not found`**: list what is needed and by which symbol:

  ```bash
  objdump -T BINARY | grep -oE 'GLIBC_[0-9.]+' | sort -Vu | tail -1
  objdump -T BINARY | grep GLIBC_2.38
  ```

  Building on a newer system is the cause. Build in an older distribution image; there is no compiler switch for a lower glibc in GCC (`zig cc -target x86_64-linux-gnu.2.28` offers one).
- **`Exec format error`** or **`Bad CPU type in executable`**: wrong architecture, or a missing slice in a universal binary.
- **`Library not loaded: @rpath/...`**: compare `LC_RPATH` entries with the bundle layout.
- **System dylib missing on disk on macOS**: since Big Sur they live only in the dyld shared cache. `ls` fails, although `dyld_info` and `dlopen` work.
- **Killed immediately on Apple silicon**: the signature is broken. Every arm64 binary needs at least an ad hoc signature. Check with `codesign -v -vv`, and re-sign after any byte is edited or `strip` is run on a properly signed file.

## Hardening check

For ELF confirm: type `DYN` (PIE), `GNU_STACK` without `E`, `GNU_RELRO` present together with `BIND_NOW` (full RELRO), and no `TEXTREL`. For PE, `dumpbin /headers` should list Dynamic base, NX compatible, High Entropy VA and Control Flow Guard. The `checksec` script summarises the ELF part.

## Pitfalls

- `strings` and `nm` on a stripped binary show little, but dynamic symbols always remain; use `nm -D`.
- `NEEDED` lists direct dependencies only, and libraries loaded through `dlopen` appear nowhere except perhaps as strings.
- Offsets in a file and addresses in memory differ. To map a crash address, subtract the load base from `/proc/PID/maps`, then add the segment's virtual address.
- `otool -L` prints a library's own install name as its first line. That is not a dependency.
- Go and Rust binaries carry version data that is easier to read with `go version -m` and, where embedded, `cargo auditable` information.

## Verify

- Run the artifact in the oldest supported OS image, not only on the build host.
- In CI, assert the maximum `GLIBC_` version or `minos`, the dependency allow-list, the presence of a build ID, and that debug files with the same ID were archived.

## References

- [readelf(1)](https://man7.org/linux/man-pages/man1/readelf.1.html)
- [elf(5)](https://man7.org/linux/man-pages/man5/elf.5.html)
- [Microsoft PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)
- [dumpbin reference](https://learn.microsoft.com/en-us/cpp/build/reference/dumpbin-reference)
