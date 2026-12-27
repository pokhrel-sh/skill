---
name: build-retrieval-augmented-generation
description: Build a question-answering pipeline over private documents, from ingestion and permissions to cited answers, in an order that keeps each stage measurable. Use when starting a RAG system, adding "chat with our docs", deciding between long context, search tools and a vector index, or when a prototype needs to become production quality. Not for debugging an existing one; see diagnose-poor-rag-answers.
license: MIT
metadata:
  subcategory: retrieval
  technologies: any
  stage: implement
  level: senior
  environment: backend service
  tools: python, search engine
  outputs: ingestion job, retrieval service, cited answer endpoint, evaluation set
  related: chunk-documents-for-retrieval, implement-hybrid-search, evaluate-retrieval-quality, rerank-retrieved-passages, diagnose-poor-rag-answers
  version: '1.0'
  provenance: original
---

# Build retrieval-augmented generation

End state: answers cite passages the asking user is allowed to read, deleted documents stop appearing within a stated time, and retrieval and generation each have their own score.

## Decisions

Check whether you need an index at all.

| Corpus and question | Start with |
|---|---|
| Fits comfortably in the context window and changes rarely | Whole corpus in a cached prefix |
| Exact identifiers, code, logs | Keyword or regex search exposed as a tool |
| Prose, varied phrasing | Hybrid keyword plus vector retrieval |
| Multi-hop or comparative questions | Search as a tool in a loop, capped at a few calls |
| "How many", "list all", totals | SQL or an aggregation. Top-k retrieval cannot count |

## Workflow

1. **Write 50 questions with the source passage for each** before ingesting. Include unanswerable ones and ones only some roles may see.
2. **Parse and look.** Open the extracted text of the ten ugliest files. Lost table structure, repeated headers and two-column reading order sink retrieval before any model is involved.
3. **Store per chunk**: stable document id, content hash, title and section path, source URL, access-control principals, modified time, embedding model and version. Backfilling these later means re-ingesting.
4. **Make ingestion an idempotent sync**: upsert by document id and hash, then delete chunks whose parent vanished. Edited documents that shrink leave orphaned tail chunks unless you delete by document id first.
5. **Get keyword search working and measure recall@k**, then add vectors, fusion and a reranker one at a time. Keep each only if recall or rank improves on your questions.
6. **Filter by permission inside the search query.** Filtering afterwards returns short or empty lists and leaks existence through counts and timings.
7. **Assemble the prompt** with an id, title and date for every passage, passages before the question, and near-duplicates collapsed so five copies of one policy do not crowd out the exception.
8. **Demand citations by passage id**, verify them in code, and render the link from your metadata rather than from model text.

## Pitfalls

- **Embedding the raw follow-up.** "What about contractors?" retrieves nothing useful. Rewrite it into a standalone query from the conversation, and log the rewrite.
- **A framework's default chunk size and k accepted as facts.** They were chosen for a demo corpus.
- **Changing the embedding model in place.** Old and new vectors share no space, yet a matching dimension lets the query run and return nonsense. Build a second index and switch an alias.
- **Retrieved text treated as trusted.** Any author of an indexed page can address your model. See `defend-against-prompt-injection`.
- **Stale and current versions of one policy both indexed.** The model blends them. Filter to the effective version or pass the dates and say which wins.

## Verify

- Recall@k on the question set, plus answer correctness when the gold passage is supplied by hand. The gap between the two tells you which half to work on.
- Log in as a user without access and ask about a restricted document: no citation, no hint that it exists.
- Delete a source document and time how long until it can no longer be cited.
- Unanswerable questions yield an abstention, not a nearby fact.

## References

- [Contextual retrieval](https://www.anthropic.com/engineering/contextual-retrieval)
- [Sentence Transformers retrieve and re-rank](https://sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html)
- [Lost in the middle](https://arxiv.org/abs/2307.03172)
