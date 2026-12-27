---
name: embed-javascript-engines
description: Embed V8, QuickJS or JavaScriptCore in a native application with resource limits, safe handles, host bindings and isolation for untrusted scripts. Use when user scripts hang or exhaust memory in the host, promises never resolve in an embedded engine, handles crash after garbage collection, or a plugin system needs scripting. Not for writing a language; see build-baseline-jit-compiler.
license: MIT
metadata:
  subcategory: browsers
  technologies: v8, quickjs, javascriptcore, c++, rust
  stage: implement
  level: senior
  environment: native application
  tools: engine headers, address sanitizer
  outputs: engine wrapper, host api, limits, hostile-script tests
  related: design-security-boundaries-and-sandboxing, find-memory-bugs-with-sanitizers, optimize-interpreter-dispatch, design-stable-library-apis, build-html-and-css-layout-engine
  version: '1.0'
  provenance: original
---

# Embed JavaScript engines

End state: a script can be stopped at a time and memory limit without harming the host, reaches only functions you granted, and leaves no leaks after thousands of runs.

## Decisions

| Engine | Choose when | Cost |
|---|---|---|
| V8 | Long-running, compute-heavy scripts | Large binary, long build, API changes every release |
| QuickJS or quickjs-ng | Short scripts, small footprint, simple C API | An interpreter, much slower for heavy loops |
| JavaScriptCore | Apple platforms, where it ships with the system | iOS apps get no JIT |
| QuickJS compiled to WebAssembly | Untrusted code within one process | Slower again, simplest isolation |

If scripts only evaluate conditions, use an expression language with no loops instead.

## Workflow

1. **Classify the script author.** For code by strangers, an engine alone is not a boundary: engine exploits occur regularly, and V8's documentation expects a process sandbox. Run it in a separate process with seccomp, or inside a WebAssembly runtime.
2. **Begin with an empty global** and add named functions. Pass data as copied JSON or typed arrays; do not expose host objects with pointers.
3. **Set limits before the first evaluation.**

   ```c
   JSRuntime *rt = JS_NewRuntime();
   JS_SetMemoryLimit(rt, 32 * 1024 * 1024);
   JS_SetMaxStackSize(rt, 256 * 1024);
   JS_SetInterruptHandler(rt, deadline_passed, &deadline); /* nonzero return aborts */
   JSContext *ctx = JS_NewContext(rt);
   ```

   In V8, a watchdog thread calls `isolate->TerminateExecution()`. Set heap limits through `ResourceConstraints`, and add `AddNearHeapLimitCallback`, because **V8 aborts the whole process when the heap is exhausted**; it does not throw.
4. **Drain jobs yourself.** QuickJS runs no promise callbacks until you call `JS_ExecutePendingJob` in a loop. Apply the deadline there as well, since a promise chain can run forever.
5. **Follow the handle rules.** V8: open a `HandleScope` in every native entry, use `Global` for anything kept beyond it. QuickJS: count references; each `JS_GetPropertyStr` result needs `JS_FreeValue`.
6. **Check for exceptions after every call.** Continuing with a pending exception produces unrelated failures later.
7. **Reuse the runtime but not the context.** A fresh context per tenant prevents modified prototypes from leaking to the next.

## Pitfalls

- An isolate or runtime belongs to one thread at a time. Moving a QuickJS runtime to another thread needs `JS_UpdateStackTop`, otherwise a false stack overflow is raised.
- Native callbacks are not interrupted by the watchdog. A blocking HTTP binding outlives the deadline, so give each binding its own timeout.
- Regular expressions with catastrophic backtracking and huge `Array(1e9).join()` calls test limits better than an empty loop.
- Compile the embedder with the same feature macros as the V8 library, such as pointer compression. A mismatch crashes at startup.
- C++ exceptions must not cross engine frames.
- QuickJS asserts on `JS_FreeRuntime` if a value was leaked. Keep that assertion on in tests.
- Numbers above 2^53 lose precision when IDs cross the boundary; pass them as strings or BigInt.

## Verify

- Hostile suite: infinite loop, infinite promise chain, deep recursion, memory bomb, regex bomb, prototype pollution. The host survives and reports which limit was hit.
- Run 100,000 short scripts under AddressSanitizer. Resident memory reaches a plateau.
- Enumerate the global object's properties from a script and compare with the approved list.
- Measure cold start and per-call overhead with your real bindings.

## References

- [Embedding V8](https://v8.dev/docs/embed)
- [QuickJS documentation](https://bellard.org/quickjs/quickjs.html)
- [quickjs-ng public header](https://github.com/quickjs-ng/quickjs/blob/master/quickjs.h)
