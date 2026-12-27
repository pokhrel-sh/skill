---
name: reduce-cpp-compile-times
description: Measure where C++ build time goes, then cut header parsing, template instantiation and link cost in that order of evidence. Use when a full build takes tens of minutes, touching one header rebuilds everything, ccache hit rate is low, or linking dominates incremental builds. Not for language-neutral incremental build design; see reduce-incremental-build-times.
license: MIT
metadata:
  subcategory: cpp
  technologies: c++, clang, cmake, ninja, ccache
  stage: optimize
  level: senior
  environment: any
  tools: clang -ftime-trace, ClangBuildAnalyzer, ninja, ccache
  outputs: build time profile, header and instantiation fixes, before and after timings
  related: debug-cpp-template-and-concept-errors, reduce-incremental-build-times, configure-remote-build-caching, manage-cpp-abi-compatibility
  version: '1.0'
  provenance: original
---

# Reduce C++ compile times

End state: a recorded profile names the top headers and instantiations, and both the clean build and the "touch one header" build have before and after numbers.

## Workflow

1. **Time three scenarios separately**: a clean build, a one-line `.cpp` edit, and an edit to a widely included header. They have different fixes. Record `ninja -j` and disable ccache while measuring.
2. **Profile with Clang even if you ship with GCC.** `-ftime-trace` writes a JSON file beside each object; events under 500 microseconds are dropped unless `-ftime-trace-granularity` is lowered.

   ```bash
   cmake -B build-trace -G Ninja -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_CXX_FLAGS=-ftime-trace
   ClangBuildAnalyzer --start build-trace
   cmake --build build-trace
   ClangBuildAnalyzer --stop build-trace capture.bin
   ClangBuildAnalyzer --analyze capture.bin
   ```

   MSVC users have `vcperf` and C++ Build Insights.
3. **Compare frontend with backend totals.** Frontend-heavy means headers and templates; continue with steps 4 to 6. Backend-heavy usually means optimisation of large inlined code: look at `-O` levels in dev builds and at generated files.
4. **Fix the header at the top of the "expensive headers" list.** Cost is parse time multiplied by includers, so a cheap header included 900 times beats a slow one included twice. Forward-declare, move bodies into `.cpp`, and split "common.h".
5. **Cut repeated instantiations.** For a template that appears in many units, put `extern template class Foo<Bar>;` in the header and one explicit instantiation in a source file.
6. **Then apply blunt tools**: precompiled headers through `target_precompile_headers`, unity builds through `CMAKE_UNITY_BUILD`, and modules.
7. **Handle the link last**: a faster linker (`-fuse-ld=mold` or `lld`), `-gsplit-dwarf` to keep debug info out of the link, and shared libraries for development configurations only.

## Decisions

| Tool | Helps | Costs |
|---|---|---|
| Precompiled header | Clean and incremental, for stable third-party and standard headers | Any change in it rebuilds every user; hides missing includes |
| Unity build | Clean builds and CI | Worse one-file edits; clashes between anonymous namespaces and macros |
| ccache | Branch switching, CI | Nothing on a genuinely new edit |
| C++20 modules | Large stable interfaces | Needs CMake 3.28+, Ninja or Visual Studio, and recent compilers; the dependency scan is an extra step |

## Pitfalls

- **ccache with precompiled headers misses** until `sloppiness = pch_defines,time_macros` is set, with `-Xclang -fno-pch-timestamp` added for Clang. Check the reasons in `ccache -s -v`.
- **Different checkout paths defeat caching.** Set `base_dir`, and `hash_dir = false` if debug paths may be wrong.
- **Removing "unused" includes transitively** breaks other platforms. Apply include-what-you-use output in small batches with all targets built.
- **More `-j` can slow a build** once template-heavy units exhaust RAM and swap. Cap link jobs separately with a Ninja pool (`JOB_POOL_LINK`).
- **`-O0` on everything** may make tests slower than the time saved; try `-Og`, or optimise third-party code only.

## Verify

- Repeat the three timings on an idle machine at least three times and report medians.
- `ninja -d explain` on the header edit lists fewer rebuilt objects than before.
- One CI job builds with unity and precompiled headers disabled, so missing includes are still caught.

## References

- [Clang -ftime-trace](https://clang.llvm.org/docs/ClangCommandLineReference.html#cmdoption-clang-ftime-trace)
- [ClangBuildAnalyzer](https://github.com/aras-p/ClangBuildAnalyzer)
- [ccache manual: precompiled headers](https://ccache.dev/manual/latest.html#_precompiled_headers)
- [CMake C++ modules support](https://cmake.org/cmake/help/latest/manual/cmake-cxxmodules.7.html)
