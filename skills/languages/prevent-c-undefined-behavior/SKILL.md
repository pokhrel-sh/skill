---
name: prevent-c-undefined-behavior
description: 'Find and remove undefined behaviour in C code that works at -O0 but breaks under optimisation. Use when a null or overflow check seems to vanish, a release build misbehaves while debug is fine, UBSan prints "runtime error: signed integer overflow", or a compiler upgrade changes results. Not for heap corruption or leaks; see find-memory-bugs-with-sanitizers.'
license: MIT
metadata:
  subcategory: c
  technologies: c, gcc, clang
  stage: debug
  level: senior
  environment: any
  tools: clang, gcc, ubsan
  outputs: corrected code, sanitizer build in CI, documented dialect flags
  related: harden-c-builds-with-compiler-flags, find-memory-bugs-with-sanitizers, design-c-ownership-and-cleanup-conventions, fuzz-test-parsers-and-apis
  version: '1.0'
  provenance: original
---

# Prevent undefined behaviour in C

End state: arithmetic, aliasing and pointer checks are written so the optimiser cannot delete them, and CI fails on the first UBSan report.

## Discover

- Record compiler, version and flags for each shipped build. Search for `-fwrapv`, `-fno-strict-aliasing` and `-fno-delete-null-pointer-checks`: if present, the code already depends on a dialect, and one translation unit compiled without them is a latent bug.
- Reproduce at the failing `-O` level. If `-O1` works and `-O2` fails, rebuild with those three flags one at a time. The flag that "fixes" it names the class of UB; it is a diagnosis, not the repair.

## Workflow

1. **Build an instrumented binary that actually fails.** UBSan prints and carries on with exit status 0 unless told otherwise.

   ```bash
   clang -O1 -g -fsanitize=undefined,address -fno-sanitize-recover=all \
     -fno-omit-frame-pointer $SOURCES -o app_san
   ```

2. **Test before the operation, not after.** `if (x + 1 < x)` and `if (ptr + len < ptr)` are folded to false. Use `ckd_add` from C23 `<stdckdint.h>`, or `__builtin_add_overflow` on older GCC and Clang. For ranges compare lengths: `if (len > (size_t)(end - ptr))`.
3. **Check promotions around narrow unsigned types.** `uint16_t a, b; a * b` multiplies as `int` and overflows at 65535 * 65535. `u8 << 24` shifts into the sign bit. Cast one operand to `uint32_t` first.
4. **Replace pointer-cast type punning with `memcpy`** into a local of the target type. It compiles to a plain load, and also removes the misaligned access.
5. **Move null checks above the first use.** A dereference, or passing the pointer to a `nonnull` parameter, lets the compiler drop every later check.
6. **Run the same tests with a second compiler.** GCC and Clang exploit different UB.

## Decisions

| Situation | Do |
|---|---|
| Code you own | Fix the expression |
| Large legacy base relying on wraparound or punning | Set `-fwrapv -fno-strict-aliasing` project-wide, write down why, fix gradually |
| Suspected aliasing bug, clean UBSan | UBSan does not check aliasing; try Clang 20+ `-fsanitize=type`, or compare against `-fno-strict-aliasing` |

## Pitfalls

- **`memcpy(dst, NULL, 0)`** is undefined up to C23 and can delete a later `if (!src)`. C2y drafts define it, but deployed compilers and annotated headers may not agree. Guard on the length.
- **GCC 15 no longer zeroes a whole union for `{0}`**, only the first member. Use `{}` (C23), `memset`, or `-fzero-init-padding-bits=unions`.
- **`realloc(p, 0)`** became undefined in C23. Call `free` explicitly.
- **`isalpha(c)` with plain `char`** indexes out of bounds for bytes above 0x7F where `char` is signed. Cast to `unsigned char`.
- **Unsigned wraparound is defined**, so `-fsanitize=undefined` stays silent when `len - 1` becomes huge. Clang's separate `unsigned-integer-overflow` check finds it, with noise from hash code.

## Verify

- Add a test at each boundary you fixed (`INT_MAX`, zero length, highest shift count). It must abort on the old code in the instrumented build.
- Inspect the optimised output for a repaired check: `clang -O2 -S` should still contain the compare and branch.
- Run the fuzz corpus or the full test suite under `app_san` and require exit status 0.

## References

- [Clang UndefinedBehaviorSanitizer](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html)
- [GCC optimisation options, including -fstrict-aliasing](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html)
- [GCC 15 release changes](https://gcc.gnu.org/gcc-15/changes.html)
