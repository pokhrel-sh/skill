---
name: shrink-rust-build-times-and-binaries
description: Cut Rust compile time and executable size using cargo timing data and profile settings. Use when cargo build takes minutes, CI recompiles all dependencies, linking dominates each edit, rust-analyzer and cargo fight over the target directory, or a small CLI ships as a 30 MB binary. Not for C++ builds; see reduce-cpp-compile-times.
license: MIT
metadata:
  subcategory: rust
  technologies: rust, cargo
  stage: optimize
  level: mid
  environment: any
  tools: cargo timings, cargo tree, cargo-bloat, cargo-llvm-lines
  outputs: timing report, tuned profiles, size comparison
  related: reduce-incremental-build-times, reduce-build-cache-storage, speed-up-ci-pipelines, shrink-container-images, reduce-cpp-compile-times
  version: '1.0'
  provenance: original
---

# Shrink Rust build times and binaries

End state: separate, measured profiles for development, CI and release. Fast builds and small binaries need opposite settings, so one profile cannot do both.

## Workflow

### Build time

1. **Measure the loop you care about.** `touch src/main.rs && cargo build --timings` covers the edit loop; a build after `cargo clean` covers CI. The HTML report in `target/cargo-timings/` shows whether the end is one long crate (split it), a serial chain (loosen dependencies) or linking.
2. **Remove work.** `cargo tree -d` lists duplicate versions; `cargo tree -e features -i CRATE` shows who enables a costly feature. Then set `default-features = false` where justified. Cargo 1.100 added the `cargo::unused_dependencies` lint; on older toolchains use `cargo-machete`.
3. **Trim debug information** in development builds. It is often the largest link input.

   ```toml
   [profile.dev]
   debug = "line-tables-only"

   [profile.dev.package."*"]
   debug = false

   [profile.dev.build-override]
   opt-level = 3
   ```

   The last block optimises proc macros and build scripts. It helps only when heavy derives dominate, because the macros themselves take longer to compile.
4. **Check the linker before installing another.** `x86_64-unknown-linux-gnu` has used `rust-lld` by default since 1.90. On other Linux targets configure `lld` or `mold`.
5. **Find generic bloat** with `cargo llvm-lines`. The standard fix is a thin generic wrapper that converts its argument and calls a private non-generic function.

### Binary size

1. Start from a separate profile and record size after each line:

   ```toml
   [profile.release-small]
   inherits = "release"
   opt-level = "s"
   lto = "fat"
   codegen-units = 1
   panic = "abort"
   strip = "symbols"
   ```

2. Compare `"s"` with `"z"`; the latter disables loop vectorisation and is sometimes larger.
3. Attribute the rest with `cargo bloat --release --crates` on an unstripped build. Regex, TLS stacks and derive-heavy argument parsers are common finds, and each has a smaller feature set.

## Pitfalls

- **`panic = "abort"` changes behaviour.** `catch_unwind` stops working, so one panicking request kills a server that relied on it. Test harnesses still build with unwinding and will not reveal this.
- **`strip = "symbols"` removes backtrace names.** Keep an unstripped copy, or `split-debuginfo`, for each release.
- **Different `RUSTFLAGS` rebuild everything.** An editor using other flags than the terminal invalidates the cache in turn. Give rust-analyzer its own directory through `rust-analyzer.cargo.targetDir`.
- **`sccache` does not cache incremental crates.** Set `CARGO_INCREMENTAL=0` in CI, where incremental data also inflates the uploaded cache.
- **CI scripts that copy paths out of `target/`** broke for intermediate files when 1.100 changed the build directory layout. Read artifact paths from `cargo build --message-format=json`.
- **`-C target-cpu=native`** in a shared config yields binaries that crash with an illegal instruction elsewhere.
- **Fresh CI checkouts update mtimes**, so workspace crates rebuild even with a restored `target/`. Cache dependencies and accept that.

## Verify

- Same machine, three runs each: clean, one-line edit in a leaf crate, one-line edit in the root crate. Report before and after.
- `ls -l` on the shipped file, plus a run of the integration suite against that exact file and not the dev build.
- Benchmark the hot path if you changed `opt-level`; `"s"` can slow numeric code noticeably.

## References

- [Cargo profiles](https://doc.rust-lang.org/cargo/reference/profiles.html)
- [Cargo build timings](https://doc.rust-lang.org/cargo/reference/timings.html)
- [Faster linking with rust-lld on Linux](https://blog.rust-lang.org/2025/09/01/rust-lld-on-1.90.0-stable/)
- [min-sized-rust](https://github.com/johnthagen/min-sized-rust)
