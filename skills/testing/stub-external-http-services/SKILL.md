---
name: stub-external-http-services
description: Replace third-party HTTP APIs in tests with WireMock, MSW or a recorded server while exercising the real client, timeouts and retries, and detect when the stub drifts from the provider. Use when tests call a live API, fail when a vendor is down, never cover 429 or timeouts, or unmatched requests silently reach the internet. Not for services your organisation also owns; see write-consumer-driven-contract-tests.
license: MIT
metadata:
  subcategory: integration
  technologies: wiremock, msw, http
  stage: test
  level: mid
  environment: any
  tools: wiremock, msw, toxiproxy
  outputs: stub set with failure cases, network block, scheduled drift check
  related: write-consumer-driven-contract-tests, choose-mocks-fakes-and-stubs, structure-jest-and-vitest-suites, propagate-timeouts-and-deadlines
  version: '1.0'
  provenance: original
---

# Stub external HTTP services

End state: no test reaches the internet, the production HTTP client runs unmodified against a local server, failure responses are covered, and a scheduled job reports when the vendor changes.

## Workflow

1. **Stub on the wire, not in the client.** Point the base URL at the stub, so that serialisation, headers, timeouts and retry middleware all execute. If the base URL is not configurable, fix that first.
2. **Block everything else.** An unmatched request must fail the test:

   | Tool | Setting |
   |---|---|
   | MSW 3 | `server.listen({ onUnhandledFrame: 'error' })` |
   | MSW 2 | `server.listen({ onUnhandledRequest: 'error' })` |
   | WireMock | Returns 404 and logs the nearest stub. Your client may treat 404 as "not found", so also assert that `GET /__admin/requests?unmatched=true` is empty |
   | Python | `pytest --disable-socket --allow-hosts=127.0.0.1` with pytest-socket |

   MSW defaults to `warn`, which prints a message and **performs the real request**. The option was renamed in version 3, so check a suite after the upgrade.
3. **Capture real responses for the seed data**, including headers. Remove tokens and personal data before committing. Hand-written JSON tends to have numbers where the vendor sends strings.
4. **Match what matters.** WireMock's `urlEqualTo` includes the query string, so a new parameter causes a mismatch; use `urlPathEqualTo` with `withQueryParam`. Assert the outgoing body and idempotency header explicitly.
5. **Add the failure set** for each vendor call: 429 with `Retry-After`, 500 then 200, 200 with an error payload, slow response, connection reset, truncated body.

   ```java
   stubFor(post("/charges").willReturn(aResponse().withFault(Fault.CONNECTION_RESET_BY_PEER)));
   stubFor(get("/rates").willReturn(ok("{}").withFixedDelay(3000)));
   ```

   For "fail, then succeed" use a WireMock scenario (`inScenario`, `whenScenarioStateIs`, `willSetStateTo`).
6. **Check drift on a schedule.** Nightly, run a few calls against the vendor sandbox and compare *shape* (keys, types, status) with the stubs. Report failures to a channel; do not block merges on someone else's uptime.

## Pitfalls

- **Zero-delay stubs hide missing timeouts.** Set the delay just above the configured timeout and assert how long the call took. Some clients have no timeout by default, Python `requests` among them.
- **Read timeouts are per read, not total.** A body dribbled slowly never triggers one. Test with `withChunkedDribbleDelay`.
- **A fixed port** collides under parallel runs. Use a dynamic port and inject it.
- **Stub state shared between tests.** Reset handlers and the request journal after each one (`server.resetHandlers()`, `WireMock.reset()`).
- **Recording once and never again.** Put the capture date in the file name, and let the drift job complain after 90 days.
- **Retrying POST after a reset** looks right in the stub. Count the requests received: two charges without the same idempotency key is the defect.

## Verify

- Disconnect the network. The suite still passes.
- Remove one stub. Its test fails with the unmatched URL in the message, not with a null reference.
- Remove the client's timeout setting. The slow-response test fails.

## References

- [WireMock: simulating faults](https://wiremock.org/docs/simulating-faults/)
- [WireMock: verifying and unmatched requests](https://wiremock.org/docs/verifying/)
- [MSW: server.listen](https://mswjs.io/docs/api/setup-server/listen)
