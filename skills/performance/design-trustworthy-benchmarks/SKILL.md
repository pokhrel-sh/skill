---
name: design-trustworthy-benchmarks
description: Design micro and macro benchmarks whose differences come from the code and not from noise, dead-code elimination or an unrealistic setup. Use when benchmark results change between runs, when an optimisation shows an implausible speed-up, when comparing two libraries or versions, or when reviewing someone else's numbers. Not for numerical kernels on HPC nodes; see benchmark-numerical-kernels-rigorously.
license: MIT
metadata:
  subcategory: method
  technologies: go, jmh, criterion, hyperfine
  stage: test
  level: senior
  environment: any
  tools: benchstat, hyperfine, jmh, criterion
  outputs: benchmark harness, noise estimate, comparison with confidence interval
  related: establish-performance-baselines, detect-performance-regressions-in-ci, benchmark-numerical-kernels-rigorously, interpret-hardware-performance-counters
  version: '1.0'
  provenance: original
---

# Design trustworthy benchmarks

Before asking "is B faster than A", ask "how different does A look from itself". Any effect smaller than that answer is invisible to this harness.

## Workflow

1. **State the decision** the number will inform, and the smallest difference that would change it. "Switch parsers if it is 20% faster on our 4 KB payloads" defines input, metric and required precision.
2. **Run an A/A test.** Build the same commit twice as two binaries and compare them. The gap is your noise floor. If it exceeds the difference you care about, fix the environment before continuing.
3. **Interleave.** Run A, B, A, B, never all of A and then all of B. Thermal throttling, turbo decay and neighbours drift over minutes, and sequential blocks hand that drift to one side.
4. **Collect enough samples.** benchstat asks for at least 10 runs per side:

   ```bash
   go test -run '^$' -bench 'BenchmarkParse' -count 1 >> old.txt   # alternate checkouts
   benchstat old.txt new.txt
   ```

   For whole programs: `hyperfine -N --warmup 3 --runs 30 './old input' './new input'`. Version 2 runs commands without a shell by default, version 1 used one; `-N` makes both agree.
5. **Keep the work alive.** Return or consume results with the framework's sink: JMH `Blackhole`, Rust `std::hint::black_box`, Go 1.24's `for b.Loop()`, which also keeps setup outside the timer.
6. **Vary the input.** Use several sizes and realistic distributions. One small array repeated trains the branch predictor and stays in L1.
7. **Report** the median with an interval, the sample count, hardware, compiler flags and commit. Attach raw data.

## Decisions

- **Minimum or median**: the minimum estimates the cost without interference, for deterministic CPU-bound code. Use the median and upper percentiles where variation is part of the behaviour, as with GC, I/O or locks.
- **Micro or macro**: a micro benchmark explains a change already seen in a macro one. Alone it cannot show that users will notice.
- **Same machine or cloud**: shared instances vary by 10% or more between hosts. Compare both versions on one host in one session.

## Pitfalls

- **Sub-nanosecond results** mean the compiler deleted the work.
- **Layout luck.** Adding an unrelated function or environment variable shifts alignment and can move tight loops by several percent. Distrust small wins until they survive a changed link order.
- **JIT warm-up** pooled into the measurement. Fork several JVMs, because each can settle on a different compilation plan; repeating inside one hides that.
- **Closed-loop latency tests** pause when the system stalls and so omit the worst samples.
- **Peeking**: rerunning until p falls below 0.05 will always succeed eventually. Fix the sample count beforehand.

## Verify

- The A/A comparison reports no significant difference in at least 19 of 20 attempts.
- Insert a known slowdown, such as 5% extra work, and see the harness detect it.
- A profile of the benchmark shows the time in the code under test, not in setup or random number generation.
- Before and after figures reproduce on a second machine in direction and approximate size.

## References

- [benchstat](https://pkg.go.dev/golang.org/x/perf/cmd/benchstat)
- [JMH samples](https://github.com/openjdk/jmh/tree/master/jmh-samples/src/main/java/org/openjdk/jmh/samples)
- [Producing Wrong Data Without Doing Anything Obviously Wrong (Mytkowicz et al.)](https://dl.acm.org/doi/10.1145/1508244.1508275)
