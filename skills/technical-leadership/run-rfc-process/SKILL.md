---
name: run-rfc-process
description: Set up or repair an RFC process with a scope threshold, a named decider, a final comment period and closed states, so proposals end in decisions. Use when RFCs sit open for months, threads loop, people learn of decisions after the fact, or every small change needs an RFC. Not for the contents of one proposal; see write-technical-design-docs.
license: MIT
metadata:
  subcategory: writing
  technologies: any, git
  stage: operate
  level: staff
  environment: any
  tools: gh
  outputs: rfc process document, rfc template, rfc health report
  related: write-technical-design-docs, write-architecture-decision-records, conduct-architecture-review, lead-without-authority
  version: '1.0'
  provenance: original
---

# Run an RFC process that ends in decisions

End state: any engineer can see which proposals are open, who decides each one, the date it closes, and how the last ten ended.

## Discover

Read the last 10-20 proposals and tabulate: days open, decider named or not, outcome, comments from outside the author's team. The gap tells you what to repair. Long and undecided means a missing decider. Fast with no outside comments means poor notification, or a scope threshold set too low.

```bash
gh pr list --repo "$RFC_REPO" --state all --limit 100 \
  --json number,title,createdAt,closedAt,mergedAt,comments \
  --jq '.[] | [.number, .createdAt[:10], (.closedAt // "open")[:10], (.mergedAt != null), (.comments|length), .title] | @tsv'
```

## Workflow

1. **Set the scope threshold by blast radius.** Require an RFC when a change alters a contract used by another team, adds a technology someone else must operate, or sets a rule for everyone. List three examples below the line too, since authors over-file when unsure.
2. **Name one decider per RFC at submission.** Default to the lead of the area that carries the long-term cost, not the author's manager.
3. **Publish the state machine:**

   ```text
   draft -> open (min 5 business days) -> final comment (fixed end date)
         -> accepted | rejected | postponed(until: CONDITION)
   open with no author activity for 30 days -> postponed automatically
   accepted -> implemented | withdrawn
   ```

4. **Require a summary before the final comment period.** The decider, or someone neutral, posts the strongest form of each position, points now agreed, and the intended outcome. Rust's process does this for long threads, and holds a ten-calendar-day period so at least five business days are covered.
5. **Restart rather than extend.** A substantial new argument cancels the period and returns the RFC to open. A repeated argument does not.
6. **Decide in writing:** outcome, deciding reason, objections overruled and why, and what evidence would reopen it.
7. **Link the implementation.** Accepted means permission, not staffing. Record whether anyone is funded to build it.

## Decisions

| Group | Decision rule |
|---|---|
| One company, clear area lead | Lead decides after consultation |
| Peer maintainers with no hierarchy | Lazy consensus with a stated window; Apache projects use at least 72 hours |
| Irreversible, or crosses budgets | Decider plus explicit sign-off from each team that must do work |

## Pitfalls

- **Silence read as agreement.** It usually means unread. Ask each affected team for one line: "no impact", "impact, fine" or "impact, object".
- **Consensus as the bar.** It hands a veto to whoever has most time. Require that objections are answered, not that objectors are satisfied.
- **The meeting that decides.** Remote and part-time colleagues lose their say. Let the call produce a proposed outcome that is posted for comment.
- **RFC as a performance requirement.** Tie promotion to authored RFCs and volume climbs while the threshold collapses.
- **Rejected proposals deleted.** They are the cheapest answer to the same idea next year.

## Verify

- Every open item has a decider and an end date; the listing above shows none older than your stated maximum.
- Report quarterly: median days to decision, share decided, share with an outside-team comment, and accepted items still unbuilt after two quarters.
- Ask three engineers who lost an argument whether the written reason represents their objection correctly.
- If over roughly a third are approved without any substantive comment, raise the threshold.

## References

- [Rust RFC process](https://github.com/rust-lang/rfcs/blob/master/README.md)
- [Apache voting and lazy consensus](https://www.apache.org/foundation/voting.html)
- [PEP 1, purpose and guidelines](https://peps.python.org/pep-0001/)
