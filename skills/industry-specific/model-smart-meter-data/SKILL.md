---
name: model-smart-meter-data
description: Store and process electricity, gas or water meter readings with correct intervals, units, multipliers, estimates and corrections. Use when daily totals are wrong twice a year, usage goes negative after a meter swap, kW and kWh get mixed, solar customers show odd consumption, or bills change after late data. Not for predicting demand; see forecast-energy-load.
license: MIT
metadata:
  subcategory: energy-telecom
  technologies: sql, timescaledb, dlms/cosem, green button
  stage: design
  level: senior
  environment: utility data platform
  tools: sql client
  outputs: reading schema, validation rules, revision history, billing aggregates
  related: store-time-series-with-timescaledb, forecast-energy-load, handle-time-zones-and-calendars-correctly, model-temporal-and-bitemporal-data, validate-data-quality-with-expectations
  version: '1.0'
  provenance: original
---

# Model smart meter data

End state: any bill can be reproduced from the readings known on its issue date, and every interval states its unit, direction, quality and origin.

## Workflow

1. **Separate the entities.** A service point is a place; a meter is a device installed there for a period; a channel is one measured quantity on that device. Customers and tariffs attach to the service point. Readings attach to the channel.
2. **Record the channel's meaning:** quantity, direction (import or export), unit, interval length, and whether values are cumulative registers or interval deltas. DLMS/COSEM identifies these with OBIS codes, for instance `1.0.1.8.0.255` for total active energy imported and `1.0.2.8.0.255` for exported.
3. **Store interval start in UTC plus the duration.** Sources differ on whether a timestamp marks the start or the end of the interval. Confirm by comparing with a register reading; a one-interval shift is invisible in totals and ruins time-of-use billing.
4. **Apply multipliers once.** Large customers are metered through current and voltage transformers, so the device value may need a factor such as 200. Store the raw value, the factor with effective dates, and the computed value.
5. **Validate, estimate, edit.** Check gaps, spikes, sum of intervals against register advance, and negative deltas. Fill gaps with a marked estimate, and never overwrite the original.
6. **Keep revisions.** Key rows by channel, interval start and version, with received time and status `raw`, `estimated`, `actual` or `edited`. Billing records which version it used.
7. **Aggregate in the site's local day** from UTC intervals, using its IANA zone.

## Decisions

- **Cumulative or interval storage:** keep both if delivered. Registers survive lost intervals and prove totals; intervals give the shape.
- **Net or gross:** store import and export separately. Netting at ingest is irreversible and conflicts with tariffs that price them differently.
- **Late data:** adjust in the next bill below an agreed amount, rebill above it. The regulator or tariff often dictates this, along with how far back you may go.

## Pitfalls

- **Clock changes:** with 15-minute data the spring day has 92 intervals and the autumn day 100. A check for exactly 96 flags good data twice a year, and grouping on local clock time merges the repeated hour.
- **Registers roll over.** A five-digit register goes from 99999 to 00000, so a negative delta may be rollover, exchange or reverse flow. Use the device's digit count and install dates to decide.
- kW is power, kWh is energy: a 15-minute average of 4 kW is 1 kWh. Summing kW columns overstates energy by four.
- A meter exchange needs the final reading of the old and first reading of the new device. Without both, consumption between them vanishes.
- Zero is ambiguous: vacant house, outage or failed communication. Keep "missing" distinct.
- Fine-grained readings reveal when people are home. In the EU they are personal data under GDPR for households, and US state utility commissions set their own access rules. Restrict and aggregate accordingly.

## Verify

- Interval sum equals register advance within meter resolution, per channel and per billing period.
- Fixtures for both clock-change days, in a zone with and one without daylight saving.
- Swap a meter mid-month in a test and confirm continuous consumption.
- Reproduce three historical bills after loading corrections; the originals still come out the same.
- Track daily the percentage of expected intervals received and the share that is estimated.

## References

- [DLMS User Association, COSEM and OBIS](https://www.dlms.com/)
- [Green Button developer documentation](https://green-button.github.io/)
- [IANA zones in Python zoneinfo](https://docs.python.org/3/library/zoneinfo.html)
