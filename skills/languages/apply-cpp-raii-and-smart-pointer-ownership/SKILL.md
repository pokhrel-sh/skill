---
name: apply-cpp-raii-and-smart-pointer-ownership
description: Replace manual new/delete and handle cleanup in C++ with RAII types and the right smart pointer. Use when objects leak on exceptions, shared_ptr is everywhere, you hit std::bad_weak_ptr, "invalid application of sizeof to an incomplete type", or objects never die because of reference cycles. Not for plain C; see design-c-ownership-and-cleanup-conventions.
license: MIT
metadata:
  subcategory: cpp
  technologies: c++
  stage: implement
  level: mid
  environment: any
  tools: clang-tidy, address sanitizer
  outputs: RAII wrappers, ownership-revealing signatures, clang-tidy checks
  related: design-c-ownership-and-cleanup-conventions, find-memory-bugs-with-sanitizers, manage-cpp-abi-compatibility, reduce-allocation-rate
  version: '1.0'
  provenance: original
---

# Apply C++ RAII and smart pointer ownership

End state: each resource has one owning type whose destructor releases it, signatures show who owns what, and `shared_ptr` appears only where lifetimes are really shared.

## Workflow

1. **Inventory owners.** Run clang-tidy with `cppcoreguidelines-owning-memory`, `modernize-make-unique`, `cppcoreguidelines-special-member-functions`, `performance-noexcept-move-constructor` and `bugprone-use-after-move`. Fix leaves of the ownership graph first; converting a root while children still call `delete this->parent->x` produces double frees.
2. **Wrap C handles once.** A stateless deleter keeps the pointer one word wide. A function-pointer deleter doubles it and blocks inlining.

   ```cpp
   struct FileCloser { void operator()(std::FILE* f) const noexcept { std::fclose(f); } };
   using File = std::unique_ptr<std::FILE, FileCloser>;
   static_assert(sizeof(File) == sizeof(void*));
   ```

3. **Aim for the rule of zero.** Classes composed of owning members declare no destructor. Declaring one, even `= default`, suppresses the implicit move operations, and moves silently become copies.
4. **Mark hand-written moves `noexcept`.** `std::vector` copies during reallocation when the move constructor may throw and a copy exists.
5. **Express ownership in parameters.**

   | Signature | Contract |
   |---|---|
   | `T&`, `const T&`, `T*` | Borrows for the call; `T*` may be null |
   | `std::unique_ptr<T>` by value | Takes ownership |
   | `std::shared_ptr<T>` by value | Will keep a share beyond the call |
   | `const std::shared_ptr<T>&` | Only if it might copy conditionally |

6. **Demote `shared_ptr`.** For each, name the two owners that can outlive each other. If you cannot, use `unique_ptr` in the owner and raw references elsewhere.
7. **Break cycles** by making the back edge `weak_ptr` and calling `lock()` once per use.

## Pitfalls

- **`unique_ptr<Impl>` in a pimpl header** fails with the incomplete-type `sizeof` error until the destructor and move operations are declared in the header and defined in the `.cpp`.
- **`unique_ptr<Base>` holding a `Derived` needs a virtual destructor.** `std::shared_ptr<Base>(new Derived)` happens to work without one because it captured the deleter, so changing the pointer type introduces undefined behaviour.
- **`make_shared` puts object and control block in one allocation.** A surviving `weak_ptr` therefore pins the object's full storage. Use separate allocation for large objects with long-lived weak observers.
- **`shared_from_this()` inside a constructor** throws `std::bad_weak_ptr`; no control block exists yet. Use a factory that constructs, then registers.
- **Lambdas capturing `self`** stored in a member of the same object form a cycle that leak checkers may label "still reachable".
- **Destroying a long `unique_ptr` linked list recurses** once per node and overflows the stack. Unlink iteratively in the destructor.
- **The counter is thread-safe, the pointer is not.** Two threads assigning one `shared_ptr` variable race; use `std::atomic<std::shared_ptr<T>>` where the standard library provides it, or a mutex.

## Verify

- Throw from the middle of each converted constructor or factory in a test and confirm LeakSanitizer is quiet.
- `static_assert(std::is_nothrow_move_constructible_v<T>)` for every type stored in a vector.
- Log or count destructor calls for the formerly immortal type through one full lifecycle; constructions equal destructions.
- Grep for remaining `delete` and `.release()`; each has a reason next to it.

## References

- [C++ Core Guidelines: resource management](https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines#S-resource)
- [std::make_shared notes](https://en.cppreference.com/w/cpp/memory/shared_ptr/make_shared)
- [clang-tidy check list](https://clang.llvm.org/extra/clang-tidy/checks/list.html)
