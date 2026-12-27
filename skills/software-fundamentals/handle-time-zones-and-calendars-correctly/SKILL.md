---
name: handle-time-zones-and-calendars-correctly
description: Store, compute and display dates and times correctly across daylight saving, zone rule changes and calendar edge cases by choosing between instant, local date and zoned time. Use when events shift by an hour, birthdays or due dates show one day off, reports double count a day, or recurring jobs skip or repeat. Not for faking clocks in tests; see test-time-and-randomness-deterministically.
license: MIT
metadata:
  subcategory: design
  technologies: python, java, javascript, go, postgresql
  stage: implement
  level: mid
  environment: any
  tools: sql client, tz database
  outputs: time type decisions per field, conversion rules, edge-case tests
  related: test-time-and-randomness-deterministically, schedule-distributed-cron-jobs, model-temporal-and-bitemporal-data, handle-money-and-decimal-arithmetic
  version: '1.0'
  provenance: original
---

# Handle time zones and calendars correctly

End state: each field has the type its meaning requires, all arithmetic states whether it is calendar or elapsed, and tests cover the two transition days.

## Decisions

| Meaning | Store | Never |
|---|---|---|
| Something happened (log, payment) | Instant in UTC | Local time without offset |
| Future human appointment | Local date-time plus IANA zone id; derived UTC for indexing | UTC only: if the zone's rules change, the meeting moves |
| Birthday, invoice date, holiday | Date without time or zone | Midnight timestamp |
| Opening hours, daily alarm | Local time plus zone or venue | Offset such as `+02:00` |
| Duration for timeouts | Monotonic clock | Difference of wall-clock reads |

"Store everything in UTC" is right only for the first row.

## Workflow

1. **Label each time field** in the schema with one row above. Renaming `date` to `occurred_at` or `due_on` exposes most mistakes.
2. **Carry IANA ids** (`Europe/Paris`), not abbreviations or offsets. An offset cannot tell you next month's offset.
3. **Convert at the edges.** Take the user's zone explicitly. The server's zone must not matter: run CI under `TZ=Pacific/Kiritimati` (UTC+14) to find dependencies.
4. **Choose arithmetic deliberately.** "Tomorrow, same time" is calendar arithmetic in the local zone. "In 24 hours" is instant arithmetic. They differ twice a year.
5. **Use half-open ranges**: `>= start AND < next_start`. `23:59:59` loses the last second's fractions.
6. **Bucket by the business zone**, stated: `date_trunc('day', ts, 'America/New_York')` in PostgreSQL 12 or later.
7. **Set a policy for gaps and overlaps**, and write it down. For 02:30 on a skipped hour choose shift forward or skip; for a repeated 01:30 choose first or second.

## Pitfalls

- **PostgreSQL `timestamptz` does not store a zone.** It converts to UTC and discards the original. If you need the zone, add a column. Plain `timestamp` silently ignores an offset in the input.
- **Python aware arithmetic is wall-clock arithmetic within one zone.** Noon plus `timedelta(hours=24)` across the US spring change gives noon next day, 23 real hours later. Convert to UTC first for elapsed time.
- **JavaScript parses by format**: `new Date("2026-03-10")` is UTC midnight, `new Date("2026-03-10T00:00")` is local. The first shows as 9 March in the Americas, the classic off-by-one birthday.
- **Java pattern `YYYY` is week-based year.** It prints the wrong year in the last days of December. Use `yyyy` or `uuuu`.
- **Slim containers may lack the tz database.** Go can embed it through `time/tzdata`; Python uses the `tzdata` package. Old copies are wrong for countries that recently changed rules, so patch them like any dependency.
- **Not every offset is whole hours**, and not every day has a midnight: some zones have changed clocks at 00:00. Ask the library for "start of day".
- **Month arithmetic does not reverse.** 31 January plus one month clamps to 28 February; adding another gives 28 March. Compute recurrences from the original anchor.

## Verify

- Test the gap, the overlap, 29 February, 31st-of-month recurrence, and a UTC+14 and UTC-11 user looking at the same instant.
- A day bucket for the autumn change contains 25 hourly rows and the spring one 23, for a zone that observes both.
- Round-trip a future appointment through save, load and display with the server's `TZ` changed.

## References

- [PostgreSQL date/time types](https://www.postgresql.org/docs/current/datatype-datetime.html)
- [Python zoneinfo and fold](https://docs.python.org/3/library/zoneinfo.html)
- [IANA time zone database](https://www.iana.org/time-zones)
- [RFC 9557: timestamps with zone information](https://www.rfc-editor.org/rfc/rfc9557.html)
