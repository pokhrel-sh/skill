---
name: audit-rust-unsafe-code-with-miri
description: Audit unsafe blocks in a Rust crate and run them under Miri to catch undefined behaviour that tests pass by luck. Use when reviewing or writing unsafe, when Miri reports "attempting a read access using a tag that does not exist in the borrow stack", when release builds of an unsafe crate misbehave, or before publishing a safe wrapper over raw pointers or FFI.
license: MIT
metadata:
  subcategory: rust
  technologies: rust, miri
  stage: test
  level: senior
  environment: any
  tools: cargo miri, clippy
  outputs: unsafe inventory with safety arguments, Miri CI job, fixed soundness bugs
  related: find-memory-bugs-with-sanitizers, resolve-rust-borrow-checker-designs, bind-native-libraries-with-ffi, use-atomics-and-memory-ordering
  version: '1.0'
  provenance: original
---

# Audit Rust unsafe code with Miri

End state: each `unsafe` block states the invariant it relies on, a safe caller cannot violate that invariant, and Miri executes every one of those blocks in CI.

## Workflow

1. **Inventory and annotate.** Enable the lints, then write the missing arguments. Writing them finds bugs before any tool does.

   ```toml
   [lints.rust]
   unsafe_op_in_unsafe_fn = "deny"

   [lints.clippy]
   undocumented_unsafe_blocks = "deny"
   multiple_unsafe_ops_per_block = "warn"
   ```

2. **Draw the soundness boundary at the module.** Any safe code that can touch the private fields can break the invariant, so review the whole module, not only the `unsafe` lines. Shrinking the module shrinks the audit.
3. **Attack from safe code.** For each public safe function ask what happens with: a panicking closure or `Clone`, a lying `ExactSizeIterator` or `Ord`, zero-sized types, zero length, `mem::forget` of the returned guard, and re-entrant calls.
4. **Run Miri on nightly**, first with defaults, then with the variants that change what it can see.

   ```bash
   rustup toolchain install nightly --component miri,rust-src
   cargo +nightly miri test
   MIRIFLAGS="-Zmiri-tree-borrows" cargo +nightly miri test
   MIRIFLAGS="-Zmiri-strict-provenance -Zmiri-symbolic-alignment-check" cargo +nightly miri test
   MIRIFLAGS="-Zmiri-many-seeds=0..32" cargo +nightly miri test concurrent
   cargo +nightly miri test --target s390x-unknown-linux-gnu
   ```

   The last line runs as big-endian and finds byte-order assumptions without hardware.
5. **Cover what Miri cannot.** It interprets Rust, so calls into C stop with an unsupported-operation error. Test the wrapper logic against a Rust fake under Miri, and run the real library under AddressSanitizer (`-Zsanitizer=address` with an explicit `--target`).

## Reading reports

- **Stacked Borrows is the default model, Tree Borrows the alternative; neither is final.** A failure under both is a bug to fix now. A failure only under Stacked Borrows is worth restructuring in a published crate, but note it separately.
- **The usual cause of a missing borrow tag** is mixing: a raw pointer derived from `&mut x`, then a use of `x` directly, then the pointer again. Derive the pointer once with `&raw mut` and use only that.
- **Pointer obtained from `&self.field` used to reach a neighbouring field** exceeds its provenance. Derive it from the container.

## Pitfalls

- **Miri only judges executed paths and one interleaving per seed.** A pass is not a proof. Check that a coverage run reaches each block.
- **Miri is far slower than native code.** Reduce iteration counts with `if cfg!(miri) { 10 } else { 10_000 }`, and exclude I/O tests using `#[cfg_attr(miri, ignore)]`. Do not ignore the slow test that holds the only coverage of an `unsafe` path.
- **`Vec::with_capacity` followed by `set_len`** creates uninitialised elements. Even for `u8`, handing that slice to a `Read` implementation is undefined. Use `spare_capacity_mut`.
- **Integer round trips** such as `ptr as usize as *mut T` lose provenance information. Prefer `ptr.map_addr(..)`, stable since 1.84.
- **`unsafe impl Send`** is an assertion about every field, including those added later. Put a compile-time check beside it naming the fields.

## Verify

- Insert a deliberate off-by-one in one block. The Miri job must fail, which shows it runs the block.
- Zero undocumented blocks from clippy, and each `SAFETY:` comment names an invariant and who upholds it, not "this is safe".
- CI pins a nightly date and refreshes it on a schedule, since the component is occasionally missing from a nightly.

## References

- [Miri README and flags](https://github.com/rust-lang/miri)
- [Rustonomicon: working with unsafe](https://doc.rust-lang.org/nomicon/working-with-unsafe.html)
- [std::ptr provenance documentation](https://doc.rust-lang.org/std/ptr/index.html#provenance)
