---
name: design-rust-error-types
description: Choose and structure Rust error types so callers can branch on failures and logs show the full cause once. Use when a library returns Box<dyn Error> or anyhow, an error enum has 40 variants, messages repeat the same cause, From conversions lose context, or clippy warns result_large_err.
license: MIT
metadata:
  subcategory: rust
  technologies: rust, thiserror, anyhow
  stage: design
  level: mid
  environment: any
  tools: cargo, clippy
  outputs: error enums, context conventions, matching tests
  related: design-error-handling-strategy, design-go-errors-and-wrapping, resolve-rust-borrow-checker-designs, prevent-breaking-changes-in-public-apis
  version: '1.0'
  provenance: original
---

# Design Rust error types

End state: library callers can match on the cases they can act on, applications attach context at each boundary, and the printed chain has no duplicates.

## Decisions

| Code | Use |
|---|---|
| Public library crate | A concrete enum or struct implementing `std::error::Error`, optionally derived with `thiserror`, which does not appear in your public API |
| Application, CLI, glue code | `anyhow::Result` with `.context()` at each layer |
| Service with typed HTTP or gRPC mapping | A typed enum at the domain boundary, `anyhow` inside an `Internal` variant |
| Caller bug (index, invariant) | Panic, documented under `# Panics` |

## Workflow

1. **List what callers do differently.** Retry, report "not found", fix input, give up: each needs a variant or a `kind()`. Failures handled identically share one.
2. **Build variants around operations, not dependencies.** `ReadConfig { path, source: io::Error }` says what failed. `Io(#[from] io::Error)` says only that a file somewhere was missing.
3. **Restrict `#[from]`** to variants where the source type alone explains the failure. It allows one variant per source type, and it lets `?` convert errors where someone should have added context.
4. **Print or link the cause, never both.** If `source()` returns the inner error, leave it out of `Display`. Chain reporters print every level, so including it produces "read failed: no such file: no such file".

   ```rust
   #[derive(Debug, thiserror::Error)]
   #[non_exhaustive]
   pub enum LoadError {
       #[error("could not read config {path}")]
       Read { path: std::path::PathBuf, source: std::io::Error },
       #[error("config {path} is not valid TOML")]
       Parse { path: std::path::PathBuf, source: Box<toml::de::Error> },
   }
   ```

5. **Decide what is public.** A variant holding `reqwest::Error` makes that crate's major version part of your semver contract. Box it as `Box<dyn Error + Send + Sync>` behind an opaque struct when callers have no use for it.
6. **Mark public enums `#[non_exhaustive]`** from the first release. Adding it later is itself a breaking change.
7. **Report at the top once**, with `{:#}` for a one-line `anyhow` chain or `{:?}` for a multi-line chain with backtrace. Lower layers return; they do not log.

## Pitfalls

- **`fn main() -> Result<(), E>` prints with `Debug`**, not `Display`. With a plain enum users see `Read { path: ... }`. Return `anyhow::Result` or print manually and exit with a chosen code.
- **`anyhow::Error` does not implement `std::error::Error`**, so it cannot be the `source` of a derived variant without conversion, and it should not appear in a library signature.
- **Error size is paid on success.** `Result<T, E>` is at least as large as `E`; clippy's `result_large_err` fires at 128 bytes. Box the bulky variant, not the whole enum.
- **Backtraces are off by default.** `anyhow` captures one only when `RUST_BACKTRACE` or `RUST_LIB_BACKTRACE` is set. Setting `RUST_LIB_BACKTRACE=0` keeps panic traces without charging for each error.
- **Errors that are not `Send + Sync + 'static`** compile until someone uses `?` into `anyhow` or across a spawned task. Assert the bounds in a test.
- **String matching in tests** freezes wording. Match with `assert!(matches!(err, LoadError::Read { .. }))`.

## Verify

- A test walks `source()` from the outermost error and asserts that no message contains the next one as a substring.
- A compile-time check, `fn assert_bounds<T: std::error::Error + Send + Sync + 'static>() {}`, is instantiated for each public error.
- `cargo semver-checks` passes before publishing.
- Trigger one real failure, such as a missing file, end to end. The final output names the operation, the object and the root cause exactly once.

## References

- [Rust API Guidelines: error types](https://rust-lang.github.io/api-guidelines/interoperability.html#error-types-are-meaningful-and-well-behaved-c-good-err)
- [std::error::Error, source and Display guidance](https://doc.rust-lang.org/std/error/trait.Error.html)
- [anyhow documentation](https://docs.rs/anyhow/latest/anyhow/)
- [thiserror documentation](https://docs.rs/thiserror/latest/thiserror/)
