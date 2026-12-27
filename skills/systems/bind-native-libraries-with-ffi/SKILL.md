---
name: bind-native-libraries-with-ffi
description: Call C libraries from Python, Go, Rust, Java or Node through ctypes, cffi, cgo, bindgen, the Java FFM API or Node-API with correct types, lifetimes and threading. Use when a binding segfaults, a returned pointer is truncated, a callback crashes after garbage collection, variadic calls print garbage on Apple silicon, or errno is wrong. Not for designing the C side; see design-stable-c-abi-libraries.
license: MIT
metadata:
  subcategory: native
  technologies: python, go, rust, java, c
  stage: implement
  level: senior
  environment: any
  tools: bindgen, jextract, address sanitizer
  outputs: binding layer, layout tests, ownership notes
  related: design-stable-c-abi-libraries, inspect-elf-macho-and-pe-binaries, find-memory-bugs-with-sanitizers, audit-rust-unsafe-code-with-miri, bridge-swift-and-objective-c
  version: '1.0'
  provenance: original
---

# Bind native libraries with FFI

End state: a thin generated layer that mirrors the header, a safe layer above it that owns lifetimes, and tests proving that struct layouts and callbacks agree with the compiled library.

## Workflow

1. **Generate declarations** from the header where possible: `bindgen` (Rust), `jextract` (Java), `cffi` API mode (Python; it compiles against the real header and so catches mismatches at build time). Hand-written `ctypes` checks nothing.
2. **Test the layout.** Have a small C helper return `sizeof` and `offsetof` for each public struct, and compare them with the binding's values.
3. **Write ownership down for every pointer**: who frees it, with which function, and how long it stays valid. Wrap handles in the language's own scope tool (context manager, `Drop`, `Arena`), not only a finaliser.
4. **Pin callbacks** for as long as C may call them.
5. **Decide threading**: which calls block, which are thread-safe, and which thread callbacks arrive on.
6. **Stop unwinding at the boundary**, in both directions.

## Per language

**Python ctypes.** Undeclared functions are assumed to return a C `int`, so 64-bit pointers lose their upper half, silently.

```python
lib.engine_open.argtypes = [ctypes.c_char_p]
lib.engine_open.restype = ctypes.c_void_p
lib.engine_log.argtypes = [ctypes.c_char_p]   # variadic: declare the fixed part
```

Always set both. On arm64 macOS variadic arguments travel on the stack, so a variadic function without `argtypes` for its fixed part reads garbage. Load with `use_errno=True` and call `ctypes.get_errno()`; reading `errno` any other way is a race. `CDLL` releases the GIL during the call, `PyDLL` keeps it. Keep a reference to every `CFUNCTYPE` object, or it is collected while C still holds it.

**Go cgo.** C may not keep a Go pointer after the call unless it is pinned with `runtime.Pinner`. Pass `cgo.Handle` for callback context. `GOEXPERIMENT=cgocheck2` at build time enables the thorough check. Long C calls each occupy an OS thread.

**Rust.** A panic leaving an `extern "C"` function aborts the process since 1.81; wrap the body in `catch_unwind` and return an error code. Never build a Rust `enum` or `bool` from a C integer without checking the value. Make handles `!Send` until the C documentation says otherwise.

**Java.** The FFM API is final since JDK 22. A confined `Arena` frees at the end of its scope, and using a segment later throws instead of crashing. Newer JDKs warn about native access unless `--enable-native-access` is given.

**Node.** Use Node-API rather than raw V8, so one binary works across Node versions. Call back from other threads only through a thread-safe function.

## Pitfalls

- `long` maps to 32 bits on 64-bit Windows and to 64 elsewhere. Use the binding's C-long type, never a fixed one.
- `char` is signed on x86 and unsigned on Linux arm64, which matters for `-1` sentinels.
- A `char*` return type is converted and the original pointer dropped by `ctypes.c_char_p`, so you can no longer free it. Use `c_void_p` for owned strings.
- A `struct` returned by value works, but its calling convention is where hand-written bindings most often go wrong. Prefer an out-parameter.
- Native libraries that install signal handlers break the JVM and Go. Preload `libjsig` for the JVM.
- Fork-based worker pools started after the library has created threads lead to hangs in the child.

## Verify

- Run the test suite with an ASan build of the library. For Python preload the runtime: `LD_PRELOAD=$(gcc -print-file-name=libasan.so) ASAN_OPTIONS=detect_leaks=0 pytest`.
- Force garbage collection inside the callback path (`gc.collect()`, `System.gc()`, `runtime.GC()`) and call through C again.
- Test on x86-64 **and** arm64, and on Windows if `long` appears anywhere in the header.
- Create and destroy 100,000 handles; resident memory stays level.

## References

- [Python ctypes](https://docs.python.org/3/library/ctypes.html)
- [cgo: passing pointers](https://pkg.go.dev/cmd/cgo#hdr-Passing_pointers)
- [Rustonomicon: FFI](https://doc.rust-lang.org/nomicon/ffi.html)
- [JEP 454: Foreign Function and Memory API](https://openjdk.org/jeps/454)
