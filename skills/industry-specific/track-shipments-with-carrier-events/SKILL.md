---
name: track-shipments-with-carrier-events
description: Ingest tracking events from parcel and freight carriers, normalise them into one shipment timeline and detect stalled or lost parcels. Use when tracking pages jump backwards, a parcel shows delivered and then in transit, carrier status codes differ, polling hits rate limits, or a USPS Web Tools integration stopped working. Not for driver assignment; see build-dispatch-and-eta-systems.
license: MIT
metadata:
  subcategory: logistics
  technologies: rest, webhooks, epcis
  stage: implement
  level: mid
  environment: logistics backend
  tools: carrier sandbox apis
  outputs: event store, status mapping, exception alerts
  related: build-dispatch-and-eta-systems, receive-and-verify-webhooks, build-idempotent-message-consumers, design-anti-corruption-layer, handle-time-zones-and-calendars-correctly
  version: '1.0'
  provenance: original
---

# Track shipments with carrier events

End state: an append-only event log per package, a status computed from it, and alerts for parcels that have gone quiet.

## Workflow

1. **Model shipment, package and tracking number separately.** One order may ship as five packages, and a multi-piece shipment has a master number plus one per piece. "Delivered" for the master can mean one piece arrived.
2. **Subscribe before the label is handed over**, and keep polling as the fallback. Poll on a schedule that depends on state: rarely while only a label exists, more often on the expected delivery day, never after a terminal state plus a grace period.
3. **Store the raw event** and derive a deduplication key from carrier, tracking number, carrier code, event time and location. Carriers seldom supply an event ID.
4. **Map carrier codes to a small internal set:** `label_created`, `accepted`, `in_transit`, `out_for_delivery`, `delivery_attempted`, `available_for_pickup`, `delivered`, `returning`, `returned`, `exception`. Unknown codes go to `unmapped` with an alert, never to `in_transit`.
5. **Compute status by event time and precedence**, not arrival order. Scans upload in bursts when a van returns to the depot, so an 08:00 event can arrive after the 14:00 one.
6. **Detect silence.** Per carrier, service and lane, learn the usual gap between scans. Alert at a high percentile, for instance the 98th, instead of using one global number of days.

## Decisions

- **Aggregator or direct integration:** an aggregator normalises codes and saves work beyond two or three carriers. Go direct when you need label purchase, claims or proof of delivery in the same flow.
- **Is `delivered` final?** Treat it as provisional for a day or two. Mis-scans and wrong-address corrections occur, so delay irreversible actions such as closing a claim window or paying a seller.
- **Partner visibility exchange:** if trading partners need the events, use GS1 EPCIS 2.0 rather than inventing a schema. Its events state what, when, where, why and, from version 2.0, how.

## Pitfalls

- **A label is not possession.** `label_created` starts no transit clock; the first physical scan does. Merchants who tell buyers "shipped" at label creation generate the support tickets.
- Tracking numbers are recycled after some months. Bound queries by ship date, or a new parcel inherits last year's delivery.
- Many feeds give local time with no offset. Derive the zone from the scan facility's location, and keep the original string.
- USPS retired the Web Tools APIs on 25 January 2026. The replacement on its developer portal uses OAuth and different credentials, so old user IDs cannot be reused.
- Estimated delivery dates may move daily. Store each version, otherwise you cannot measure whether the carrier or your promise was wrong.
- A tracking number in a URL shows recipient city, and sometimes name or signature. Require a second factor such as postcode before displaying proof of delivery.

## Verify

- Replay one parcel's events in random order, 100 times; the final status and timeline are identical each time.
- Send every documented code for each carrier through the mapper and list the ones that fall to `unmapped`.
- Compare your delivered timestamps with a carrier invoice or manifest for one week.
- Stop the webhook endpoint for six hours, restart it, and confirm that polling fills the gap.

## References

- [USPS Web Tools retirement notice](https://www.usps.com/business/web-tools-apis/)
- [GS1 EPCIS standard](https://ref.gs1.org/standards/epcis/)
