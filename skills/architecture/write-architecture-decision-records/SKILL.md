---
name: write-architecture-decision-records
description: Write short decision records that state forces, rejected options and the condition for revisiting, and keep them findable next to the code. Use when the same debate returns every few months, when nobody remembers why a technology was chosen, when a decision was made in a chat thread, or when existing ADRs are ignored or outdated. Not for scoring the options themselves; see compare-technical-approaches-with-decision-matrix.
license: MIT
metadata:
  subcategory: evolution
  technologies: markdown, git
  stage: maintain
  level: mid
  environment: any
  tools: git, markdown
  outputs: decision record, index, supersession links, review triggers
  related: compare-technical-approaches-with-decision-matrix, document-architecture-with-c4, write-commit-history-that-explains-why, plan-deployment-rollbacks, decide-monolith-versus-microservices
  version: '1.0'
  provenance: original
---

# Write architecture decision records

End state: a newcomer can learn in two minutes what was decided, what was rejected and why, and what change in facts would reopen it.

## Decisions

**Record it if** reversing would take more than about two weeks, it constrains other teams, it looks strange without its history, or you just spent an hour debating it. A library that one module can swap in a day belongs in the commit message.

**One decision per record.** "Use Kafka and split billing" will be half superseded later, and then nobody knows what holds.

**Place**: `docs/adr/` in the repository that the decision binds. Decisions across repositories go in one shared place, linked from each.

## Workflow

1. **Draft while undecided**, status `proposed`, and use it as the agenda. A record written afterwards describes a justification, and its options are straw men.
2. **Write the context as facts with numbers and dates**, true whatever is chosen: "4 engineers, none has run Kafka; 200 events/s today, 2,000 expected by June."
3. **Give each rejected option its strongest argument**, then the reason it lost. If no reader could imagine choosing it, delete it.
4. **State the decision in one active sentence**: "We will ...".
5. **List consequences, including the bad ones you accept.** A record without a downside has not been thought through.
6. **Add a revisit trigger that someone could observe**: "sustained above 5,000 events/s, or a third consumer needs replay". "If requirements change" is not a trigger.

   ```markdown
   # 14. Use PostgreSQL as the job queue

   Status: accepted, 2026-03-04. Deciders: payments team. Supersedes: 6

   ## Context
   200 jobs/s at peak, 2,000 expected in a year. One database already on call.
   Jobs must commit together with the order they belong to.

   ## Decision
   We will claim jobs from a table with FOR UPDATE SKIP LOCKED.

   ## Rejected
   - RabbitMQ: mature routing, but adds an outbox and a second system on call.

   ## Consequences
   + Job and order share a transaction.
   - Vacuum on the jobs table needs tuning.
   - No fan-out. A second consumer type needs its own rows.

   ## Revisit when
   Peak exceeds 1,000 jobs/s, or oldest-job age is over 30 s for a week.
   ```

7. **Merge by pull request**, with a deadline for objections, for example five working days. Silence means consent, and the date is in the request.
8. **Never edit the reasoning of an accepted record.** Write a new one and set the old status to `superseded by 21`. Fixing typos and links is fine.

## Making them used

- Link the number where someone would trip over the decision: a comment above the odd configuration, the dependency rule's error message, the README section.
- Reference the record in reviews in place of repeating the debate. If the record does not answer the objection, that is a new one.
- Enforce what can be enforced. A decision "no direct access to billing tables" needs a permission or a lint rule; the text alone will be broken by accident.

## Pitfalls

- **Backfilling history for everything.** Record the five old decisions people ask about, marked "reconstructed", with what is uncertain.
- **Numbering collisions** between branches. Take the number at merge, or use a date in the file name.
- **Meeting minutes** in place of a decision: many names, no sentence starting with "we will".
- **Templates with fifteen headings.** People stop writing. Context, decision, rejected, consequences, revisit are enough.
- **Records stuck in `proposed`** for months are decisions made by default. List them monthly.

## Verify

- Ask someone outside the discussion to explain, from the text alone, why the second-best option lost.
- Search for `superseded` records whose replacement is missing, and for `proposed` ones older than 30 days.
- Check the revisit triggers twice a year against real metrics. At least one should be a dashboard link.

## References

- [Documenting Architecture Decisions, Michael Nygard](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
- [Markdown Architectural Decision Records](https://adr.github.io/madr/)
- [ADR organisation: templates and tooling](https://adr.github.io/)
