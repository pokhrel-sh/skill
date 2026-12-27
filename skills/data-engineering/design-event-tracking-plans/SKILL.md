---
name: design-event-tracking-plans
description: Specify product analytics events with names, typed properties, identity rules, consent and validation so funnels can be trusted. Use when the same action is tracked under three names, when signup counts differ between backend and analytics, when anonymous and logged-in activity do not join, or before instrumenting a new feature. Not for experiment statistics; see analyze-ab-tests.
license: MIT
metadata:
  subcategory: analytics
  technologies: any
  stage: design
  level: mid
  environment: web and mobile analytics
  tools: analytics debugger, json schema
  outputs: tracking plan, event schemas, validation in CI, identity rules
  related: analyze-ab-tests, define-semantic-metrics-layer, minimize-and-classify-personal-data, evolve-dataset-schemas, manage-event-time-and-watermarks
  version: '1.0'
  provenance: original
---

# Design event tracking plans

End state: a versioned list of events in which each entry answers a named question, code cannot send an event that is not listed, and server records confirm the important counts.

## Workflow

1. **Begin with decisions.** Write the questions the team will act on, then the smallest set of events that answers them. An event with no question is not added.
2. **Name by object and past-tense action**, `Order Completed` or `order_completed`, one style only. Differences go into properties: `Button Clicked` with a `button` property is less useful than a business event, and `signup_completed_google` should be `signup_completed` with `method: google`.
3. **Specify each event:**

   ```yaml
   event: order_completed
   version: 2
   question: What share of started checkouts is paid, by payment method?
   trigger: Payment provider confirms the charge, not the button click
   source: server
   owner: checkout-team
   properties:
     order_id: {type: string, required: true}
     value_minor: {type: integer, required: true, note: minor currency units}
     currency: {type: string, required: true, pattern: "^[A-Z]{3}$"}
     payment_method: {type: string, enum: [card, paypal, invoice]}
   ```

4. **Choose the source.** Send money, account and entitlement events from the server. Ad blockers, closed tabs and offline devices lose client events, and the loss differs by browser, which distorts comparisons. Use the client for what only it knows, such as views and scrolls.
5. **Define common properties once**: `event_id`, client and server timestamps, app version, platform, session ID, anonymous ID, consent state.
6. **Generate typed wrappers** from the plan, so an unlisted event fails to compile.
7. **Remove as well as add.** Each quarter list events not queried in 90 days and retire them.

## Identity rules

- Create the anonymous ID on first use, and send both IDs on the first authenticated event so the two can be linked.
- Reset the anonymous ID at logout. Shared devices otherwise merge several people into one user.
- Decide whether history before login is reassigned to the user. It changes past funnel numbers, so document the choice.

## Pitfalls

- **Client clocks are wrong.** Keep the server receipt time, and correct with `event_time + (received_at - sent_at)`. Without `sent_at`, an event queued offline for two days looks like a two-day clock error.
- **Retries create duplicates.** Generate `event_id` once when the event occurs, not when it is sent, and deduplicate on it.
- **Vendor limits truncate silently.** Google Analytics 4 accepts 40 characters in an event name and 25 parameters per event, and discards what exceeds them.
- **Single-page apps** fire page views twice, or not at all on route changes.
- **Personal data in free-text and URLs.** Search terms, reset tokens and emails in query strings reach the vendor. Use an allow list of properties. Consent requirements vary by jurisdiction, so have the legal owner approve the categories.
- **Changing a trigger while keeping the name** creates a step in the chart that looks like user behaviour. Increase the version.

## Verify

- Walk through the main flow in a debugger on each platform, and compare the sequence with the plan.
- Reconcile daily `order_completed` with the orders table. Server events should match almost exactly; for client events record the usual gap and alert on a change in it.
- Report the share of events failing schema validation by app version.
- With consent refused, a network capture shows no analytics request.

## References

- [GA4 event collection limits](https://support.google.com/analytics/answer/9267744)
- [GA4 Measurement Protocol reference](https://developers.google.com/analytics/devguides/collection/protocol/ga4/reference)
- [JSON Schema specification](https://json-schema.org/specification)
