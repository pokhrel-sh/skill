---
name: fix-julia-type-instability
description: Find and remove type instabilities in Julia code that cause slow loops, surprise allocations and dynamic dispatch, using JET, @code_warntype and function barriers. Use when Julia is no faster than Python, @time shows millions of allocations in a numeric loop, code_warntype prints Any or Core.Box, or juliac --trim rejects dynamic calls. Not for start-up latency.
license: MIT
metadata:
  subcategory: numeric
  technologies: julia
  stage: optimize
  level: mid
  environment: any
  tools: julia, jet, cthulhu, benchmarktools
  outputs: instability report, corrected functions, allocation tests
  related: benchmark-numerical-kernels-rigorously, port-matlab-code-to-python, detect-performance-regressions-in-ci
  version: '1.0'
  provenance: original
---

# Fix Julia type instability

End state: hot functions infer concrete types, inner loops allocate nothing, and tests assert both.

## Workflow

1. **Measure inside a function, twice.** The first call includes compilation, and code at global scope is slow for reasons unrelated to your algorithm. Use BenchmarkTools and interpolate globals, otherwise you benchmark the global lookup:

   ```julia
   using BenchmarkTools
   @btime simulate($state, $params)
   ```

   Allocations that grow with the number of iterations are the signature. A fixed handful is not.
2. **Let JET list the dispatches** across the whole call tree, limited to your own code:

   ```julia
   using JET
   @report_opt target_modules=(MyPackage,) simulate(state, params)
   ```

3. **Look at one function** with `@code_warntype`. `Any` and abstract types are the problem. Small unions such as `Union{Nothing, Float64}` are split by the compiler and are usually harmless. To follow a call downwards, use `@descend` from Cthulhu instead of guessing the inner argument types.
4. **Fix the cause.**

   | Cause | Fix |
   |---|---|
   | Struct field `x::AbstractVector` or `f::Function`, or no annotation | Type parameter: `struct S{V<:AbstractVector}; x::V; end` |
   | Non-constant global | Pass it as an argument, `const`, or a typed global `n::Int = 5` (1.8 and later) |
   | `total = 0` then adding `Float64` | `total = zero(eltype(xs))` |
   | `results = []` | `Float64[]`, or `map` / a comprehension |
   | Different return types per branch | Convert to one type, or return `nothing` as the only alternative |
   | Type depends on a runtime value (parsed file, `Val(n)`) | Function barrier |

5. **Use a function barrier for what you cannot make stable.** Load or parse in an outer function and pass the result to an inner kernel. There is one dynamic dispatch at the call, and the kernel is compiled for the concrete type.

## Pitfalls

- **Captured variables that are reassigned become `Core.Box`.** A closure or a `@threads` body that uses a variable assigned more than once in the enclosing function loses its type, although the code looks trivial. Wrap it as `let x = x … end`, or choose a new name for the second assignment.
- **`Vector{Real}` or `Array{AbstractFloat}`** stores pointers to boxed values. The *element* type must be concrete, while the *argument annotation* may be abstract at no cost. `f(x::AbstractVector)` is just as fast as `f(x::Vector{Float64})`.
- **Annotating every argument for speed** does nothing. Julia specialises on call types anyway.
- **`Function`, `Type` and `Vararg` arguments** that are only passed along are not specialised. Force it with `f::F … where {F}`. `@code_warntype` does not show this, because it analyses the specialised version.
- **Slices allocate without being unstable.** `A[:, j]` copies. Use `@views`, and `.=` for in-place broadcast. Do this before hunting for types if JET is clean.
- **Too many type parameters** (sizes, names) trade run time for compile time. If each input produces a new type, dispatch and compilation return through the back door.

## Verify

- `@test_opt target_modules=(MyPackage,) simulate(state, params)` in the test suite fails on new runtime dispatch.
- `@inferred f(args...)` guards the return type of public kernels.
- After a warm-up call, `@allocated kernel!(out, x) == 0`, measured from within a function.
- Results match the previous version within a tolerance: changing `0` to `0.0` can change integer semantics.

## References

- [Julia performance tips](https://docs.julialang.org/en/v1/manual/performance-tips/)
- [JET optimization analysis](https://aviatesk.github.io/JET.jl/stable/optanalysis/)
- [Cthulhu.jl](https://github.com/JuliaDebug/Cthulhu.jl)
