---
name: design-search-and-filter-experiences
description: Specify search boxes, suggestions, facets, sorting, result lists and zero-result recovery so people can narrow to an answer and share it. Use when users report "search doesn't find anything", when picking one filter makes the other options vanish, when facet counts are wrong, when results jump while typing, or when a list has outgrown scanning. Not for index relevance tuning or for deciding categories; see design-information-architecture.
license: MIT
metadata:
  subcategory: structure
  technologies: html, elasticsearch, any
  stage: design
  level: mid
  environment: browser
  tools: search logs, browser devtools
  outputs: search and filter specification, zero-result plan, query log metrics
  related: design-information-architecture, sync-url-state-with-ui, design-data-tables, design-empty-states, internationalize-frontend-with-icu-messages
  version: '1.0'
  provenance: original
---

# Design search and filter experiences

End state: a query or filter set always shows what is applied, how many results it gives and how to loosen it, and the whole state lives in the URL.

## Discover

- Read the top 200 queries and the top 50 with zero results. Classify each: exact item, category, attribute, question, misspelling. The mix decides whether autocomplete, facets or synonyms pay off first.
- Measure the share of searches followed by a click, and the share followed by another search. Reformulation is the clearest sign of failure.

## Workflow

1. **Pick the interaction**: known item means suggestions; exploration means facets; both means a search box above a faceted list.
2. **Define filter logic explicitly.** Within one group, options combine with OR. Between groups, AND. Exceptions such as "has all of these features" need a visible label.
3. **Count each facet with its own group's selection ignored.** Otherwise choosing one brand drops every other brand to zero. In Elasticsearch this means applying the selection as `post_filter`, or running one filtered aggregation per facet.
4. **Show applied filters as removable chips** above the results, with a clear-all, in the order they were added.
5. **Choose when filters apply**: instantly on desktop if results return within about a second; on a phone sheet, batch them behind "Show 48 results" with a live count.
6. **Handle zero results in order**: correct the spelling and say so, name the filter whose removal gives the most results with its count, then offer the nearest category. Never silently broaden.
7. **Write a results contract**: matched terms highlighted, total count, sort key named, and why something is ranked first if it is sponsored.
8. **Announce the count** through a `role="status"` region after results settle (WCAG 4.1.3), without moving focus out of the input.
9. **Keep query, filters, sort and page in the URL**, resetting page to 1 whenever any other part changes.

## Decisions

- **Suggestions while typing**: start after two characters, debounce around 150-250 ms, cap at 8-10 on desktop.
- **Sort defaults** to relevance with a query and to recency or popularity without one. A sticky "Newest" choice carried into a text search looks like broken relevance.
- **Infinite scroll** suits browsing feeds. Use pages or "load more" if people compare, return to or cite a position.
- **Facet order** by usage, options by count, except natural scales such as size or rating.

## Pitfalls

- **Out-of-order responses.** The answer for "sho" arrives after "shoes" and overwrites it. Abort or discard all but the latest.
- **Enter during IME composition** submits half-typed Japanese or Chinese. Ignore keydown while `event.isComposing` is true.
- **Selecting the first suggestion automatically** hijacks people who typed exactly what they meant.
- **Disabled zero-count options that vanish** make the panel jump under the pointer. Keep them in place, dimmed, for groups shorter than a screen.
- **Case, accent and hyphen variants** ("wifi", "Wi-Fi", "wi fi") each need a test query.
- **Clearing the input also clears filters** in some designs. Keep the two independent.

## Verify

- Replay the top 50 zero-result queries; each now returns something relevant or a specific way forward.
- Select one option in every facet group; siblings in that group still show non-zero counts where data exists.
- Copy the URL into a private window and get the identical list, sort and chips.
- Throttle the network, type quickly, and confirm that the final list matches the final text.
- Operate suggestions by keyboard against the combobox pattern: Down enters, Escape closes and keeps the text.

## References

- [ARIA APG: Combobox pattern](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/)
- [Elasticsearch: Filter search results with post_filter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results)
- [WCAG 2.2: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)
