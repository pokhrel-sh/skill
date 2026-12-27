---
name: control-symbol-visibility-and-linking
description: Fix and design symbol export, library search paths and static versus dynamic linking on Linux, macOS and Windows. Use for undefined reference or symbol lookup error, cannot open shared object file, Library not loaded @rpath, two copies of OpenSSL or protobuf clashing in one process, or a plugin that exports too much. Not for reading unknown binaries; see inspect-elf-macho-and-pe-binaries.
license: MIT
metadata:
  subcategory: native
  technologies: elf, mach-o, pe, gcc, clang
  stage: implement
  level: senior
  environment: any
  tools: nm, readelf, otool, ld
  outputs: export list, link configuration, CI symbol check
  related: inspect-elf-macho-and-pe-binaries, design-stable-c-abi-libraries, manage-cpp-abi-compatibility, reduce-cpp-compile-times, shrink-rust-build-times-and-binaries
  version: '1.0'
  provenance: original
---

# Control symbol visibility and linking

End state: each shared library exports only its public API, resolves its private dependencies to its own copies, and is found at run time without `LD_LIBRARY_PATH`.

## Workflow

1. **Hide by default**: compile with `-fvisibility=hidden -fvisibility-inlines-hidden` and mark the API with `__attribute__((visibility("default")))`, or `__declspec(dllexport)` on Windows.
2. **Hide what static libraries bring in.** The compile flag does not affect prebuilt `.a` files, whose symbols are re-exported from your library:

   | Linker | Setting |
   |---|---|
   | GNU ld, lld | `-Wl,--exclude-libs,ALL`, or better a version script |
   | Apple ld | `-Wl,-exported_symbols_list,exports.txt` (names carry a leading `_`) |
   | MSVC | Only `dllexport` or `.def` entries are exported anyway |

   ```text
   ENGINE_2 {
     global: engine_*;
     local: *;
   };
   ```

3. **Fail at link time, not load time**: add `-Wl,-z,defs` on Linux. Shared libraries otherwise link happily with undefined symbols. macOS already refuses them.
4. **Set search paths relative to the file**: `-Wl,-rpath,'$ORIGIN/../lib'` on Linux; on macOS an install name of `@rpath/libx.dylib` and `-rpath @loader_path/../lib` in the consumer. Quote `$ORIGIN`, or the shell or make eats it.
5. **Pin private calls to yourself**: `-Wl,-Bsymbolic-functions` binds the library's own function references locally.

## Why the wrong copy is called

ELF has one flat lookup scope. The first definition in load order wins, starting with the executable, so a plugin's own `SSL_read` loses to the host's. Remedies, best first: hide the bundled copy's symbols (step 2); rename them with a prefix; link both to the same shared version. `RTLD_DEEPBIND` is a last resort and conflicts with sanitizers and malloc replacement. macOS uses two-level namespaces, which record the library for each symbol, so this clash is mostly a Linux problem that a Mac test never shows.

## Debugging

```bash
LD_DEBUG=libs,bindings LD_DEBUG_OUTPUT=ld.log ./app
grep -h 'SSL_read' ld.log.*
```

`bindings` names the file that each symbol was bound to. On macOS use `DYLD_PRINT_LIBRARIES=1` and `DYLD_PRINT_SEARCHING=1`; both are ignored for hardened-runtime and system binaries.

- `undefined reference` though the archive is on the command line: GNU ld reads archives once, left to right. Put `-lfoo` **after** the objects that need it, or use `--start-group`.
- `undefined symbol` with a mangled name at run time: compare `c++filt` output. `std::__cxx11` in one and not in the other is a `_GLIBCXX_USE_CXX11_ABI` mismatch.
- A library is found by the executable but not by its dependency: `DT_RUNPATH`, the default from most distributions' linkers, does **not** apply to dependencies of dependencies. Give each library its own runpath, or use `-Wl,--disable-new-dtags` for the inheriting `DT_RPATH`.

## Pitfalls

- Exceptions and `dynamic_cast` across libraries need the type's `typeinfo` to be visible. A thrown class hidden in both libraries becomes two types, and `catch` misses it, notably on macOS.
- Two static copies of a library with global state (protobuf, logging, OpenMP) are two sets of globals, even when no symbol clashes.
- `STB_GNU_UNIQUE` symbols, produced by GCC for inline statics and templates, make `dlclose` a no-op. Build plugins with `-fno-gnu-unique` if they must unload.
- Static glibc breaks `getaddrinfo`, NSS and `iconv`, which load modules at run time. For one-file binaries use musl.
- `--as-needed`, the default on Debian and Ubuntu toolchains, drops libraries used only through static constructors.

## Verify

- Compare `nm -D --defined-only lib.so | awk '{print $NF}'` with a committed list in CI, so new exports need review.
- Run the program after moving the install directory, with `LD_LIBRARY_PATH` unset.
- Load the plugin into a host that links a *different* version of the bundled library, and confirm through `LD_DEBUG=bindings` that each side binds to its own.

## References

- [ld.so(8)](https://man7.org/linux/man-pages/man8/ld.so.8.html)
- [GCC wiki: Visibility](https://gcc.gnu.org/wiki/Visibility)
- [GNU ld version scripts](https://sourceware.org/binutils/docs/ld/VERSION.html)
- [Apple: Overview of dynamic libraries](https://developer.apple.com/library/archive/documentation/DeveloperTools/Conceptual/DynamicLibraries/100-Articles/OverviewOfDynamicLibraries.html)
