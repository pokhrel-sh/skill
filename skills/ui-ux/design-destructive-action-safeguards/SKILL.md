---
name: design-destructive-action-safeguards
description: Match protection to consequence for delete, overwrite, send, revoke and bulk actions, choosing between undo, delayed commit, confirmation, typed confirmation and second approval. Use when users delete things by accident, when every click asks "Are you sure?", when Delete sits beside Save, or when a bulk action touched more records than expected. Not for backend retention or recovery jobs.
license: MIT
metadata:
  subcategory: components
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: request mocking, audit log
  outputs: action risk table, confirmation copy, undo specification
  related: design-data-tables, design-error-messages, design-keyboard-interaction-models, build-accessible-modal-and-menu-components, implement-optimistic-updates-with-rollback
  version: '1.0'
  provenance: original
---

# Design destructive action safeguards

End state: slips are reversible, serious actions show their true consequence before they run, and routine ones interrupt nobody.

## Decisions

Rate each action by reversibility, number of things affected, and whether other people are affected.

| Consequence | Safeguard |
|---|---|
| Reversible, own data, one item | Do it at once; offer undo and a trash |
| Reversible for a short time, such as sending | Delay the commit 5-30 s with a visible cancel |
| Irreversible, small scope | Confirmation naming the object and what is lost |
| Irreversible, large scope or shared | Typed confirmation of the resource name, plus impact counts |
| Catastrophic or regulated | Second approver, or a waiting period with notice to all owners |

Undo outranks confirmation: people answer frequent dialogs by reflex, so a dialog protects only when it is rare.

## Workflow

1. **List every action that removes, overwrites, publishes, charges or revokes**, including keyboard shortcuts, drag and drop, "replace" on import, and API or command-line equivalents.
2. **Make it reversible first.** Soft-delete with a stated retention period, then ask which safeguards are still needed.
3. **Compute the impact before asking**: "Deletes 3 projects, 214 files and access for 12 people. Published links stop working." Fetch real numbers, and disable confirming until they arrive.
4. **Write the dialog.** Title: the question with the object's name. Body: what is lost, what stays, whether it can be restored. Buttons: "Delete project" and "Keep project", never "OK", "Yes" or a second "Cancel" on a cancel action.
5. **Put initial focus on the least destructive button**, as the ARIA alert dialog pattern advises, so that a stray Enter does no harm.
6. **Separate by distance.** Keep destructive controls out of the row used for the frequent action, and at least one target's width from it. Put account-level ones in a labelled section of settings.
7. **Make bulk scope explicit** in the button itself: "Delete 214 files". Recheck the count at execution, and refuse if it changed.
8. **Record who, what, when** and tell affected people how to restore.

## Pitfalls

- **Undo only in a five-second toast.** People notice later, or use magnification or a screen reader. Provide the trash as well; WCAG 2.2.1 (A) limits time limits.
- **Navigating away cancels or loses the undo.** Define what happens when the tab closes in the delay window.
- **Undo that restores the row without relations**: comments, permissions, position, share links. Test the round trip.
- **Typed confirmation for ordinary deletes** teaches people to copy and paste. Reserve it.
- **Double-click passes through.** The first click opens the dialog, the second lands on its confirm button. Do not place the two at the same coordinates; ignore activation for about 300 ms after opening.
- **Red primary for a mild action** such as "Remove filter" wears the signal out.
- **Hold-to-confirm** excludes people who cannot hold a press. Offer an alternative.

## Verify

- Delete, restore, then compare the object with an export taken before. They match, relations included.
- Double-click and press Enter twice on each destructive control. Nothing irreversible happens.
- Change the selected data in a second session between opening the dialog and confirming; the action stops or restates its count.
- Read each dialog's buttons without the body. The outcome of each is still clear.
- In the audit log, track the share of deletions undone or restored. A high share points to a confusing control upstream.

## References

- [NN/g: Confirmation dialogs can prevent user errors](https://www.nngroup.com/articles/confirmation-dialog/)
- [ARIA APG: Alert and message dialogs](https://www.w3.org/WAI/ARIA/apg/patterns/alertdialog/)
- [WCAG 2.2: Timing Adjustable](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html)
