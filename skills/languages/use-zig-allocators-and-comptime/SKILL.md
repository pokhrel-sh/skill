---
name: use-zig-allocators-and-comptime
description: Choose and pass Zig allocators deliberately, prove code is leak-free on every failure path, and use comptime for validated generic types. Written against Zig 0.17. Use when SafeAllocator or DebugAllocator reports leaks, errdefer is missing, upgrading breaks on ArrayList, @Type or @typeInfo fields, or "evaluation exceeded 1000 backwards branches" appears.
license: MIT
metadata:
  subcategory: emerging
  technologies: zig
  stage: implement
  level: senior
  environment: any
  tools: zig
  outputs: allocator strategy, failure-injection tests, comptime-checked types
  related: design-c-ownership-and-cleanup-conventions, diagnose-heap-fragmentation, resolve-rust-borrow-checker-designs, build-wasi-components
  version: '1.0'
  provenance: original
---

# Use Zig allocators and comptime

End state: every function that allocates takes an `Allocator`, tests exercise each out-of-memory path, and invalid type parameters fail with a readable compile error.

## Discover

`zig version` first. The standard library changes in every release before 1.0, and examples found online are usually for another version.

| Version | Change |
|---|---|
| 0.15 | `std.ArrayList` stores no allocator; pass it to each call and initialise with `.empty` |
| 0.16 | `@Type` replaced by `@Int`, `@Struct`, `@Union` and others; `ThreadSafeAllocator` removed; `main` may take `std.process.Init` |
| 0.17 | `DebugAllocator` deprecated for `SafeAllocator`; `@typeInfo` returns parallel arrays (`field_names`, `field_types`); `errdefer \|err\|` removed |

## Decisions

- **Application**: use `init.gpa` from `main(init: std.process.Init)`. In debug and safe builds it checks for leaks; in fast builds it selects a production allocator. Libraries never choose, they accept a parameter.
- **Work that ends together** (a request, a frame, a parse): `ArenaAllocator`. Individual frees become unnecessary, but memory grows until reset, so never use one for an unbounded loop.
- **Known upper bound**: `FixedBufferAllocator` over a stack or static buffer. Failure means that the bound was wrong.
- **Tests**: `std.testing.allocator`, which fails the test on a leak.

## Workflow

1. **State ownership in the doc comment**, and name parameters by role: `gpa` when the caller must free, `arena` when it must not.
2. **Put `errdefer` directly after each acquisition**, before the next `try`.

   ```zig
   /// Caller owns the result and frees it with the same `gpa`.
   pub fn joinUpper(gpa: std.mem.Allocator, parts: []const []const u8) ![]u8 {
       var out: std.ArrayList(u8) = .empty;
       errdefer out.deinit(gpa);
       for (parts) |p| try out.appendSlice(gpa, p);
       for (out.items) |*c| c.* = std.ascii.toUpper(c.*);
       return out.toOwnedSlice(gpa);
   }
   ```

3. **Fail every allocation in turn.** This single call runs the function repeatedly, failing the first allocation, then the second, and so on, and prints the stack of any that leaks:

   ```zig
   test "no leak on any allocation failure" {
       try std.testing.checkAllAllocationFailures(std.testing.allocator, roundTrip, .{});
   }
   ```

   `roundTrip` takes the allocator, calls the code, frees the result, and must return `error.OutOfMemory` rather than swallow it.
4. **Reuse arenas in loops** with `_ = arena.reset(.{ .retain_with_limit = 64 * 1024 })`. `.retain_capacity` keeps the largest size ever seen.
5. **Validate comptime parameters at the top** of a generic type with `@compileError` and the offending value from `std.fmt.comptimePrint`. Otherwise the user sees an error deep inside your implementation.
6. **Keep comptime small.** Compute tables and layouts there, and leave ordinary logic at run time. Each distinct argument creates another copy of the function.

## Pitfalls

- **A leak report does not change the exit code.** The allocator behind `init.gpa` only prints, so CI stays green. Enforce it through tests.
- **`-O fast` and `small` disable the checks**, so soak-test a `safe` build.
- **Returning `list.items`** instead of `toOwnedSlice` gives a slice whose length is not the allocated capacity, and freeing it is invalid.
- **Pointers into an `ArrayList`** dangle after the next append. Store indices.
- **Arena memory in a longer-lived structure** is freed underneath it. Duplicate the value with the outer allocator.
- **Branch quota errors**: raise with `@setEvalBranchQuota` inside the function that loops. If it needs millions, generate the table in `build.zig`.
- **Untested generic code compiles.** Function bodies are analysed only when referenced, so a type error stays hidden until someone calls that method.

## Verify

- Delete one `errdefer` temporarily. The failure-injection test must report it.
- Instantiate each generic with a minimal, a typical and an invalid argument. The last one shows your own message.
- Run `zig build test` for each target you ship, including a 32-bit one, because `usize` arithmetic at comptime differs.

## References

- [Zig 0.17 release notes](https://ziglang.org/download/0.17.0/release-notes.html)
- [Zig 0.16 release notes](https://ziglang.org/download/0.16.0/release-notes.html)
- [Language reference: choosing an allocator](https://ziglang.org/documentation/0.17.0/#Choosing-an-Allocator)
