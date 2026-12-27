---
name: diagnose-poor-rag-answers
description: Locate the failing stage of a retrieval-augmented system by following single bad answers through parsing, indexing, retrieval, prompt assembly and generation. Use when a document chatbot says "I don't know" although the answer is documented, gives outdated or partial answers, cites the wrong page, or got worse after a change. Not for building the pipeline; see build-retrieval-augmented-generation.
license: MIT
metadata:
  subcategory: retrieval
  technologies: any
  stage: debug
  level: mid
  environment: backend service
  tools: python, sql client
  outputs: failure table by stage, targeted fix, regression cases
  related: evaluate-retrieval-quality, chunk-documents-for-retrieval, reduce-llm-hallucinations, implement-hybrid-search, build-retrieval-augmented-generation
  version: '1.0'
  provenance: original
---

# Diagnose poor RAG answers

End state: every sampled failure is assigned to exactly one stage, and work goes to the stage that owns most of them.

## Workflow

Take 30 bad answers. For each, walk forward and stop at the first "no".

1. **Is the fact in the source system?** Around here you often find that the documentation is wrong or missing.
2. **Is it in the extracted text?** Search the stored text for a distinctive phrase, not the PDF. Scanned pages, merged table cells and hyphenated line breaks fail here.
3. **Is it in the index, in one piece?** Look the chunk up by document id. Check that it was not truncated by the embedding limit, and that its modified time matches the source.
4. **Is it retrievable by this user?** Rerun the logged query with filters off. If it appears, the access list, tenant, language or date filter removed it.
5. **Is it in the candidates?** Record its rank from each retriever. Then query using the passage's own wording. Found that way means vocabulary mismatch; still absent means an index or embedding fault.
6. **Did it survive reranking, deduplication and the token budget?** Compare the candidate list with the prompt actually sent.
7. **Given the prompt, was the answer right?** Replay the exact logged prompt. Then replay with only the gold passage. Success now means distraction or conflict; failure means the generator or its instructions.

## Decisions

| First failing step | Fix |
|---|---|
| 2 | Better parser or OCR for that file type. No prompt change will help |
| 3 | Re-chunk, repair sync, backfill |
| 5, vocabulary | Hybrid search, query rewriting, contextual prefixes |
| 5, follow-up question | Rewrite into a standalone query using the conversation |
| 6 | Deeper candidates, better reranker, larger budget |
| 7, distracted | Fewer passages, stronger ones first and last, dates shown |
| 7, wrong with gold only | Prompt, output format or model |

## Pitfalls

- **Starting at the prompt.** It is the easiest thing to change and usually not the first broken stage.
- **Debugging with the user's text instead of the rewritten query.** The rewriter may have dropped the product name. Log both.
- **Similarity 0.83 taken as "a good match".** Scores have no absolute meaning. Compare with the score of the gold passage for the same query.
- **An aggregate question.** "How many sites have X" cannot be answered from ten passages, however good they are. Route it to structured data.
- **Two valid documents that disagree.** The model picks one and looks wrong half the time. That is a content or versioning problem; surface both with dates.
- **Fixing one query with a synonym or a boost.** Add it to the labelled set first, then check the whole set for collateral damage.
- **Blaming the last deploy.** Compare corpus counts too: a failed sync that dropped 8% of documents looks exactly like a model regression.

## Verify

- The table of 30 failures shows a count per stage, and the fix targets the largest.
- After the fix, the same 30 queries are rerun and moved failures are tracked, since repairing stage 5 often exposes stage 7.
- The logged trace now holds original query, rewritten query, filters, candidate ids with ranks, final passage ids and prompt hash. If any was missing during this exercise, add it before closing.

## References

- [Lost in the middle](https://arxiv.org/abs/2307.03172)
- [Contextual retrieval](https://www.anthropic.com/engineering/contextual-retrieval)
- [Qdrant hybrid queries](https://qdrant.tech/documentation/search/hybrid-queries/)
