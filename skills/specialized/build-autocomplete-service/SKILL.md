---
name: build-autocomplete-service
description: Serve ranked type-ahead suggestions within a keystroke budget, with typo tolerance, freshness and safe content. Use when suggestions lag behind typing, show results for an earlier prefix, never surface trending queries, or expose offensive or private search terms. Not for the results page itself; see build-inverted-index-search-engine.
license: MIT
metadata:
  subcategory: search-and-ads
  technologies: search, redis, elasticsearch
  stage: implement
  level: mid
  environment: backend service and browser
  tools: load generator
  outputs: suggestion index, api, client logic, offline evaluation
  related: build-inverted-index-search-engine, build-learning-to-rank, design-search-and-filter-experiences, implement-distributed-rate-limiting, manage-elasticsearch-mappings-and-shards
  version: '1.0'
  provenance: original
---

# Build an autocomplete service

End state: suggestions for the current prefix appear within about 100 ms of the keystroke at the 95th percentile, and a stale or unsafe suggestion cannot be displayed.

## Workflow

1. **Choose the corpus.** Popular past queries make better suggestions than document titles, because users type queries. Mix entities (products, people) in as a separate, labelled group.
2. **Clean the query log.** Lowercase, collapse whitespace, count distinct users instead of raw events, and require a minimum such as 20 users within the window. The threshold blocks both manipulation by one person and leakage of personal text such as names or card numbers typed into the box.
3. **Precompute the top results per prefix.** Walk each query's prefixes and keep the best 10 to 20. Prefixes of one to three characters receive most traffic and have the largest candidate sets, so serve them from memory or the CDN.
4. **Rank by decayed popularity**: `score = score * 0.5^(dt/half_life) + 1`. Use a short half-life for trending and a long one for the base, then add the two.
5. **Add typo tolerance as a fallback.** Run exact prefix first; only if fewer than the wanted number return, allow one edit from about four characters and never in the first character. Fuzzy matches always rank below exact ones.
6. **Match inside phrases** by indexing each word start, so "shoes" finds "running shoes".
7. **Write the client carefully**: debounce 50 to 100 ms, cancel the previous request with `AbortController`, and discard any response whose prefix differs from the current input. Cache by prefix within the session.

## Decisions

| Scale | Storage |
|---|---|
| Up to a few hundred thousand entries | Sorted array or FST in process, rebuilt hourly |
| Shared among services, moderate updates | Redis sorted set per hot prefix |
| Already operating Elasticsearch or OpenSearch | `completion` field, which is an in-memory FST; filters need contexts defined in the mapping |
| Rich ranking and personalisation | Retrieve 100 candidates by prefix, rerank with a small model |

## Pitfalls

- **Click-through feedback locks in the leaders.** What is displayed gets clicked. Record impressions with position and reserve a slot for exploration.
- `n-gram` analysers on the query side as well as the index side match everything. Use the edge n-gram analyser for indexing only.
- With input method editors, `input` events fire during composition. Wait for `compositionend`, or Japanese and Chinese users see nonsense requests.
- Length normalisation: "iphone" and "iphone 15 case" share prefixes, and without a completion penalty the short query fills every slot.
- A blocklist applied at build time leaves yesterday's index serving a banned term. Filter at serve time too, with a list that updates in minutes.
- Suggestions built across tenants leak one customer's names to another.

## Verify

- Replay logged sessions keystroke by keystroke and report mean reciprocal rank and the average characters typed before the final query appears.
- Delay responses randomly in a browser test; the list always corresponds to the text in the box.
- Load test with the real prefix distribution, since uniform prefixes hide the hot one-letter case.
- Keyboard and screen-reader behaviour follows the ARIA combobox pattern.
- Adding a term to the blocklist removes it from responses within the stated time.

## References

- [Elasticsearch completion suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters)
- [ARIA combobox pattern](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/)
- [AbortController on MDN](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)
