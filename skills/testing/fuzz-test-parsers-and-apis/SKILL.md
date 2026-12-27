---
name: fuzz-test-parsers-and-apis
description: Fuzz parsers, decoders and HTTP APIs with coverage-guided or schema-based tools, giving them seeds, dictionaries, oracles and a CI budget. Use when code parses untrusted bytes, a fuzzer reports no crashes after hours with flat coverage, malformed requests produce 500 responses, or crash inputs keep getting lost. Test only systems you own or may test. Not for compiler correctness; see fuzz-compilers-differentially.
license: MIT
metadata:
  subcategory: advanced
  technologies: go, c++, libfuzzer, openapi, schemathesis
  stage: test
  level: senior
  environment: any
  tools: go fuzzing, libfuzzer, schemathesis, clusterfuzzlite
  outputs: fuzz targets, seed corpus, regression inputs, scheduled fuzz job
  related: write-property-based-tests, find-memory-bugs-with-sanitizers, fuzz-compilers-differentially, write-security-regression-tests
  version: '1.0'
  provenance: original
---

# Fuzz test parsers and APIs

End state: every parser of untrusted input has a target that reaches its deep code, crashes become permanent regression inputs, and fuzzing continues on a schedule.

## Workflow

1. **Write a small deterministic target**: bytes in, no network, no global state, no logging. Above a millisecond or so per input, the search becomes slow.
2. **Add an oracle beyond crashing.** Parse, serialise, parse again and compare; or compare with a second implementation; or check an output size limit. In memory-safe languages crash-only targets find little.

   ```go
   func FuzzParse(f *testing.F) {
       f.Add([]byte("v1;a=1"))
       f.Fuzz(func(t *testing.T, b []byte) {
           m, err := Parse(b)
           if err != nil {
               return
           }
           again, err := Parse(m.Marshal())
           if err != nil || !reflect.DeepEqual(m, again) {
               t.Fatalf("round trip changed %+v into %+v: %v", m, again, err)
           }
       })
   }
   ```

3. **Seed with real files**, small and varied, from the test fixtures and past bug reports.
4. **Build with sanitizers** in C and C++: `clang -g -O1 -fsanitize=fuzzer,address,undefined`. Without them, many overflows do not crash.
5. **Run with limits.** Go accepts one target in one package per run and never stops without a time limit: `go test -run='^$' -fuzz='^FuzzParse$' -fuzztime=5m ./parser`. In libFuzzer set `-timeout=5 -rss_limit_mb=2048`; the default timeout is 1,200 s, so hangs go unnoticed. Give `-max_len` when the inputs that matter are large.
6. **Keep what is found.** Go writes failing inputs to `testdata/fuzz/FuzzParse/`, and plain `go test` then runs them forever. Commit them. The *generated* corpus is in the build cache, which CI discards: persist `$(go env GOCACHE)/fuzz`, or each run starts from nothing. Shrink a libFuzzer corpus with `-merge=1 NEW_DIR OLD_DIR`.
7. **Schedule**: a few minutes on pull requests that touch the parser, hours nightly. ClusterFuzzLite arranges both in GitHub Actions.

## Reading "no crashes"

Look at coverage of the target after the run. If it is flat, something blocks progress: a checksum, a magic number, compression or a signature. Bypass the check in the fuzz build, supply a `-dict` file with format keywords, or fuzz the layer beneath. An hour without crashes at 15% coverage is a result about the harness, not the parser.

## HTTP APIs

```bash
st run "$API_URL/openapi.json" --max-examples 200 --rate-limit 100/s --report-junit-path fuzz.xml
```

Schemathesis tests valid and invalid data and chained calls by default. Aim at a disposable environment, since it will call `DELETE`. Fix `not_a_server_error` findings first; schema mismatches often show that the document is wrong rather than the code. If nearly all responses are 401 or 404, only the front door was tested: supply authentication and links between operations.

## Pitfalls

- **Swallowing panics** inside the target removes the signal.
- **Nondeterminism** (map order, time) gives crashes that do not reproduce and confuses coverage feedback.
- **Fixing the crash, not the class.** After an unchecked length, search for all reads of that kind.
- **Publishing crash files** from a public CI job exposes unfixed vulnerabilities. Keep artifacts private.

## Verify

- Plant an out-of-bounds read behind the format's first check. The fuzzer finds it within the nightly budget.
- Remove a committed crash input's fix. Ordinary unit tests fail without any fuzzing flag.
- Coverage of the second nightly run begins where the first one ended.

## References

- [Go fuzzing](https://go.dev/doc/security/fuzz/)
- [libFuzzer options](https://llvm.org/docs/LibFuzzer.html)
- [ClusterFuzzLite](https://google.github.io/clusterfuzzlite/)
- [Schemathesis documentation](https://schemathesis.readthedocs.io/en/stable/)
