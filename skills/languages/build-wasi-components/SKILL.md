---
name: build-wasi-components
description: Build WebAssembly components from WIT interfaces for WASI 0.2 or 0.3, compose them and run them in a host with minimal capabilities. Use when replacing cargo-component, a component fails with "matching implementation was not found in the linker", choosing wasm32-wasip1, wasip2 or wasip3, building sandboxed plugins, or running a component in Wasmtime or JavaScript. Not for browser-only modules.
license: MIT
metadata:
  subcategory: emerging
  technologies: webassembly, wasi, rust, wasmtime
  stage: implement
  level: senior
  environment: any
  tools: cargo, wit-bindgen, wasm-tools, wkg, wac, wasmtime
  outputs: WIT package, component binary, capability-limited host configuration
  related: compile-libraries-to-webassembly, design-security-boundaries-and-sandboxing
  version: '1.0'
  provenance: original
---

# Build WASI components

End state: the contract lives in a versioned WIT package, the component imports only what it needs, and the host grants nothing beyond that.

## Decisions

| Target | Produces | Choose when |
|---|---|---|
| `wasm32-wasip1` | Core module | The host supports only the old interface |
| `wasm32-wasip2` | Component, WASI 0.2 | Default: the widest runtime support |
| `wasm32-wasip3` | Component, WASI 0.3 | You need native async, streams and futures. Rust 1.100 or later, Wasmtime 46 or later |

Target, WIT dependencies (`wasi:cli@0.2.x` or `@0.3.0`) and runtime must be from the same generation. `cargo-component` is archived and unmaintained: plain `cargo` now emits components.

## Workflow

1. **Write the WIT world first**, narrowly. Each import is a capability that someone must implement and secure.

   ```wit
   package acme:plugin@1.0.0;

   interface log { write: func(message: string); }

   world filter {
     import log;
     export apply: func(input: list<u8>) -> result<list<u8>, string>;
   }
   ```

2. **Fetch WIT dependencies** with `wkg wit fetch`, which fills `wit/deps`, and commit the lock file.
3. **Implement the guest.** Set `crate-type = ["cdylib"]` for a library-style component, add `wit-bindgen`, then:

   ```rust
   wit_bindgen::generate!({ world: "filter" });
   struct Plugin;
   impl Guest for Plugin {
       fn apply(input: Vec<u8>) -> Result<Vec<u8>, String> { Ok(input) }
   }
   export!(Plugin);
   ```

4. **Build, then inspect what it really imports.**

   ```bash
   cargo build --release --target wasm32-wasip2
   wasm-tools component wit target/wasm32-wasip2/release/plugin.wasm
   ```

   Rust's standard library adds `wasi:cli`, `wasi:io` and often `wasi:filesystem` imports even if you never use them. A host that links only your interface then refuses to instantiate it. Either provide restricted WASI in the host, or build the guest `no_std`.
5. **Compose** with `wac plug` when one component implements another's import, instead of teaching the host to route the calls.
6. **Run with explicit grants.** In Wasmtime, files, network and environment variables are denied until given. Options go *before* the file name; after it they are passed to the guest.

   ```bash
   wasmtime run --dir ./data::/data -W timeout=5s -W max-memory-size=67108864 app.wasm
   ```

7. **For JavaScript hosts** use `jco transpile plugin.wasm -o dist`, and for guests in other languages `jco componentize` or `componentize-py`.

## Pitfalls

- **Isolation is not a resource limit.** A guest can loop for ever or allocate up to the maximum. In an embedding set fuel or epoch interruption, plus a store limiter, for each untrusted call.
- **`wasmtime serve` is for development.** Its own documentation says that it lacks request limits, throttling and TLS. Embed the runtime for production.
- **Changing WIT is an ABI change.** Adding a field to a record or a case to a variant breaks existing components. Add a new function or a new package version, and let the host support both for a time.
- **Large lists are copied** across each boundary. Use `stream` in 0.3, or resources with chunked reads in 0.2, for big payloads.
- **Reusing one instance for several tenants** leaks guest state between them. Instantiate per request, and use pre-instantiation with the pooling allocator to make that cheap.
- **Threads in `wasip3`**: the Rust target documentation described `std::thread::spawn` as unsupported by default in late 2026. Check it for your toolchain.
- **Debug builds are megabytes** where release builds are kilobytes, so do not judge size from `cargo build`.

## Verify

- `wasm-tools validate plugin.wasm` passes, and the printed WIT matches the reviewed list of imports. Compare them in CI so that a dependency cannot add a capability unnoticed.
- Host tests with a guest that loops for ever, one that allocates without end and one that opens `/etc/passwd`. Each fails with an error, and the host keeps running.
- Run last release's component binaries against the new host.

## References

- [Component Model book: building a component in Rust](https://component-model.bytecodealliance.org/language-support/building-a-simple-component/rust.html)
- [rustc: wasm32-wasip3](https://doc.rust-lang.org/stable/rustc/platform-support/wasm32-wasip3.html)
- [cargo-component: migrating away](https://github.com/bytecodealliance/cargo-component#migrating-away-from-cargo-component)
- [Wasmtime CLI options](https://docs.wasmtime.dev/cli-options.html)
