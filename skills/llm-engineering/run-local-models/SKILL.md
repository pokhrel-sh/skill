---
name: run-local-models
description: Run open-weight language models on a laptop or workstation with Ollama or llama.cpp, choosing quantisation, context size and GPU offload that fit the memory available. Use when a local model forgets the start of the prompt, generation is slow because layers spilled to CPU, memory runs out as context grows, or data may not leave the machine. Not for multi-user production serving; see serve-open-models-with-vllm.
license: MIT
metadata:
  subcategory: operations
  technologies: ollama, llama.cpp
  stage: implement
  level: mid
  environment: local
  tools: bash, curl
  outputs: working local endpoint, recorded model file and settings
  related: serve-open-models-with-vllm, quantize-neural-networks, protect-private-data-in-llm-apps, build-llm-evaluation-suites
  version: '1.0'
  provenance: original
---

# Run local models

## Workflow

1. **Budget memory in two parts.** Weights are roughly the size of the model file. KV cache grows linearly with context: a model with 32 layers, 8 KV heads and 128-wide heads uses 128 KiB per token at 16-bit, so 32k tokens cost another 4 GiB.
2. **Pick quantisation last.** Choose the task-capable model first, then the largest quantisation that leaves room for the context. A 4-bit medium variant (`Q4_K_M`) is the usual starting point; compare against 8-bit on your own cases before going lower.
3. **Set the context explicitly.** This is the most common cause of "the model ignored my document".
4. **Check where it is running** before blaming the model for being slow.
5. **Pin what you tested**: file hash or full tag, runtime version, context, template.

Ollama, with a context the OpenAI-compatible endpoint will honour:

```bash
printf 'FROM %s\nPARAMETER num_ctx 32768\n' "$BASE_MODEL" > Modelfile
ollama create my-model-32k -f Modelfile
ollama run my-model-32k "Reply with OK"
ollama ps
```

`ollama ps` shows the CPU/GPU split under PROCESSOR and the context actually loaded under CONTEXT.

llama.cpp, with an explicit file and API key:

```bash
llama-server -m "$MODEL_GGUF" -c 32768 -ngl 99 --api-key "$LOCAL_KEY" --metrics
```

## Decisions

| Situation | Choose |
|---|---|
| Quick setup, model switching, desktop tools | Ollama |
| Control of slots, cache types, templates and offload | `llama-server` |
| Model slightly too big for VRAM, mixture-of-experts | `--cpu-moe` keeps expert weights on the CPU |
| Context too big, weights fit | Quantise the KV cache: `OLLAMA_KV_CACHE_TYPE=q8_0`, or `-ctk q8_0 -ctv q8_0` |

## Pitfalls

- **Ollama's default context depends on VRAM**, starting at 4k tokens below 24 GiB. The same script therefore behaves differently on two machines.
- **The OpenAI-compatible API in Ollama has no field for context size.** Put it in a Modelfile or set `OLLAMA_CONTEXT_LENGTH` on the server.
- **llama.cpp fits unset arguments to memory.** With `-c` left out, it may reduce context to make the model load. Read the startup log or pass the value.
- **Parallel slots share the budget.** More simultaneous requests need more cache.
- **Cold starts.** Ollama unloads an idle model after five minutes; set `keep_alive` to `-1` to hold it.
- **`OLLAMA_HOST=0.0.0.0` publishes an unauthenticated API** to the whole network. Tunnel over SSH instead.
- **Requantising a quantised file** degrades it badly. Start from the 16-bit original.

## Verify

- Put a random code word in the first line of a prompt that nearly fills the window and ask for it at the end. Failure means truncation.
- `ollama ps` reports 100% GPU, or the split you chose on purpose.
- Disconnect the network and repeat a request, if privacy was the reason for going local.
- Your task cases pass at the chosen quantisation about as often as at 8-bit.

## References

- [Ollama context length](https://docs.ollama.com/context-length)
- [Ollama FAQ](https://docs.ollama.com/faq)
- [llama.cpp server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
- [llama.cpp quantize README](https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md)
