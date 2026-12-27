---
name: serve-open-models-with-vllm
description: Deploy and tune a vLLM server for an open-weight model, covering KV cache sizing, batching limits, tool-call parsing, adapters, load tests and exposure. Use when requests are preempted, the server runs out of GPU memory at startup, waiting requests pile up, tool calls come back as plain text, or vLLM is about to face untrusted clients. Not for one developer's laptop; see run-local-models.
license: MIT
metadata:
  subcategory: operations
  technologies: vllm
  stage: operate
  level: senior
  environment: cloud
  tools: bash, curl
  outputs: serving command, load-test results, alert rules, proxy allow-list
  related: run-local-models, fine-tune-llms-with-lora, reduce-llm-latency, serve-models-at-low-latency, quantize-neural-networks
  version: '1.0'
  provenance: original
---

# Serve open models with vLLM

Defaults change between releases, so pin the image tag and read the documentation for that version. The figures here come from the docs current at v0.36.

## Workflow

1. **Do the memory sum.** Weights plus KV cache must fit. KV bytes per token are `2 x layers x kv_heads x head_dim x bytes_per_value`; multiply by the concurrent tokens you expect, not by the model's advertised maximum context.
2. **Cap the context** with `--max-model-len` at what your traffic uses. A single maximum-length request can otherwise claim most of the cache.
3. **Start plainly, then read the startup log** for the KV cache size and the maximum concurrency it implies.

```bash
vllm serve "$MODEL" \
  --revision "$COMMIT" \
  --max-model-len 16384 \
  --tensor-parallel-size 2 \
  --generation-config vllm \
  --enable-auto-tool-choice --tool-call-parser "$PARSER"
```

4. **Load-test at a finite arrival rate.** `vllm bench serve` defaults `--request-rate` to infinity, which sends everything at time zero and measures queueing. Sweep the rate and report `--goodput ttft:500 tpot:50` with your own targets.
5. **Tune one limit at a time** using the table.
6. **Put a reverse proxy in front** that forwards only the paths you intend to offer.

## Decisions

| Signal | Change |
|---|---|
| `vllm:num_preemptions` climbing | Lower `--max-num-seqs`, shorten context, or add GPUs. A preempted request is recomputed from the start |
| `vllm:num_requests_waiting` high, `vllm:kv_cache_usage_perc` low | The batch limit is the constraint; raise `--max-num-seqs` |
| Token gaps spike when long prompts arrive | Lower `--max-num-batched-tokens` (about 2048) |
| First token slow, gaps fine | Raise `--max-num-batched-tokens`; above 8192 favours throughput |

## Pitfalls

- **`--api-key` guards only some prefixes**, such as `/v1`. `/tokenize`, `/pooling`, `/score`, `/invocations` and `/metrics` answer without it.
- **`--gpu-memory-utilization` copied from an old guide.** On recent CUDA builds leaving it unset is the recommendation, and a number becomes a hard cap for the instance. Older releases behave differently.
- **Sampling you never asked for.** The server adopts the model repository's `generation_config.json`; `--generation-config vllm` turns that off.
- **Tool calls returned as text.** The parser must match the model family's format. With `tool_choice` set to `auto`, arguments are not grammar-constrained unless the tool sets `strict: true` or the server sets `--tool-strict-level`.
- **Adapters rejected.** `--max-lora-rank` defaults to 16, so a rank-32 adapter needs it raised; `--max-loras` defaults to 1 per batch.
- **Shared prefix cache across tenants** leaks through timing. Send a per-tenant `cache_salt`.
- **`VLLM_SERVER_DEV_MODE=1` in production** exposes control endpoints.

## Verify

- At the target rate, p99 time to first token and inter-token latency meet their limits with zero preemptions over ten minutes.
- Benchmark repeats use fresh prompts or a cache reset. Otherwise the second run is flattered by prefix hits.
- From outside, `curl -s -o /dev/null -w '%{http_code}' "$PUBLIC_URL/metrics"` is refused by the proxy.
- A fixed prompt set scores the same as the reference implementation within noise, which catches a wrong chat template or silent quantisation fallback.

## References

- [vLLM optimization and tuning](https://docs.vllm.ai/en/latest/configuration/optimization/)
- [vLLM security guide](https://docs.vllm.ai/en/latest/usage/security/)
- [vLLM benchmark CLI](https://docs.vllm.ai/en/latest/benchmarking/cli/)
- [vLLM metrics](https://docs.vllm.ai/en/latest/usage/metrics/)
