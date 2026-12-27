---
name: decompose-features-into-shippable-slices
description: Split a feature into independently deployable vertical increments ordered by risk, with schema and API changes sequenced so every merge is safe in production. Use when a branch has lived for weeks, a plan reads "backend, then frontend, then integration", nothing is demoable until the end, or a story is too big to estimate. Not for clarifying what the feature is; see turn-vague-requests-into-testable-requirements.
license: MIT
metadata:
  subcategory: discovery
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: issue tracker, feature flags
  outputs: ordered slice list, flag plan, per-slice release and rollback note
  related: turn-vague-requests-into-testable-requirements, estimate-work-with-ranges-and-risk, structure-reviewable-pull-requests, manage-feature-flag-lifecycle, decompose-multi-team-projects
  version: '1.0'
  provenance: original
---

# Decompose features into shippable slices

End state: a list of slices where each one deploys alone, leaves production working, and either gives someone value or retires a named risk.

## Workflow

1. **Draw the thinnest path end to end**: one user type, one input, happy case, real infrastructure. Hard-code the rest. This slice exposes auth, deployment and data-access surprises in week one, when the layered plan would find them in week four.
2. **Cut along one of these seams**, trying them in order until slices fall to one to three days:
   - workflow step (create before edit before delete),
   - business rule (flat rate before tiered),
   - data variation (one currency, one file type),
   - interface (API or CLI before UI),
   - operation volume (synchronous for 100 rows, then background jobs),
   - manual first (an operator script stands in for the admin screen).
3. **Order by information, not by dependency.** Put the slice most likely to invalidate the design first. If two are equally risky, prefer the one that is cheaper to abandon.
4. **Separate deploy from release.** Merge dark behind a flag that is evaluated at the entry point only. Record the removal condition when creating it.
5. **Sequence shared-state changes as expand, migrate, contract**, each in its own deploy:

   ```text
   1 add nullable column            (old code ignores it)
   2 write both, read old           (rollback safe)
   3 backfill, compare              (no reader depends on it yet)
   4 read new behind flag           (rollback = flag off)
   5 stop writing old, later drop   (first irreversible step)
   ```

6. **Write a stop line.** Mark the slice after which the project could be cancelled and still have been worth doing.

## Decisions

- Slice is over three days and has no obvious seam: the uncertainty is technical; convert it to a spike.
- Slice has no user-visible effect: allowed only if it removes a risk you can name or makes a following change mechanical.
- Two slices must be released together: they are one slice, or an adapter is missing between them.
- Work crosses teams with separate release trains: split at a published contract and let `decompose-multi-team-projects` handle the coordination.

## Pitfalls

- **Horizontal slices dressed as vertical.** "Create tables", "build endpoints", "build screens" gives three completed tickets and nothing usable. Test: can you demonstrate it without a database client?
- **During a rolling deploy both versions run.** A slice that adds a required column and its writer in one release breaks the old pods still inserting without it.
- **Flags checked in many layers** produce half-enabled states such as UI on with API off. Pass one decision down.
- **The last 20% slice called "polish"** normally hides permissions, empty states, audit and deletion. Name each as its own slice so it can be prioritised or dropped openly.
- **Backfill inside the schema migration** ties deploy duration to table size.

## Verify

- For each slice, answer in one line: what is observable after deploy, and what is the undo?
- Deploy slice N, then run the previous build against the same database. It must still serve traffic.
- Track age of the oldest unmerged branch. If it exceeds a few days, the current slice is still too large.
- Turn the flag off in staging after data has been written through the new path, and confirm old reads succeed.

## References

- [Parallel change (expand and contract)](https://martinfowler.com/bliki/ParallelChange.html)
- [DORA: working in small batches](https://dora.dev/capabilities/working-in-small-batches/)
- [Feature toggles](https://martinfowler.com/articles/feature-toggles.html)
