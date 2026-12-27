---
name: reduce-bus-factor
description: Find systems only one or two people can operate or change, rank them by consequence, and transfer the knowledge through supervised practice proven by an absence test. Use when one engineer is always called, someone key resigned or is going on leave, reviews wait for a single person, or a component has no active maintainer. Not for assigning team ownership; see define-ownership-boundaries.
license: MIT
metadata:
  subcategory: organization
  technologies: any, git
  stage: maintain
  level: senior
  environment: any
  tools: git, python3
  outputs: knowledge coverage matrix, transfer plan, concentration report
  related: define-ownership-boundaries, onboard-new-engineers, write-operational-runbooks, mentor-engineers-deliberately
  version: '1.0'
  provenance: original
---

# Reduce the bus factor

End state: for every critical system, at least two people besides the expert have recently deployed, debugged and restored it with the expert absent.

This is a common state, not an exotic one: a study of 133 popular GitHub projects estimated that 65% had a truck factor of two or less.

## Discover

1. Run the bundled script for a first list. It reads history only.

   ```bash
   python3 scripts/knowledge_concentration.py "$REPO_PATH" --months 12 --depth 2
   ```

   It prints, per directory, commits, authors, the top author's share, how many authors make up 80% of commits, and whether the top author has been inactive. A `.mailmap` file merges duplicate identities. Commits touching over 50 files are ignored.
2. Correct what git cannot see. Squash merges credit one author, pair work is hidden, and operational knowledge (vendor contacts, manual month-end steps, certificate renewals) leaves no commits.
3. Ask the team, "Who would you call at 3 am for this?" Record the first name and what happens if they do not answer.

## Workflow

1. **Build the matrix from demonstrated acts,** never self-rating:

   ```text
   System: settlement job     Consequence of 3 days down: merchants unpaid
                    Changed it   Deployed   Fixed an incident   Restored
   Expert           Mar          Mar        Feb                 2023
   Engineer B       -            Jan        -                   -
   Engineer C       -            -          -                   -
   ```

2. **Rank by consequence, then by likelihood of departure or leave.** Ignore low-value systems with one expert; retiring them is cheaper than teaching them.
3. **Transfer by role reversal.** The learner drives and the expert talks: first a routine change, then a deploy, then a rehearsed failure. Watching the expert demonstrates that the expert can do it.
4. **Make the learner write the runbook** during the task. Expert-written ones omit the steps they no longer notice.
5. **Route the next real work to the learner,** with the expert as reviewer only, and accept that it takes longer. Put that extra time in the plan.
6. **Hold an absence test:** a full week in which the expert does not answer about this system, except for a declared emergency. Log every question that arises; each is a gap.
7. **Remove what made it esoteric:** personal credentials, scripts on a laptop, undocumented manual steps, a unique language.

## When someone is leaving

Spend their notice period in this order: access and credentials held only by them, scheduled manual duties for the coming year, operations by role reversal, then reasons behind strange decisions. Take new feature work off them on day one. Recorded walkthroughs are a supplement; nobody searches six hours of video during an outage.

## Pitfalls

- **Documentation as the whole answer.** Reading creates familiarity, not ability.
- **Spreading everyone over everything.** Two or three capable people per system is the aim; ten shallow ones is no improvement.
- **Rewarding the hero.** Praise for solo rescues discourages handover. Credit the person who made themselves replaceable.
- **The expert as compulsory reviewer.** That retains the bottleneck under another name. Let a second approver suffice.

## Verify

- Two non-experts each have a dated entry in the deploy and incident columns from the last six months.
- The absence week produced no blocked work, and its questions were turned into runbook changes.
- Rerun the script each quarter; the number of authors for 80% should rise in the targeted directories.
- Disable the leaver's accounts in a trial window before the final day, and see what fails.

## References

- [A novel approach for estimating truck factors](https://arxiv.org/abs/1604.06766)
- [Software Engineering at Google: knowledge sharing](https://abseil.io/resources/swe-book/html/ch03.html)
- [gitmailmap](https://git-scm.com/docs/gitmailmap)
