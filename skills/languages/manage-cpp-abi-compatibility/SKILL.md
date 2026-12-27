---
name: manage-cpp-abi-compatibility
description: Keep a C++ shared library binary-compatible across releases and diagnose mismatches between toolchains. Use when an app crashes after only the .so or DLL was upgraded, the linker reports undefined references containing std::__cxx11, a virtual method or member is being added to a public class, or a SONAME bump is debated. Not for C interfaces; see design-stable-c-abi-libraries.
license: MIT
metadata:
  subcategory: cpp
  technologies: c++, elf, libstdc++, msvc
  stage: maintain
  level: senior
  environment: any
  tools: abidiff, nm, readelf
  outputs: ABI diff report, compatibility verdict, versioning decision
  related: design-stable-c-abi-libraries, control-symbol-visibility-and-linking, prevent-breaking-changes-in-public-apis, inspect-elf-macho-and-pe-binaries, apply-cpp-raii-and-smart-pointer-ownership
  version: '1.0'
  provenance: original
---

# Manage C++ ABI compatibility

End state: each release has a machine-checked ABI verdict against the previous one, and incompatible changes ship only with a new SONAME.

## Workflow

1. **Build old and new with identical toolchain and `-g`.** Without debug info `abidiff` sees only symbol names and misses layout changes, which are the ones that segfault.

   ```bash
   abidiff --headers-dir1 old/include --headers-dir2 new/include \
     old/libfoo.so new/libfoo.so
   echo "status $?"
   ```

   The exit status is a bit field: 1 tool error, 2 usage error, 4 ABI changed, 8 changed incompatibly. Status 4 alone needs human review; 12 is a definite break.
2. **Classify the change.**

   | Change | Old binaries |
   |---|---|
   | New non-virtual member function or free function | Safe |
   | New data member, reordered members, changed base | Break: clients embed the size |
   | New virtual function, even at the end | Breaks if clients can derive from the class |
   | Changed inline function body | Old copies stay in clients; both versions must coexist |
   | New parameter with a default value | Break: the old mangled symbol disappears, although source still compiles |
   | `noexcept` in a function-pointer parameter (C++17) | Break: it is part of the type and the mangling |
   | New enumerator | Safe if the underlying type is fixed |

3. **Choose the escape route.** Add an overload in place of changing a signature. Put state behind a pimpl. Version types with an inline namespace so mismatches fail at link time, not at run time.
4. **Bump the SONAME** when a break is intended, and let both libraries be installed side by side.
5. **Reduce the surface**: compile with `-fvisibility=hidden` and export explicitly. Symbols nobody can link to cannot break.

## Diagnose toolchain mismatches

- **`undefined reference to foo(std::__cxx11::basic_string...)`**: one side was built with `_GLIBCXX_USE_CXX11_ABI=0`. The macro must match in every object that exchanges `std::string` or `std::list`. Compare with `nm -DC`.
- **`version 'GLIBCXX_3.4.x' not found`**: the build machine has a newer libstdc++ than the target. Build on the oldest supported distribution.
- **MSVC**: toolsets from Visual Studio 2015 onward interoperate, provided the final link uses a toolset at least as new as every input. Objects compiled with `/GL` are excluded from that promise, and Debug and Release runtimes never mix.

## Pitfalls

- **An exception that is thrown but not caught across a library boundary** often means its typeinfo is hidden. Export exception classes explicitly, with an out-of-line virtual destructor.
- **`std` types in the public interface** tie clients to your standard library and its debug settings; `_GLIBCXX_DEBUG` changes container layouts.
- **Feature macros in public headers** that alter members create different layouts within one version. Generate a config header at build time instead.
- **Suppressions hide real breaks.** Scope each `abidiff` suppression to a named type with a reason, never to a whole file.

## Verify

- Run the *previous* release's compiled test suite against the new library through `LD_LIBRARY_PATH`. Recompiling the tests proves nothing here.
- CI stores `abidw` output for the last release and compares each merge against it.
- `readelf -d libfoo.so` shows the intended SONAME, and `nm -DC --defined-only` lists only the planned exports.

## References

- [libabigail abidiff manual](https://sourceware.org/libabigail/manual/abidiff.html)
- [libstdc++ dual ABI](https://gcc.gnu.org/onlinedocs/libstdc++/manual/using_dual_abi.html)
- [KDE binary compatibility rules for C++](https://community.kde.org/Policies/Binary_Compatibility_Issues_With_C%2B%2B)
- [MSVC binary compatibility between versions](https://learn.microsoft.com/en-us/cpp/porting/binary-compat-2015-2017)
