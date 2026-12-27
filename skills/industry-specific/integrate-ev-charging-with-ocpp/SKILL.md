---
name: integrate-ev-charging-with-ocpp
description: Build a charging station management system or charger client on OCPP 1.6J, 2.0.1 or 2.1, handling offline sessions, meter values, security profiles and smart charging. Use when chargers connect but never charge, sessions go missing after a network outage, energy bills are off, or funding rules name an OCPP version. Not for general socket scaling; see scale-websocket-servers.
license: MIT
metadata:
  subcategory: energy-telecom
  technologies: ocpp, websocket, iso 15118
  stage: implement
  level: senior
  environment: ev charging backend
  tools: ocpp simulator
  outputs: connection handler, transaction store, charging profile policy, conformance tests
  related: scale-websocket-servers, configure-mutual-tls, model-state-machines-explicitly, provision-iot-devices-securely, forecast-energy-load
  version: '1.0'
  provenance: original
---

# Integrate EV charging with OCPP

End state: every kWh dispensed is in exactly one transaction, including those recorded offline, and a station that loses contact still obeys a safe power limit.

## Discover

- Ask each vendor for protocol version, certified profiles and firmware. OCPP 1.6 and 2.0.1 are not compatible. OCPP 2.1 (2025) keeps application logic written for 2.0.1 valid.
- **US federal funding:** 23 CFR 680.108 requires chargers in covered projects to conform to OCPP 2.0.1 and ISO 15118, networks to support OCPI 2.2.1, and hardware that can switch network provider. Section 680.116 requires more than 97% average annual uptime per port. Confirm with the state agency whether the project is covered.
- **EU public charging:** Regulation (EU) 2023/1804, amended by Delegated Regulation (EU) 2025/656, phases in ISO 15118 requirements from 2026 and 2027. Read its Annex II for your charger type.

## Workflow

1. **Negotiate the version by WebSocket subprotocol** (`ocpp1.6`, `ocpp2.0.1`). The station identity is the last URL path segment. Reject unknown identities during the handshake.
2. **Respect the call rule:** each side may have only one unanswered request at a time. Queue outgoing commands per station and match by message ID. Flooding is a common reason for stations "ignoring" commands.
3. **Answer `BootNotification` with the correct time and heartbeat interval.** Stations set their clock from it, and meter timestamps follow. Use `Pending` to configure a station before it is accepted.
4. **Handle transactions by version.** In 1.6 the server issues `transactionId` in the `StartTransaction` reply; in 2.0.1 the station creates it and sends `TransactionEvent` messages with a sequence number.
5. **Accept late and repeated messages.** After an outage, a station replays its queue with original timestamps. Upsert by station and transaction, and price by the event's own time.
6. **Compute energy from the meter's start and stop registers.** Use periodic `MeterValues` for display and as fallback only.
7. **Set charging limits in layers:** a station maximum that protects the site connection, a default profile for new sessions, then per-transaction profiles.

## Decisions

- **Offline authorisation:** permit known cards from a local list, and decide who bears unpaid sessions for unknown ones. For public fast charging, availability usually wins.
- **Security profile:** use TLS with client certificates where hardware permits, TLS with a password otherwise. Unencrypted basic authentication belongs only inside a private network.
- **Load management:** put the fail-safe limit in the station, since a central controller cannot reduce load it cannot reach.

## Pitfalls

- Units: the energy register defaults to Wh in OCPP 1.6 when the unit is omitted. Assuming kWh makes bills a thousand times wrong.
- A reply lost by the server makes the 1.6 station resend `StartTransaction`; without deduplication on connector, card, timestamp and meter start you open two sessions.
- `Accepted` for a remote start means the request was accepted, not that the cable is locked and energy flows. Wait for the transaction and a rising meter.
- Proxies with a 60-second idle timeout cut quiet sockets. Set WebSocket ping below that.
- Reconnection storms follow each server deploy. Drain slowly and spread reconnects.
- Selling by kWh can require legally approved metering, with signed readings in Germany for example. Consult a metrology specialist.

## Verify

- Disconnect the station mid-session, stop charging, wait an hour, reconnect: one closed transaction with the right times and energy.
- Compare the sum of transactions with the station's own meter register each month.
- Cut the management system and measure site current with all bays in use; it remains under the fallback limit.
- Run the Open Charge Alliance test cases, or an independent simulator, for each version you claim.

## References

- [Open Charge Alliance, OCPP versions](https://openchargealliance.org/protocols/open-charge-point-protocol/)
- [23 CFR Part 680](https://www.ecfr.gov/current/title-23/chapter-I/subchapter-G/part-680)
- [Delegated Regulation (EU) 2025/656](https://eur-lex.europa.eu/eli/reg_del/2025/656/oj/eng)
- [EVRoaming Foundation, OCPI](https://evroaming.org/ocpi/)
