---
name: detect-spam-and-abuse
description: Detect spam, fake accounts and coordinated abuse using velocity counters, entity graphs, graduated friction and delayed labels. Use when bots register in bulk, scraped or duplicated messages flood users, blocking an IP range hurts real customers, or attackers adapt within hours of each rule. Not for judging what content means; see build-content-moderation-pipeline.
license: MIT
metadata:
  subcategory: trust
  technologies: redis, kafka, machine learning
  stage: implement
  level: senior
  environment: backend service
  tools: stream processor, feature store
  outputs: signal catalogue, scoring service, response ladder, abuse dashboard
  related: build-content-moderation-pipeline, harden-authentication-against-abuse, implement-distributed-rate-limiting, build-fraud-detection-systems, detect-anomalies-without-labels
  version: '1.0'
  provenance: original
---

# Detect spam and abuse

End state: attacks cost the attacker more than they earn, legitimate users rarely meet friction, and a new pattern can be blocked within minutes and withdrawn just as fast.

## Workflow

1. **Describe the attacker's economics.** What is the payoff, and what must they buy (phone numbers, addresses, aged accounts, solver time)? Aim defences at the scarcest resource, since content is free to vary.
2. **Collect signals that are costly to rotate:**

   | Layer | Signals |
   |---|---|
   | Network | ASN type, proxy or hosting range, TLS fingerprint against the claimed browser |
   | Account | Age, email domain age, phone carrier type, profile completion speed |
   | Behaviour | Time between steps, action order, fan-out to strangers |
   | Content | Normalised text hash, landing domain after redirects, near-duplicate cluster size |

3. **Count velocities across entities, not per account.** Distinct accounts per device in a day, distinct recipients per domain in an hour, signups per /24. HyperLogLog in Redis keeps distinct counts small. Per-account limits do nothing against 1,000 accounts sending one message each.
4. **Link accounts into clusters** through shared devices, payment instruments and domains. Exclude hub nodes such as mobile carrier NAT addresses, or one component swallows the user base.
5. **Score, then respond in steps**: allow, slow down, challenge, hold for review, limit reach, suspend. Reserve suspension for strong evidence; hold mass sends for a few minutes so that late signals arrive before delivery.
6. **Deploy rules in shadow mode** for a day, inspect what they would have hit, then enforce with an expiry date. Rules without expiry accumulate until nobody dares remove one.
7. **Act on clusters in batches.** Removing accounts one by one as each is detected gives attackers an immediate test of what triggered it. Delay and randomise enforcement where harm permits.

## Pitfalls

- **Labels come from what you caught.** A model trained on past bans learns your rules. Leave a small random share unblocked but limited, to observe outcomes.
- Labels mature late. Training on last week's accounts treats undetected spammers as good.
- IPv6: limit by /64 at least, because one customer controls all of it.
- Text normalisation must handle confusable characters, zero-width joiners and spacing. Compare Unicode skeletons (UTS 39) rather than raw strings.
- Shadow banning is noticed through a second account, and in the EU users are owed reasons for visibility restrictions.
- False positives cluster: a school, an office behind one address, a country on carrier NAT. Average precision hides this, so break it down by network and region.
- Report buttons are an attack surface. Weight reporters by their past accuracy, or groups will mass-report a rival.

## Verify

- Track how much abuse reached users (spam impressions per thousand), not accounts banned. The latter rises when attacks rise.
- Measure the challenge pass rate: if nearly everyone passes, you are bothering real users; if suspected bots pass, the challenge is being solved.
- Time from the first message of a new campaign to containment, reported per incident.
- Replay last month's traffic through a proposed rule, and check overturned appeals among its hits.

## References

- [OWASP Automated Threats to Web Applications](https://owasp.org/www-project-automated-threats-to-web-applications/)
- [Unicode security mechanisms, UTS 39](https://www.unicode.org/reports/tr39/)
- [Redis HyperLogLog](https://redis.io/docs/latest/develop/data-types/probabilistic/hyperloglogs/)
