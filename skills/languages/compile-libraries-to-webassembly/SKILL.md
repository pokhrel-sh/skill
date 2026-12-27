---
name: compile-libraries-to-webassembly
description: Compile C, C++ or Rust libraries to WebAssembly for browsers and Node with a sound JavaScript boundary, memory settings, size and threading choices. Use for "Cannot enlarge memory arrays", detached ArrayBuffer views, "memory access out of bounds", SharedArrayBuffer is not defined, oversized wasm files, or wasm-bindgen version mismatch. Not for server-side WASI components.
license: MIT
metadata:
  subcategory: emerging
  technologies: webassembly, emscripten, rust, wasm-bindgen
  stage: implement
  level: senior
  environment: browser
  tools: emcc, wasm-bindgen, wasm-opt
  outputs: wasm module, JavaScript wrapper, browser benchmark
  related: build-wasi-components, design-stable-c-abi-libraries, shrink-javascript-bundles
  version: '1.0'
  provenance: original
---

# Compile libraries to WebAssembly

End state: a small typed JavaScript API hides pointers completely, the module survives the largest realistic input, and it beats the JavaScript alternative in a measured end-to-end test.

## Decisions

- **Is it worth it?** WebAssembly wins on long numeric or byte-level loops and on reusing proven code. It loses on DOM work, string handling and many tiny calls, since each crossing converts arguments.
- **Toolchain**: C or C++ with Emscripten. Rust with `wasm32-unknown-unknown` plus `wasm-bindgen`.
- **Threads** need `SharedArrayBuffer`, hence the headers `Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Embedder-Policy: require-corp` on the page. They break third-party iframes and images that do not opt in. Check with whoever owns the site before designing around threads.

## Workflow

1. **Design the boundary around whole buffers.** One call takes a byte array and returns one. Offering a per-pixel function is the usual reason for a slow port.
2. **Build with explicit memory settings.**

   ```bash
   emcc codec.c -O3 -o codec.mjs \
     -sEXPORTED_FUNCTIONS=_decode,_malloc,_free \
     -sEXPORTED_RUNTIME_METHODS=HEAPU8 \
     -sALLOW_MEMORY_GROWTH=1 -sMAXIMUM_MEMORY=1gb -sSTACK_SIZE=1mb \
     -sENVIRONMENT=web,worker
   ```

   The defaults surprise native code: a 16 MB heap that cannot grow, a growth ceiling of 2 GB, and a **64 KB stack** that overflows silently in optimised builds. Large local arrays corrupt data instead of crashing.
3. **Develop with checks on**: `-O1 -g -sASSERTIONS=2 -fsanitize=address`. Optimised builds set `ASSERTIONS` to 0. Move to `-O3` only once this is clean.
4. **Copy results out at once.** Any call that may allocate can grow the memory, which detaches all existing typed-array views. Read `Module.HEAPU8` anew after every call, and return `slice()`, never `subarray()`.

   ```js
   const ptr = Module._malloc(input.length);
   try {
     Module.HEAPU8.set(input, ptr);
     const out = Module._decode(ptr, input.length);
     return readResult(out).slice();
   } finally {
     Module._free(ptr);
   }
   ```

5. **Run it in a worker** if one call exceeds a frame, and transfer the buffers.
6. **Shrink**: `-Oz` or Rust `opt-level = "z"` with `lto = true` and `panic = "abort"`, then `wasm-opt -Oz`, then Brotli at the server. Use `twiggy` or the name section to see what is large. Formatting and exception code usually is.

## Pitfalls

- **Linear memory never shrinks.** After one huge input the tab keeps the peak. Drop the entire instance and create a new one to release it.
- **A trap leaves the instance unusable.** After `unreachable` or a Rust panic, locks and allocator state are inconsistent. Discard it.
- **`wasm-bindgen` CLI and crate versions must be identical**, or the build stops with a schema mismatch. Pin both.
- **Missing platform services in `wasm32-unknown-unknown`**: `Instant::now()` panics, threads fail, and `getrandom` needs its `wasm_js` feature, set in the application and not in a library.
- **C++ exceptions are not caught by default** under Emscripten. Compile and link with `-fwasm-exceptions`, or design without them.
- **Streaming compilation** requires the `application/wasm` MIME type. A wrong type falls back to a slower path or fails.
- **Undefined behaviour that worked natively**: calling a function through a pointer of the wrong signature traps here.

## Verify

- Run the library's own test suite as WebAssembly in Node, then a browser test in Chrome, Firefox and Safari.
- Process the largest input ten times in one page. Memory plateaus, and the output hashes equal those of the native build.
- Benchmark end to end, with loading and copying, against the JavaScript implementation on a mid-range phone.

## References

- [Emscripten settings reference](https://emscripten.org/docs/tools_reference/settings_reference.html)
- [Emscripten: interacting with code](https://emscripten.org/docs/porting/connecting_cpp_and_javascript/Interacting-with-code.html)
- [wasm-bindgen guide](https://wasm-bindgen.github.io/wasm-bindgen/)
- [Rust wasm32-unknown-unknown target](https://doc.rust-lang.org/stable/rustc/platform-support/wasm32-unknown-unknown.html)
