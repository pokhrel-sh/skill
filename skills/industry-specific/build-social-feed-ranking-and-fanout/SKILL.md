---
name: build-social-feed-ranking-and-fanout
description: Build a home feed with the right mix of write-time and read-time fanout, stable pagination, visibility checks and ranking that can be evaluated. Use when posting by popular accounts causes write storms, feeds load slowly, deleted or blocked content still shows, items repeat while scrolling, or a chronological feed must become ranked. Not for general item recommendation models; see build-recommendation-models.
license: MIT
metadata:
  subcategory: platforms
  technologies: redis, sql, python
  stage: design
  level: senior
  environment: social platform backend
  tools: load generator
  outputs: fanout policy, timeline store, ranking pipeline, feed experiment plan
  related: build-recommendation-models, design-hot-key-and-celebrity-mitigation, implement-cursor-pagination, analyze-ab-tests, build-content-moderation-pipeline
  version: '1.0'
  provenance: original
---

# Build social feed ranking and fanout

End state: a feed page is served within its latency target regardless of who posted, never shows what the viewer may not see, and ranking changes are judged by experiments.

## Workflow

1. **Measure the graph:** distribution of followers per account, follows per user, posts per day, and share of users active this week. These four numbers decide the architecture; averages do not, because the tail does the damage.
2. **Split fanout by author.**
   - Ordinary authors: push the post ID into each active follower's timeline.
   - Accounts above a follower threshold: store once, and merge at read.
   Start the threshold where one post's fanout would exceed your target delivery delay at current worker throughput.
3. **Do not push to inactive users.** Rebuild their timeline when they return. This usually removes a large part of the writes.
4. **Store IDs and scores only**, capped at several hundred entries per user. Hydrate content at read, so edits and deletions take effect at once.
5. **Filter at read, always:** blocks, mutes, privacy changes, deletions and moderation. Filtering at write alone cannot undo what was already pushed. Over-fetch to compensate, for example 60 candidates for a page of 20.
6. **Rank in stages:** gather candidates, apply a light score, then a heavier model on a few hundred, then rules for author diversity, repeated topics and freshness.
7. **Freeze the ranked list for the session.** Paginate over that snapshot by cursor and offer "new posts" separately.

## Decisions

- **Pure read-time fanout** is adequate while users follow at most a few hundred accounts and posts are indexed by author and time. Begin there; add push when read latency demands it.
- **Objective:** predict several actions (reply, share, hide, long view) and combine with explicit weights. A single click objective favours bait.
- **Chronological option:** offer it. In the EU, Article 27 of the Digital Services Act (Regulation (EU) 2022/2065) requires platforms to state the main parameters of recommender systems and any options to change them. Article 38 obliges very large platforms to provide an option not based on profiling. Confirm your category with counsel.

## Pitfalls

- An offset into a re-ranked list produces duplicates and gaps. New arrivals shift everything.
- Unfollow leaves old posts in the pushed timeline. Remove lazily with the read filter, and clean up in the background.
- Fanout retried from the start after a crash doubles entries. Use a set keyed by post ID and checkpoint the follower cursor.
- Training on what the current ranker displayed reinforces it. Record position and propensity, and keep a small slice of exploration.
- Engagement rises for two weeks from novelty. Judge on longer retention, hides and reports as well.
- Counters (likes) on a viral post are a hot row. Aggregate in shards and accept approximate display.
- New users with no follows get an empty page. Plan a cold-start source.

## Verify

- Publish from an account with the largest follower count in a load test. Delivery delay for ordinary authors must not change.
- Block an author, then reload; none of their posts or reshares appear, including in cached pages.
- Scroll 500 items while posts arrive; no ID repeats.
- Restart fanout workers mid-job and compare timelines with a read-time computed truth for sampled users.
- Hold back a long-term control group from ranking changes to observe cumulative effects.

## References

- [Silberstein et al., Feeding Frenzy: selectively materializing users' event feeds](https://doi.org/10.1145/1807167.1807257)
- [Digital Services Act, Regulation (EU) 2022/2065](https://eur-lex.europa.eu/eli/reg/2022/2065/oj/eng)
- [Redis sorted sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/)
