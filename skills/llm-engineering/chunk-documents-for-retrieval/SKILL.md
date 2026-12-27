---
name: chunk-documents-for-retrieval
description: Split documents into retrievable units that keep their meaning, using structure, token limits and added context, and choose sizes by measured recall. Use when retrieved snippets start mid-sentence, when tables or code are cut apart, when "it" or "the company" has no referent in a chunk, or when picking chunk size and overlap.
license: MIT
metadata:
  subcategory: retrieval
  technologies: any
  stage: implement
  level: mid
  environment: any
  tools: python, tokenizer
  outputs: chunker, chunk metadata, size comparison
  related: build-retrieval-augmented-generation, choose-embedding-models, evaluate-retrieval-quality, diagnose-poor-rag-answers
  version: '1.0'
  provenance: original
---

# Chunk documents for retrieval

End state: any chunk read alone tells you what it is about, fits the embedding model without truncation, and can be mapped back to its exact place in the source.

## Workflow

1. **Find the embedding model's real limit** and count with its own tokenizer. In Sentence Transformers, `model.max_seq_length` is the cut-off and text beyond it is dropped without an error. Several popular small models stop at 256 or 512 tokens, so an "800-token chunk" is indexed by its first third.
2. **Split on structure first**: headings, then paragraphs, then sentences. Fall back to a fixed token window only inside an oversized paragraph.
3. **Treat some blocks as atomic.** Keep a code function, a list with its lead-in sentence, and a table together. For a table that is too long, repeat the header row in each piece.
4. **Prepend the section path** (`Handbook > Leave > Parental leave`) to the text that gets embedded and keyword-indexed. It is the cheapest fix for chunks whose subject appears only in the heading.
5. **Consider generated context for ambiguous corpora** such as filings, contracts or meeting notes. A model writes one or two sentences placing the chunk within its document. Order the prompt with the full document first so it is cached across that document's chunks.
6. **Separate what you match from what you send.** Index small units and return the parent section. This gives precise matching and complete evidence, and merges neighbours that both hit.
7. **Store offsets**: document id, start and end character, ordinal, page. Citations, neighbour expansion and re-chunking all depend on them.

## Decisions

| Content | Start at | Then measure |
|---|---|---|
| FAQ, tickets | One item per chunk | Splitting long threads by message |
| Prose manuals | 200-400 tokens, parent section returned | 100 and 800 |
| Legal, policy | One clause with its ancestors' titles | Merging definitions into referring clauses |
| Source code | Function or class with file path and signature | Adding the docstring as a separate entry |
| Transcripts | Speaker turns grouped by topic | Window with overlap |

Overlap repairs cuts made at arbitrary positions. With structural splitting try zero first, because overlap inflates the index and fills the top results with near-duplicates of the same text.

## Pitfalls

- **Comparing sizes at equal k.** Ten 800-token chunks carry four times the text of ten 200-token ones, so the large size looks better. Compare at an equal token budget.
- **Character counts used as token counts.** The ratio is far lower for code, CJK text, URLs and hex strings than for English.
- **Boilerplate chunks.** Legal footers and navigation text match everything weakly. Drop chunks whose text recurs across a large share of documents.
- **Judging by reading a few splits.** They look sensible at every size; only recall on labelled questions separates them.
- **Evaluation labels stored as chunk ids.** They break at the next re-chunk. Label with document id and character span, and count a hit when spans overlap.

## Verify

- Histogram token counts with the embedding tokenizer. Nothing exceeds the limit, and the spike of tiny fragments is gone.
- Concatenating chunks by offset reproduces the document, apart from intentionally dropped boilerplate.
- Give ten random chunks to someone without the source. They can name the subject of each one.
- Recall at a fixed token budget is recorded for at least three configurations.

## References

- [Contextual retrieval](https://www.anthropic.com/engineering/contextual-retrieval)
- [SentenceTransformer API](https://sbert.net/docs/package_reference/sentence_transformer/model.html)
