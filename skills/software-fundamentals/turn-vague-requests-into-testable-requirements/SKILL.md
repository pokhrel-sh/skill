---
name: turn-vague-requests-into-testable-requirements
description: Convert an ambiguous request into acceptance examples, explicit exclusions and measurable limits before coding. Use when a ticket says "make it faster", "users should be able to export", "handle errors better", when stakeholders disagree about what done means, or when two readers would build different things from the same sentence. Not for splitting agreed work into releases; see decompose-features-into-shippable-slices.
license: MIT
metadata:
  subcategory: discovery
  technologies: any
  stage: discover
  level: mid
  environment: any
  tools: issue tracker, git
  outputs: acceptance examples, exclusions list, assumptions list with owners
  related: decompose-features-into-shippable-slices, run-time-boxed-technical-spikes, write-technical-design-docs, write-behavior-focused-unit-tests
  version: '1.0'
  provenance: original
---

# Turn vague requests into testable requirements

End state: every requirement is an example with concrete values that someone could run as a test today, and everything still unknown is listed as an assumption with an owner and a default.

## Discover

- Read the current behaviour from code and data before asking anyone. "Add export" often means an export exists for admins; `git log -S'export' --oneline` shows whether one was removed and why.
- Pull three real cases from support tickets, logs or a production query. Requirements derived from actual records surface nulls, duplicates and 50,000-row accounts that conversation does not.
- Identify who can say no: the person paying, the person operating it, and whoever owns the data. Requests written by one usually omit the other two.

## Workflow

1. **Rewrite the request as a change in someone's behaviour**: who does what differently afterwards. If nobody can finish that sentence, the request is a solution looking for a problem; ask what happened the last time the need arose.
2. **Produce examples, not adjectives.** For each rule write one passing, one failing and one boundary example with literal values.

   ```text
   Rule: exports include orders the requester may view
   Given: Ana (region EU) and 3 orders: EU paid, EU refunded, US paid
   When:  Ana exports 2026-03-01..2026-03-31
   Then:  file has 2 rows; refunded row has a negative total; US order is absent
   Edge:  an order placed 2026-03-31 23:30 in the customer's zone is included? -> OPEN, owner: finance
   ```

3. **Quantify quality words** with four parts: metric, percentile, load, and measurement point. "Fast" becomes "p95 under 800 ms at 50 requests/s, measured at the load balancer".
4. **Ask only forking questions.** A question is worth someone's time if the two likely answers lead to different schemas, permissions or irreversible effects. For the rest, choose, record the default, and move on.
5. **List exclusions explicitly.** "No scheduled exports, no PDF" prevents more rework than another page of inclusions.
6. **Read the examples back** to the requester in their vocabulary and get agreement on the examples themselves.

## Decisions

| Unknown | Do |
|---|---|
| Changes stored data, money, permissions or a public contract | Stop and ask before building |
| Reversible in a day (copy, ordering, default page size) | Decide, note it in the ticket |
| Nobody can answer because it is technical | Run a spike with a deadline |
| Stakeholders give opposite answers | Bring them one example with two outcomes, not the abstract rule |

## Pitfalls

- **"Users" hides roles.** Repeat each rule for anonymous, normal, admin, suspended and support-impersonating actors; the missing case is usually a permission hole.
- **Averages as targets.** An average latency goal can be met while one customer in twenty times out.
- **"Same as the old system."** The old system has undocumented behaviour. Capture its real outputs as the examples, including the bugs people depend on.
- **Many open questions about one rule** mean the rule is not ready. Defer that rule instead of blocking the rest.
- **Existing records.** New rules are described for new data; ask what happens to rows that already violate them.

## Verify

- Hand the examples to somebody who missed the discussion and ask what the system does for a new input. A different answer from yours marks a gap.
- Each example maps to a named automated test or a scripted manual check before implementation begins.
- Search the text for "etc", "appropriate", "properly" and "support"; replace every hit with a value.

## References

- [Cucumber: example mapping](https://cucumber.io/docs/bdd/example-mapping/)
- [RFC 2119 requirement keywords](https://www.rfc-editor.org/rfc/rfc2119)
