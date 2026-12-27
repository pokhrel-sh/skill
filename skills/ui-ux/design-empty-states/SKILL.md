---
name: design-empty-states
description: Design what appears when there is nothing to show, separating first use, no results, all done, no permission, failed load and not-yet-synced, each with its own message and next step. Use when a new account sees blank tables, when a failed request displays "No items", when users think data was deleted, or when an illustration replaces guidance. Not for the wait before data arrives; see design-loading-and-skeleton-states.
license: MIT
metadata:
  subcategory: components
  technologies: any
  stage: design
  level: junior
  environment: any
  tools: browser devtools, request mocking
  outputs: empty-state matrix, copy, state fixtures
  related: design-loading-and-skeleton-states, design-onboarding-flows, design-error-messages, design-search-and-filter-experiences
  version: '1.0'
  provenance: original
---

# Design empty states

End state: the interface never claims "nothing here" unless a successful response said so, and each kind of nothing offers the action that fits its cause.

## Workflow

1. **Classify the cause for every list, table, chart and detail panel**:

   | Cause | How the code knows | Say | Offer |
   |---|---|---|---|
   | First use | Success, zero total, never had any | What will appear and why it helps | Create, import, or load a sample |
   | Filtered out | Success, zero results, total above zero | Which filter excludes everything | Clear that filter |
   | Completed | Success, zero open, some closed | Quiet confirmation | View the archive |
   | Not permitted | 403, or a flag in the response | Who can grant access | Request it |
   | Failed | Error or timeout | That loading failed; data is not lost | Retry |
   | Still syncing | Job or import running | Progress or expected time | Leave and be notified |

2. **Check that the API can tell them apart.** Return the unfiltered total with filtered results, and do not convert authorisation failures into an empty array without letting the client know that something is withheld. If revealing existence is a leak, keep the text neutral.
3. **Write the copy**: heading states the fact, one sentence says what goes here, one primary action uses the real verb ("Import contacts").
4. **Keep the frame.** Leave column headers, toolbar and title in place so the page keeps its identity and does not jump when the first item arrives.
5. **Match the size to the space.** A full page may carry a small preview of the filled view. A 200 px widget gets one line.
6. **Handle the transition out**: the first created item appears where the message was, and focus moves to it or to its heading.
7. **Handle the transition in**: after deleting the last item, show the message with undo and place focus on something that still exists.

## Decisions

- **Sample data** when the value appears only in a filled view, such as charts or pipelines. Label it plainly, exclude it from exports, billing and metrics, and delete it with one action.
- **Template gallery** if a blank canvas is the obstacle.
- **Hide the section** if it is optional, secondary and the user cannot affect it.
- **Show 0** as a number in totals and charts where zero is a legitimate measurement. "No data" and "0" are different answers.

## Pitfalls

- **Flash of emptiness.** The list state starts as `[]`, so the message renders before the first response. Model "not loaded" separately from "loaded and empty".
- **Stale filters restored from a previous visit** make a full account appear empty. Name the active filter in the message.
- **A create button for people who lack the right to create.**
- **A joke in the "completed" state** when emptiness might mean a broken feed, as in alerts, payments or medical queues. State when data was last received.
- **Illustration first, words below the fold** on a phone.
- **Two competing calls to action**, one in the toolbar and an identical one in the message. That is acceptable only if both do exactly the same thing.

## Verify

- Force each row of the matrix with a mocked response: 200 empty, 200 filtered, 403, 500, timeout, running job. Six visibly different screens result.
- Reload on a throttled connection and record the screen. No frame shows an empty message before the response.
- Delete the last item by keyboard; focus does not fall back to `body`.
- With a screen reader, the change from list to message is announced.
- Among new accounts, measure the share that take the offered action in their first session.

## References

- [NN/g: Designing empty states in complex applications](https://www.nngroup.com/articles/empty-state-interface-design/)
- [WCAG 2.2: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)
