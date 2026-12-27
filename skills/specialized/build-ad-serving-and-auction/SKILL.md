---
name: build-ad-serving-and-auction
description: Build ad selection with targeting, calibrated bids, auction pricing, budget pacing, frequency caps and billable event tracking. Use when campaigns spend the whole budget by noon or overspend, advertisers dispute charges, revenue falls after a click-model change, or bid responses miss the exchange timeout. Not for ordering organic search results; see build-learning-to-rank.
license: MIT
metadata:
  subcategory: search-and-ads
  technologies: openrtb, redis, kafka
  stage: design
  level: staff
  environment: backend service
  tools: load generator, stream processor
  outputs: serving path, auction rules, pacing controller, billing ledger
  related: build-learning-to-rank, calibrate-predicted-probabilities, build-low-latency-trading-path, conduct-privacy-impact-assessment, build-fraud-detection-systems
  version: '1.0'
  provenance: original
---

# Build ad serving and auctions

End state: each request resolves within its deadline to an ad whose price can be recomputed from logs, and spend tracks the daily plan within a stated tolerance.

## Workflow

1. **Order the funnel by cost**: targeting lookup, then hard filters (budget, frequency, policy, blocked categories), then light scoring, then the click model on a few hundred survivors, then the auction.
2. **Rank by expected value per impression.** Convert every bid type to one unit: a cost-per-click bid becomes `bid * pCTR * 1000`; a cost-per-action bid also multiplies by the conversion probability. Add a quality term if user experience matters.
3. **Pick the pricing rule and freeze it in writing.**

   | Rule | Winner pays | Use |
   |---|---|---|
   | First price | Own bid | Open exchanges today |
   | Second price | Runner-up's value, or the floor | One slot, own marketplace |
   | Generalised second price | Just enough to keep the position | Several slots; not truthful, so bidders shade |

   In a click auction with quality ranking, the price per click is `next_rank_score / own_pCTR` plus the smallest currency unit.
4. **Pace continuously.** Set a planned spend curve that follows predicted traffic, not a flat line, and adjust a participation probability or bid multiplier every minute from the error. Changing bids instead of dropping requests keeps the better impressions.
5. **Reserve budget at win, settle at the billable event.** Impressions still in flight cause overspend: with a five-minute delay between win and report, hold back that amount as the end of the budget nears.
6. **Log every decision**: candidates, scores, model version, floor, winner, price and a request ID. Billing derives only from this log joined to signed, deduplicated events.
7. **Count a viewable or rendered impression** through a beacon that carries the auction ID and an authentication code, not through the server response.

## Pitfalls

- **Calibration matters more than ranking quality here.** A model with better AUC that over-predicts by 20 percent raises prices and spend for the wrong ads. Monitor predicted over actual clicks per segment daily, and recalibrate.
- Negative downsampling when training shifts probabilities. Correct with `p / (p + (1 - p) / w)`, where w is the sampling rate of negatives.
- The winner is chosen for a high estimate, so realised clicks fall below prediction even with an unbiased model.
- Frequency caps stored asynchronously are exceeded during fast scrolling. Increment on serve, not on the later beacon.
- Money in floating point drifts. OpenRTB prices are CPM values; keep integer micros internally.
- Time zone of the "day" belongs to the advertiser's account, and daylight-saving days have 23 or 25 hours.
- Exchange bids after `tmax` are discarded, network time included, and high timeout rates reduce the traffic you receive.

## Compliance

Personalised ads need a legal basis: consent signals in the EU and UK, opt-out rights in several US states, and special rules for minors and sensitive categories. Have counsel approve targeting fields before launch.

## Verify

- Replay one hour of logs through the auction code and reproduce every winner and price exactly.
- Simulate a day with a traffic spike and a dead feedback pipeline. Overspend remains within the tolerance.
- Run an A/A test on the ad stack; revenue per thousand impressions does not differ.
- Reconcile the ledger against advertiser invoices daily, with an alert above 0.1 percent.

## References

- [OpenRTB 2.6 specification](https://github.com/InteractiveAdvertisingBureau/openrtb2.x/blob/main/2.6.md)
- [Edelman, Ostrovsky and Schwarz on the generalised second-price auction](https://www.aeaweb.org/articles?id=10.1257/aer.97.1.242)
- [He et al., Practical lessons from predicting clicks on ads](https://dl.acm.org/doi/10.1145/2648584.2648589)
