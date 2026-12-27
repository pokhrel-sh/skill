---
name: build-content-moderation-pipeline
description: Build a moderation system that combines hash matching, classifiers and human review with policies, appeals and legal reporting. Use when user uploads need screening, moderators drown in a queue sorted by time, thresholds were guessed, decisions cannot be explained to users, or illegal content reporting duties apply. Not for automated accounts and bulk abuse; see detect-spam-and-abuse.
license: MIT
metadata:
  subcategory: trust
  technologies: machine learning, queues, postgresql
  stage: design
  level: staff
  environment: backend service
  tools: review console, classifier or moderation api
  outputs: policy taxonomy, decision service, review queues, appeal flow, audit log
  related: build-perceptual-hash-matching, detect-spam-and-abuse, design-tamper-evident-audit-trails, calibrate-predicted-probabilities, conduct-privacy-impact-assessment
  version: '1.0'
  provenance: original
---

# Build a content moderation pipeline

End state: each item receives a decision that names a policy clause, reviewers see the most harmful items first, and every action can be appealed and audited.

## Discover

List the content types, daily volume, languages, reviewer hours and the countries served. Reviewer hours times items per hour is the hard capacity, and thresholds must be set to fit it.

## Workflow

1. **Write the policy as an enumerated taxonomy** with examples and borderline cases. Version it. Two reviewers should agree on at least about 80 percent of a sample before you train anything on their labels.
2. **Layer the checks from cheap to costly**: known-content hashes, rules, classifiers, then people.
3. **Separate score from decision.** Models emit calibrated probabilities per category; a configuration table maps category, score and context to an action. Policy can then change without retraining.
4. **Set two thresholds per category.** Above the upper one, act automatically; between them, send to review; below, allow. Choose the upper from the precision you require, measured on a random sample, and the lower from queue capacity.
5. **Prioritise by expected harm**: severity times probability times predicted views. First-come order lets viral items wait behind trivial ones.
6. **Offer graded actions**: label, limit reach, blur, remove, suspend. Store the content snapshot and policy version with each.
7. **Notify and accept appeals.** A different reviewer decides them. Overturned decisions are the best source of training corrections.
8. **Sample allowed content randomly** each day for review. Without that sample you cannot estimate what you miss; reported content reveals only what users dislike.

## Legal duties (confirm with counsel)

- **Child sexual abuse material:** US providers must report apparent violations to NCMEC's CyberTipline under 18 U.S.C. 2258A and preserve the reported contents for the period the statute sets. Restrict access, never copy it into tickets, datasets or model-training stores, and never build your own test set.
- **EU Digital Services Act:** hosting providers owe users a statement of reasons for restrictions, and larger platforms owe further appeal and transparency obligations.
- **Non-consensual intimate imagery:** US platforms covered by the Take It Down Act must remove it within 48 hours of a valid request.

## Pitfalls

- At 0.1 percent prevalence, a classifier with 95 percent recall and a 1 percent false-positive rate is wrong on more than 9 of 10 flags. Evaluate at real prevalence, not on a balanced set.
- Slurs reclaimed by the targeted group, medical images and news reporting are the usual false positives. Report error rates by language and dialect.
- Editing after approval: a benign post becomes harmful. Re-evaluate on edit, on link-target change and on a view-count threshold.
- Text inside images, audio and username fields bypass a text-only model.
- Precise rejection messages teach adversaries the threshold. Name the policy, not the score.
- Reviewer harm is real. Blur by default, show greyscale, mute audio, limit exposure hours and offer support.

## Verify

- Weekly prevalence estimate with a confidence interval, drawn from views rather than from posts.
- Hidden gold items in the queues measure each reviewer's accuracy.
- Turn off the classifier in staging. Uploads follow the documented fail-open or fail-closed rule for each category.
- Pick ten removals at random; for each, retrieve the content, clause, model version, actor and time.

## References

- [18 U.S.C. 2258A](https://www.law.cornell.edu/uscode/text/18/2258A)
- [Regulation (EU) 2022/2065, Digital Services Act](https://eur-lex.europa.eu/eli/reg/2022/2065/oj)
- [NCMEC CyberTipline](https://www.missingkids.org/gethelpnow/cybertipline)
