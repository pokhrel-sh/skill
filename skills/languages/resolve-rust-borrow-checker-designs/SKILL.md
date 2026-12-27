---
name: resolve-rust-borrow-checker-designs
description: Restructure Rust data and functions when borrow checker errors reflect a design problem, without scattering clone or RefCell. Use when stuck on E0499, E0502, E0505, E0597 or E0716, on "cannot borrow *self as mutable because it is also borrowed", self-referential structs, or a lifetime parameter spreading through every type.
license: MIT
metadata:
  subcategory: rust
  technologies: rust
  stage: design
  level: mid
  environment: any
  tools: cargo, clippy
  outputs: restructured types and signatures, removed clones
  related: design-rust-error-types, audit-rust-unsafe-code-with-miri, debug-rust-async-tokio-stalls, make-illegal-states-unrepresentable
  version: '1.0'
  provenance: original
---

# Resolve Rust borrow checker designs

End state: the conflict is removed by changing who holds data and for how long, and each remaining `clone`, `Rc` or `RefCell` has a reason.

## Workflow

1. **Name the conflict from the code.** `rustc --explain E0502` helps, but the category matters more:

   | Error | Usually means | First move |
   |---|---|---|
   | E0499, E0502 through `self` | A method borrows the whole struct for one field | Split fields (step 2) |
   | E0505, E0507 | Moving out of something borrowed | `Option::take`, `mem::take`, `mem::replace` |
   | E0597, E0716 | A temporary dies before its borrower | Bind the temporary with `let` |
   | E0521, "argument requires `'static`" | Spawning with borrowed data | Move owned data or an `Arc`; use `std::thread::scope` |

2. **Borrow fields, not `self`.** The checker tracks disjoint fields inside one function, but a call to `self.helper()` borrows everything. Turn the helper into a free function taking `&mut self.cache, &self.config`, or group the fields into a sub-struct that owns the method.
3. **Separate deciding from mutating.** Collect keys or an action enum under a shared borrow, end it, then apply. This is also easier to test than interleaved mutation.
4. **Use the splitting APIs** before cloning: `split_at_mut`, `iter_mut`, `chunks_mut`, and `get_disjoint_mut` on slices and `HashMap` (stable since 1.86).
5. **Replace references between long-lived objects with indices.** Graphs, trees with parent links and entity stores work better as `Vec<Node>` plus a `NodeId(u32)`. Use a generational arena such as `slotmap` when items are removed, or stale ids will silently reach a new occupant.
6. **Keep lifetimes out of stored types.** A struct with `<'a>` suits short-lived views such as parsers and iterators. For application state, own the data.

## Decisions

- **Cheap clone** (`Arc`, small `Copy` types, a config string at start-up): just clone. The rewrite costs more than the copy.
- **`RefCell`** moves the check to run time: a second borrow panics with "already borrowed". Accept it only where the borrow never spans a callback or user code.
- **`Mutex`** is not a borrow checker workaround. If only one thread touches the value, the design from step 2 is missing.

## Pitfalls

- **Rejecting correct code: conditional return of a borrow.** `if let Some(v) = map.get_mut(&k) { return v; } map.insert(..)` fails with E0499 on stable (checked on 1.100), although it is sound. Use the `entry` API, or `contains_key` followed by a second lookup. Do not reach for `unsafe`.
- **`fn f(&'a mut self)` where `'a` is the struct's own parameter** borrows the value for its whole life; the second call always fails. Give the method a fresh elided lifetime.
- **Elided return lifetimes bind to `&self`.** `fn name(&self) -> &str` on a view type holding `&'a str` should return `&'a str`, or results cannot outlive the view.
- **Edition 2024 shortens temporaries** in `if let` scrutinees and tail expressions. Code relying on a lock guard living through the `else` branch changes behaviour, so read the `cargo fix --edition` output.
- **Self-referential structs do not work by pinning alone.** Store byte ranges into the owned buffer and slice on demand.

## Verify

- `cargo clippy -- -W clippy::redundant_clone -W clippy::needless_lifetimes`, then compare the number of `.clone()` calls before and after.
- The refactor adds no `unsafe`, and any `RefCell` has a test that exercises re-entrant use.
- Call the reworked method twice in a row, and while holding the result of another getter. That catches over-long borrows that a single call hides.

## References

- [Rustonomicon: splitting borrows](https://doc.rust-lang.org/nomicon/borrow-splitting.html)
- [Rust error code index](https://doc.rust-lang.org/error_codes/error-index.html)
- [slice::get_disjoint_mut](https://doc.rust-lang.org/std/primitive.slice.html#method.get_disjoint_mut)
- [Edition guide: if let temporary scope](https://doc.rust-lang.org/edition-guide/rust-2024/temporary-if-let-scope.html)
