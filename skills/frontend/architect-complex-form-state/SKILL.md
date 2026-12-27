---
name: architect-complex-form-state
description: Structure large, dynamic or multi-step forms with a schema, correct dirty tracking, server errors, async checks and draft recovery. Use when a big form lags, field array rows lose or swap values, NaN or empty strings reach the API, server validation errors have nowhere to go, wizard steps forget input, or watch() stops updating under React Compiler.
license: MIT
metadata:
  subcategory: data
  technologies: react-hook-form, zod, react
  stage: design
  level: senior
  environment: browser
  tools: react devtools, playwright
  outputs: form schema, field architecture, error mapping, draft policy
  related: design-forms-that-prevent-errors, choose-react-state-management, validate-request-data-at-boundaries, design-api-error-contracts, eliminate-unnecessary-react-renders
  version: '1.0'
  provenance: original
---

# Architect complex form state

End state: one schema describes input and output shapes, each keystroke renders one field, and every way a submission can fail puts a message where the user can act on it.

## Decisions

- **Up to about ten fields, no dependencies**: native form with `FormData` and an action. No library.
- **Many fields, arrays, cross-field rules**: React Hook Form or TanStack Form, with uncontrolled inputs or per-field subscriptions.
- **Steps with branching rules**: a state machine for navigation, one form instance for values.
- **Collaborative or autosaved documents**: this is not a form. Save per field and see `implement-optimistic-updates-with-rollback`.

## Workflow

1. **Model three shapes**: what the API returns, what inputs hold (strings, empty strings), what is submitted. Convert at the edges with the schema (`z.input` and `z.output` differ once you coerce).
2. **Give every field a default**, `''` or `null`, never `undefined`; otherwise dirty checking misreports and React warns about controlled inputs.
3. **Split by section** with `FormProvider`, and subscribe narrowly with `useWatch({ name })` or `useFormState({ name })` in the component that needs it.
4. **Key array rows by `field.id`** from `useFieldArray`. The generated key hides a database `id` in `fields` (submitted values keep it), so set `keyName` when rows need both. Version 8 renames the property to `key` and removes `keyName`.
5. **Map server errors** to `setError('lines.2.sku', ...)`, and anything unmapped to `setError('root.server', ...)` shown beside the submit button.
6. **Run async checks on blur**, abort the previous one, and treat the result as advice. Uniqueness is decided at submit by the database.
7. **After saving, `reset(serverValue)`** so dirty state is relative to what was stored, not to what was first loaded.
8. **Save drafts** keyed by record id and schema version, offered to the user on return and not applied silently.

## Pitfalls

- **`valueAsNumber` yields `NaN` for an empty field.** Preprocess `''` to `undefined` or `null` in the schema.
- **`disabled` through `register` makes the value `undefined`** on submit. Use `readOnly`, or disable only the control.
- **Hidden wizard steps keep their values** as `shouldUnregister` is false by default, so abandoned branches are submitted. Let the schema be a discriminated union that strips them.
- **`watch()` under React Compiler** can return frozen values, since it relies on interior mutability. `useWatch` is safe.
- **`formState` is a proxy.** Read `isDirty` during render to subscribe; reading it only inside a handler gives stale results.
- **A background refetch overwriting edits**: pass `values` with `resetOptions: { keepDirtyValues: true }`.
- **Enter submits from any text input**, including halfway through a wizard. Decide what it does at each step.
- **Disabling Submit until valid** gives no reason for the block. Leave it enabled and move focus to the first error.

## Verify

- Fill three rows, delete the middle one, undo, reorder: the inputs and submitted JSON agree.
- Submit empty, with a non-numeric amount, and with a server-side rejection on a nested field. Each time focus lands on a message naming the problem.
- Profile one keystroke. A single field component commits.
- Double-click Submit on a slow connection: one request.
- Reload halfway, close and reopen, and open the same record in two tabs, checking the draft offered each time.

## References

- [React Hook Form: useFieldArray](https://react-hook-form.com/docs/usefieldarray)
- [React Hook Form: useForm](https://react-hook-form.com/docs/useform)
- [Zod](https://zod.dev/api)
- [WCAG 3.3.1 Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html)
