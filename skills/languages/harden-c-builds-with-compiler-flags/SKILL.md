---
name: harden-c-builds-with-compiler-flags
description: Turn on compiler and linker mitigations for C and C++ binaries and prove they reached the shipped artifact. Use when a security review asks for RELRO, PIE, stack canaries, FORTIFY_SOURCE or CET, when checksec shows "Partial RELRO" or "NX disabled", or when choosing production CFLAGS. Not for finding the bugs themselves; see find-memory-bugs-with-sanitizers.
license: MIT
metadata:
  subcategory: c
  technologies: c, c++, gcc, clang, binutils
  stage: release
  level: mid
  environment: linux
  tools: gcc, clang, readelf, checksec
  outputs: hardened flag set, binary verification step in CI
  related: prevent-c-undefined-behavior, find-memory-bugs-with-sanitizers, inspect-elf-macho-and-pe-binaries, control-symbol-visibility-and-linking
  version: '1.0'
  provenance: original
---

# Harden C builds with compiler flags

End state: the release build uses a deliberate mitigation set, and CI inspects the final binary because flags get lost between the build file and the link.

## Workflow

1. **Inspect what ships today**, not the Makefile.

   ```bash
   readelf -W -l "$BIN" | grep -E 'GNU_STACK|GNU_RELRO'
   readelf -W -d "$BIN" | grep -E 'BIND_NOW|FLAGS_1'
   readelf -W -n "$BIN" | grep -iE 'IBT|SHSTK|BTI|PAC'
   nm -D "$BIN" | grep -E '__stack_chk_fail|_chk@'
   ```

2. **Apply the base set** to compile and link steps alike.

   ```text
   -O2 -g -Wall -Wformat=2 -Werror=format-security
   -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=3
   -fstack-protector-strong -fstack-clash-protection
   -fstrict-flex-arrays=3 -ftrivial-auto-var-init=zero
   -fPIE -pie
   -Wl,-z,relro -Wl,-z,now -Wl,-z,noexecstack
   ```

   Add `-fcf-protection=full` on x86-64 or `-mbranch-protection=standard` on AArch64. For C++, add `-D_GLIBCXX_ASSERTIONS`, or `-D_LIBCPP_HARDENING_MODE=_LIBCPP_HARDENING_MODE_FAST` with libc++ 18+.
3. **Check the minimums**: `_FORTIFY_SOURCE=3` needs GCC 12 or Clang 9 plus a glibc that implements it (2.34+); `-fstrict-flex-arrays` needs GCC 13 or Clang 16; `-ftrivial-auto-var-init` needs GCC 12 or Clang 8.
4. **Roll out strict flexible arrays separately.** Structures ending in `data[1]` or `data[0]` start aborting under fortify, because the compiler now believes the declared size. Convert them to `data[]`.
5. **Benchmark hot paths** after `-ftrivial-auto-var-init`. Large stack buffers in tight loops pay for the fill; exempt one with `__attribute__((uninitialized))` and a comment.

## Decisions

- **GCC 14+ on GNU/Linux only:** `-fhardened` is a shorter umbrella. Its contents vary by release (`gcc --help=hardened` prints them), and any explicit flag wins, so a leftover `-fstack-protector` silently downgrades the strong variant. Keep `-Whardened` visible.
- **Shared libraries** take `-fPIC -shared` in place of `-fPIE -pie`. Add `-Wl,-z,nodlopen` only to objects that are never loaded as plugins.
- **Sanitizer builds are a separate configuration.** FORTIFY conflicts with AddressSanitizer interception, and automatic zeroing hides uninitialised reads from MemorySanitizer and Valgrind. Never ship ASan as a mitigation.

## Pitfalls

- **One assembly file can undo the binary.** A `.s` object without a `.note.GNU-stack` section makes the whole stack executable; one object lacking the CET property note clears IBT and SHSTK for the final link. Binutils 2.39+ warns about the first case at link time; the `readelf` checks catch both.
- **FORTIFY without optimisation does nothing** beyond a warning, so a debug-flavoured release is unprotected.
- **Distribution compilers predefine `_FORTIFY_SOURCE`.** Omit the `-U` and you get a redefinition warning, or a build failure under `-Werror`.
- **RELRO without `now` is partial**: the PLT section of the GOT stays writable.
- **A global `-Werror` breaks `configure` probes**, which then disable features quietly. Add it after configuration.

## Verify

- `GNU_STACK` shows `RW` without `E`, `GNU_RELRO` exists, `BIND_NOW` or `NOW` is set, and the ELF type is `DYN` for executables.
- Fail CI if any of those regress on the packaged binary, after stripping.
- A test program that overruns a heap buffer through `memcpy` with a run-time size terminates with "buffer overflow detected".

## References

- [OpenSSF compiler options hardening guide](https://best.openssf.org/Compiler-Hardening-Guides/Compiler-Options-Hardening-Guide-for-C-and-C++.html)
- [GCC instrumentation options](https://gcc.gnu.org/onlinedocs/gcc/Instrumentation-Options.html)
- [Fortification in the glibc manual](https://sourceware.org/glibc/manual/latest/html_node/Source-Fortification.html)
