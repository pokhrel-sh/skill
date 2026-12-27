---
name: design-stable-c-abi-libraries
description: Design a C interface for a shared library that can gain features for years without breaking compiled callers, whatever language is behind it. Use when publishing a .so, .dylib or .dll with a plugin or SDK boundary, wrapping C++ or Rust for others, adding a field to a public struct, or bumping a SONAME. Not for keeping C++ class layouts compatible; see manage-cpp-abi-compatibility.
license: MIT
metadata:
  subcategory: native
  technologies: c, c++, rust, elf, windows
  stage: design
  level: senior
  environment: any
  tools: abidiff, nm
  outputs: public header, ABI policy, CI compatibility check
  related: manage-cpp-abi-compatibility, control-symbol-visibility-and-linking, bind-native-libraries-with-ffi, inspect-elf-macho-and-pe-binaries, design-c-ownership-and-cleanup-conventions
  version: '1.0'
  provenance: original
---

# Design stable C ABI libraries

End state: a header that exposes only functions, opaque handles and versioned structs; a written rule for what counts as a break; and a CI job that compares each build with the last release.

## Workflow

1. **Hide everything behind opaque handles.** `typedef struct engine engine;` with create and destroy functions. Its size and layout can then change freely.
2. **Make option structs extensible** by putting the caller's size first:

   ```c
   typedef struct engine_options {
     uint32_t struct_size;       /* caller sets sizeof(engine_options) */
     uint32_t flags;             /* unknown bits are rejected */
     uint64_t cache_bytes;       /* 0 means default */
     /* v1.3: */ const char *trace_path;
   } engine_options;
   ```

   The library copies `min(struct_size, sizeof mine)` over a defaulted local struct. If the caller's struct is *larger*, check that the extra bytes are zero and fail otherwise, so a new option never gets ignored by an old library. Append fields only. Do not fill tail padding with a new field: old callers left garbage there.
3. **Use fixed-width types.** Avoid `long` (32-bit on Windows, 64-bit on Linux and macOS), `time_t` and `off_t` (their size depends on build macros on 32-bit targets), bit-fields, `long double` and `wchar_t`. Pass enums as `int32_t`, since a compiler may choose a smaller type for them.
4. **Return errors as codes**, with details fetched per handle or per thread. No exception, panic or `longjmp` may cross the boundary: catch all at every entry point.
5. **Whoever allocates frees.** On Windows each module can have its own CRT heap, so `free()` on your pointer corrupts memory. Provide `engine_free_string()`. For the same reason never pass `FILE*` or a file descriptor number across it.
6. **Give callbacks a `void *user_data`**, and document the calling thread, re-entrancy, and whether the callback may destroy the handle.
7. **Version it.** Export `engine_version()` at run time as well as a macro. On ELF set a SONAME with the major number only (`libengine.so.2`) and change it only for a break; on macOS set `-compatibility_version`.
8. **Export only this API**, prefixed, with an explicit list.

## What breaks callers

| Change | Compatible? |
|---|---|
| New function; new field at the end of a sized struct | Yes |
| New enum value | Yes if only passed *in*; returning it to old callers can hit a `switch` without default |
| Adding a parameter, even a "defaulted" one | No. Add `engine_open2` |
| Changing `int` to `int64_t` in a return value | No, even though it seems to work on 64-bit registers |
| Changing the value of a macro or inline function in the header | Yes at link time, but old callers keep the old behaviour forever |
| Larger struct that callers allocate or put in arrays | No |

## Pitfalls

- Inline functions and macros in the header freeze internals into customers' binaries. Keep logic out of the header.
- `bool` is fine from C99 on, but a foreign caller that passes a byte other than 0 or 1 is undefined behaviour in C++ and Rust. Accept `int32_t` or `uint8_t`.
- An exported global variable gets copied into the executable on ELF (copy relocation), so growing it later breaks. Export a getter.
- `dlclose` with your threads or TLS destructors still active crashes later. Provide a shutdown function, or document that unloading is unsupported.
- Windows x86 (32-bit) needs an explicit calling convention macro in every prototype and callback type.

## Verify

- Run a test program compiled against the **oldest supported header** and link it with today's library in CI.
- `abidiff old/libengine.so new/libengine.so` with debug info. Its exit status is a bit field: 4 means ABI changed, 8 means incompatible. Fail on 8 and review 4.
- `nm -D --defined-only libengine.so` lists exactly the intended names.
- Compile the header alone as C99 and as C++, with `-Wall -Wpadded`, to expose hidden padding.

## References

- [abidiff](https://sourceware.org/libabigail/manual/abidiff.html)
- [KDE: binary compatibility issues with C++](https://community.kde.org/Policies/Binary_Compatibility_Issues_With_C%2B%2B)
- [Microsoft: potential errors passing CRT objects across DLL boundaries](https://learn.microsoft.com/en-us/cpp/c-runtime-library/potential-errors-passing-crt-objects-across-dll-boundaries)
