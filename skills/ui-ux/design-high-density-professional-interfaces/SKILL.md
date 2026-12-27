---
name: design-high-density-professional-interfaces
description: Design trading, operations, medical, CAD, analytics and admin tools that experts use for hours, balancing information density with scan speed, keyboard flow, live updates and alarms. Use when users complain a redesign wasted their screen, when they keep three windows open to compare, when values flicker, or when alerts are ignored. Not for a management summary page; see design-dashboards-for-decisions.
license: MIT
metadata:
  subcategory: contexts
  technologies: any
  stage: design
  level: senior
  environment: desktop, browser
  tools: task observation, browser devtools
  outputs: workspace layout, density settings, update and alarm rules, shortcut map
  related: design-data-tables, design-keyboard-interaction-models, design-dashboards-for-decisions, design-desktop-application-interfaces, virtualize-long-lists-and-tables
  version: '1.0'
  provenance: original
---

# Design high-density professional interfaces

End state: experts see everything a decision needs without switching view, changes attract attention in proportion to importance, and the routine loop needs no mouse.

## Discover

- Watch two or three experts through a working hour. Count window switches, copied values, paper notes and repeated sequences. Those counts are the baseline.
- Record the real setup: monitor sizes, scaling factor, lighting, distance, gloves, shared accounts.
- List the values consulted for each decision. Those belong together on screen, whatever the data model says.

## Workflow

1. **Set density by rows visible**, agreed with users as a number ("at least 40 jobs at 1080p"). Start from 24-28 px rows with 12-13 px text, and offer a roomier mode.
2. **Remove ink before space**: fewer borders, no card padding, units in headers, no repeated labels. Dense screens become messy through lines and colours more than through closeness.
3. **Keep positions fixed.** Experts navigate by location. Panels may be rearranged by the user but never by the system.
4. **Reserve colour for state.** Neutral greys for the normal case, saturated colours only for abnormal. If most of the screen is coloured, an alarm cannot stand out.
5. **Define update behaviour**: batch incoming changes to a few paints per second, highlight a changed cell briefly, never reorder rows under the pointer or selection, and show when the feed is stale.
6. **Rank alarms** in three or four priorities by required response time. Every alarm has an owner and an action; the rest are log entries.
7. **Design the loop for hands on keys**: next item, main action, back to list, command palette. Show shortcuts beside commands so that they are learned in use.
8. **Support comparison**: pin, split view, side-by-side, multiple windows with linked selection.
9. **Save workspaces** per user, with reset and a shared team default.

## Decisions

- **Overview plus detail** in one window beats navigation to a detail page when users go back more than a few times an hour.
- **Progressive disclosure** hides rare settings, not data used daily.
- **Auto-advance after an action** suits queues; make it optional where the result must be checked.

## Pitfalls

- **Judging density by newcomers' first impressions.** Measure time per task after a week of use.
- **Small targets by accident.** 24 px rows satisfy WCAG 2.5.8 (AA) if the control fills the height. A 16 px icon with neighbours close by does not.
- **Fixed pixel text** in tools used by people over 45 for eight hours. Zoom to 200% must work (WCAG 1.4.4, AA).
- **Constant movement.** Content that updates by itself needs pause, stop, hide or a frequency control (WCAG 2.2.2, A). Blinking faster than three times a second is a seizure risk (2.3.1, A).
- **Truncated numbers.** "1,24…" read as 1,24 is an accident. Show an overflow marker or widen; never cut digits.
- **Alarm floods** in which one root cause raises 80 alerts. Group by cause and suppress consequences.
- **Undo missing from fast paths.** Speed increases slips.

## Verify

- Time the five most frequent tasks with experts on old and new, after practice. Report medians and errors.
- Replay the busiest recorded hour of data. The interface stays responsive, and selected rows stay put.
- Show an abnormal state among normal ones: users point to it within two seconds.
- Finish a full work item without the mouse.
- Test at 100%, 125% and 150% system scaling on the monitors actually in use.

## References

- [WCAG 2.2: Pause, Stop, Hide](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html)
- [WCAG 2.2: Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)
- [NN/g: Data tables, four major user tasks](https://www.nngroup.com/articles/data-tables/)
