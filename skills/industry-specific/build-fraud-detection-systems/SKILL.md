---
name: build-fraud-detection-systems
description: Build a payment or account fraud decision system with rules, a scoring model, manual review and delayed labels. Use when chargebacks rise, good customers are declined, a fraud model looks excellent offline but fails live, or fraudsters probe with small card tests. Not for sanctions or suspicious activity reporting; see build-kyc-and-aml-workflows. Not for content spam; see detect-spam-and-abuse.
license: MIT
metadata:
  subcategory: fintech
  technologies: python, sql, redis
  stage: design
  level: senior
  environment: online decision service
  tools: feature store, gradient boosting library
  outputs: decision service, label pipeline, threshold policy, monitoring
  related: build-kyc-and-aml-workflows, prevent-data-leakage, calibrate-predicted-probabilities, handle-class-imbalance, detect-spam-and-abuse
  version: '1.0'
  provenance: original
---

# Build fraud detection systems

End state: each decision is made inside the payment timeout, stored with the exact inputs used, and judged later on money lost and good customers blocked, not on AUC.

## Workflow

1. **Fix the decision point and budget.** Pre-authorisation can block card testing; post-authorisation sees issuer and address-check results. Set a deadline and a default outcome for when scoring times out.
2. **Log features at decision time.** Store the feature vector, model version, rule hits and action. Rebuilding features later from current tables leaks the future: a refund count computed today already contains the outcome.
3. **Define labels with a maturity date.** Card disputes commonly arrive weeks to months after purchase, and scheme windows run to around 120 days for many reason codes. Train on transactions older than your observed 95th-percentile dispute lag. Recent rows marked "good" are mostly unlabelled.
4. **Separate label types.** Stolen card, first-party misuse, merchant error and account takeover have different causes. A model trained on "any chargeback" partly learns which product disappoints people.
5. **Start with velocity rules, then a tree model.** Count by card fingerprint, device, IP prefix, email and shipping address over 1 minute, 1 hour and 1 day. A burst of small authorisations on many cards from one device is card testing, and rate limiting there beats any model.
6. **Set thresholds from money.** Block when `p * loss > (1 - p) * cost_of_false_decline`. This needs calibrated probabilities, and `loss` includes goods and dispute fee.
7. **Release in shadow, then in slices.** Compare actions on identical traffic before any customer is affected.

## Decisions

- **Review queue:** send only the band where an analyst changes the outcome, and size it by daily analyst capacity. An overflowing queue becomes an accidental approval or delay.
- **Challenge instead of block** (3-D Secure, step-up login) when friction costs less than a false decline.
- **EU remote card payments:** the transaction risk analysis exemption from strong customer authentication depends on the provider's fraud rate and the amount (Delegated Regulation (EU) 2018/389, Article 18 and its annex). Your acquirer applies it; ask for its limits.

## Pitfalls

- **Declines erase their own labels.** Blocked orders never charge back, so retraining on approved traffic makes the model forget the fraud it stops. Approve a small random sample of would-be declines with a loss cap, and weight those rows by inverse sampling probability.
- Random train/test splits place the same fraud ring on both sides. Split by time, and group by card, device or account.
- Showing "blocked by rule 14" to the user, or a different latency for a block, teaches attackers. Return one generic decline.
- A sudden drop in fraud score volume is usually a broken upstream feature filled with zeros, not good news.
- Fully automated refusals with significant effects can engage GDPR Article 22 in the EU and UK. Involve privacy counsel and offer human review.

## Verify

- Recompute stored features from an event replay at the decision timestamp; any mismatch is leakage or skew.
- Report by monthly cohort at equal maturity: fraud loss in basis points of volume, false-decline rate from the random-approval sample, and analyst overturn rate.
- Kill the scoring service in staging and check that checkout follows the documented default.
- Backtest a new threshold on mature cohorts and state both money saved and good orders lost.

## References

- [Delegated Regulation (EU) 2018/389 on strong customer authentication](https://eur-lex.europa.eu/eli/reg_del/2018/389/oj/eng)
- [GDPR Article 22](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng)
- [Fraud Detection Handbook, reproducible evaluation](https://fraud-detection-handbook.github.io/fraud-detection-handbook/)
