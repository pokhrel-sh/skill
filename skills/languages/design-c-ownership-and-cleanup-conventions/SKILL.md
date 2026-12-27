---
name: design-c-ownership-and-cleanup-conventions
description: Give a C codebase one rule for who frees what, and error paths that release everything exactly once. Use when functions leak on early return, callers cannot tell whether to free a returned pointer, cleanup code is copy-pasted before each return, or valgrind reports double free after an error. Not for C++ smart pointers; see apply-cpp-raii-and-smart-pointer-ownership.
license: MIT
metadata:
  subcategory: c
  technologies: c, gcc, clang
  stage: design
  level: mid
  environment: any
  tools: gcc, valgrind
  outputs: ownership rules in headers, refactored error paths, allocation-failure test
  related: prevent-c-undefined-behavior, build-arena-and-pool-allocators, design-stable-c-abi-libraries, find-memory-bugs-with-sanitizers
  version: '1.0'
  provenance: original
---

# Design C ownership and cleanup conventions

End state: every pointer in a public header states whether it is owned or borrowed, and each function that acquires resources has one exit that releases them in reverse order.

## Workflow

1. **Encode ownership in names, not only comments.**

   | Pattern | Meaning |
   |---|---|
   | `foo_create` / `foo_destroy` | Heap object; the caller owns the result |
   | `foo_init` / `foo_fini` | Caller supplies storage; `fini` never frees the struct itself |
   | `foo_get_x` returning `const T *` | Borrowed; state what invalidates it |
   | `foo_take_x`, `foo_adopt_x` | Ownership moves, including on failure or not: say which |

2. **Make destruction total.** `foo_destroy(NULL)` does nothing, and it works on a half-built object. That needs every field to have a "not acquired" value set before the first failure point: `NULL` for pointers and `-1` for descriptors. Zeroed memory makes an fd field look like stdin, and cleanup then closes descriptor 0.
3. **Use one cleanup label.** With total destructors, a single `out:` is enough and survives reordering better than a ladder of labels.

   ```c
   int load(const char *path, struct doc **out)
   {
       int rc = -1;
       struct doc *d = NULL;
       FILE *f = fopen(path, "rb");
       if (!f) goto out;
       d = doc_create();
       if (!d || doc_parse(d, f) != 0) goto out;
       *out = d;
       d = NULL;            /* ownership handed over */
       rc = 0;
   out:
       doc_destroy(d);
       if (f) fclose(f);
       return rc;
   }
   ```

4. **Leave outputs untouched on failure**, or always set them to `NULL`. Choose one for the library; mixing the two causes the double frees.
5. **Annotate for the compiler.** GCC 11+ accepts `__attribute__((malloc(foo_destroy, 1)))` on the constructor, which lets `-Wmismatched-dealloc` and `-fanalyzer` flag `free(foo)` in place of `foo_destroy(foo)`.
6. **Test failure paths by injection.** Route allocations through a counter that fails the Nth call. Loop N upward until the operation succeeds, running each pass under AddressSanitizer with leak detection.

## Decisions

- **`__attribute__((cleanup))`** removes the label entirely. Use it when only GCC and Clang matter; MSVC has no equivalent. Do not mix it with `goto` in one function: a jump that skips the variable's initialisation runs the handler on garbage.
- **Arena per request** beats per-object ownership when everything dies together, for example a parsed document. File handles and locks still need explicit release.
- **Reference counts** only where two owners truly have independent lifetimes. They need an atomic decrement if objects cross threads.

## Pitfalls

- **`p = realloc(p, n)`** loses the old block on failure. Assign to a temporary.
- **Cleanup overwrites `errno`.** Save it before the first release call and restore it before returning.
- **Retrying `close()` on `EINTR` under Linux** can close a descriptor another thread has just opened, because the original is already gone.
- **Ignoring `fclose` after writing** hides a full disk; the buffered data is flushed there. On write paths its result belongs in `rc`.
- **Freeing across a library boundary.** On Windows two DLLs may use different C runtimes, so memory must return through the library that allocated it.

## Verify

- The Nth-allocation loop finishes with no leak, no double free and an unchanged output parameter for every N.
- `gcc -fanalyzer` over the changed files reports no `-Wanalyzer-malloc-leak` or `-Wanalyzer-double-free`.
- Every pointer-returning function in the public headers matches one row of the naming table. List the exceptions.

## References

- [GCC common function attributes: malloc](https://gcc.gnu.org/onlinedocs/gcc/Common-Function-Attributes.html)
- [GCC static analyzer options](https://gcc.gnu.org/onlinedocs/gcc/Static-Analyzer-Options.html)
- [Linux close(2), dealing with error returns](https://man7.org/linux/man-pages/man2/close.2.html)
