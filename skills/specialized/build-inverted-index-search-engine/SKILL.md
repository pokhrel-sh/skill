---
name: build-inverted-index-search-engine
description: Implement a full-text search core with analysis, compressed postings, BM25 scoring, early termination and segment-based updates. Use when building an embedded or custom search engine, when LIKE '%term%' scans are too slow and an external engine is not allowed, or when multi-term queries touch every posting. Not for operating Elasticsearch; see manage-elasticsearch-mappings-and-shards.
license: MIT
metadata:
  subcategory: search-and-ads
  technologies: information retrieval, lucene, rust, c++
  stage: implement
  level: senior
  environment: any
  tools: none
  outputs: index format, query executor, relevance and latency benchmarks
  related: manage-elasticsearch-mappings-and-shards, build-learning-to-rank, build-autocomplete-service, build-log-structured-storage-engine, implement-hybrid-search
  version: '1.0'
  provenance: original
---

# Build an inverted index search engine

End state: top-k results identical to an exhaustive scorer, returned while skipping most postings, from an index that accepts writes without rebuilding.

## Discover

Try SQLite FTS5, Tantivy or Lucene first and write down what they cannot do. Common honest reasons are a custom scoring structure, a hard size limit or an unsupported platform.

## Workflow

1. **Fix the analyser and version it.** Tokeniser, case folding, Unicode normalisation and stemming must be the same code at index and query time. Store the analyser version in the index header; a mismatch returns zero hits rather than an error.
2. **Build an exhaustive scorer first.** It is slow and correct, and becomes the oracle for every optimisation.
3. **Lay out postings per term** as blocks of 128 document IDs, delta-encoded and bit-packed, with frequencies in a parallel block and positions in a separate stream. Queries without phrases then never read positions.
4. **Add block metadata**: the last document ID and the maximum score contribution of each block. The first gives skipping; the second permits early termination.
5. **Store the term dictionary** as an FST or a sorted block file with a sparse in-memory index, so that prefix scans work.
6. **Execute conjunctions by leapfrogging** from the rarest term, and disjunctions with block-max WAND: skip a block when the sum of its bounds cannot beat the current k-th score.
7. **Write immutable segments.** Buffer in memory, flush, and merge in tiers. Deletions are a bitmap applied during iteration and disappear at merge.
8. **Publish atomically**: fsync segment files, write a new manifest, fsync, rename, fsync the directory. Readers keep the manifest they opened.

## Scoring

BM25 with `k1 = 1.2` and `b = 0.75` is a reasonable start. Lower `b` for titles and short fields, where length says little about relevance. Combine fields by mixing term frequencies before saturation (BM25F). Summing separate field scores lets a document that repeats one word in five fields beat one that matches both words.

## Pitfalls

- Statistics include deleted documents until a merge, so scores shift after compaction with no content change. Ties need a stable secondary key.
- IDF computed per shard makes scores incomparable across small shards.
- Block-max scores depend on `k1`, `b` and average length. Changing these parameters invalidates stored bounds and silently drops correct results.
- Stop-word removal breaks phrases such as "to be or not to be". With block skipping, common words are cheap enough to keep.
- One huge merge can stall ingestion and double disk usage for its duration. Cap the merged segment size.
- CJK text has no spaces, so a whitespace tokeniser indexes whole sentences as terms. Use bigrams or a segmenter.

## Verify

- For 10,000 random queries, the optimised top 10 equals the exhaustive result in documents and scores.
- Log postings decoded per query. For two-term queries with one common word, it should be a small fraction of the list.
- Kill the process at random points during flush and merge. Reopening always yields a valid manifest.
- Report median and 99th-percentile latency separately for one-word, conjunctive and phrase queries, using logged queries rather than random dictionary words.

## References

- [Lucene 10 index file formats](https://lucene.apache.org/core/10_0_0/core/org/apache/lucene/codecs/lucene100/package-summary.html)
- [Ding and Suel, block-max indexes](https://dl.acm.org/doi/10.1145/2009916.2010048)
- [Tantivy architecture](https://github.com/quickwit-oss/tantivy/blob/main/ARCHITECTURE.md)
- [SQLite FTS5](https://www.sqlite.org/fts5.html)
