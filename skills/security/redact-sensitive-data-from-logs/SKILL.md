---
name: redact-sensitive-data-from-logs
description: Keep passwords, tokens, card numbers and personal data out of logs, traces, error reports and analytics through typed secrets, allowlisted fields and pipeline filters, and clean up what already leaked. Use when an Authorization header or email shows up in log search, Sentry captures request bodies, SQL errors print customer values, or a scanner flags PII in a log bucket. Not for choosing log structure; see design-structured-logging.
license: MIT
metadata:
  subcategory: privacy
  technologies: opentelemetry, sentry, postgresql
  stage: implement
  level: mid
  environment: backend service
  tools: log search, opentelemetry collector
  outputs: field allowlist, redaction wrapper, canary test, cleanup record
  related: design-structured-logging, configure-opentelemetry-collector-pipelines, minimize-and-classify-personal-data, manage-cloud-secrets-and-rotation, implement-data-subject-requests
  version: '1.0'
  provenance: original
---

# Redact sensitive data from logs

End state: sensitive values cannot be logged by an ordinary mistake, a planted canary never surfaces in any telemetry store, and earlier leaks are rotated, purged and recorded.

## Discover

- List the sinks: application logs, proxy access logs, traces, error tracker, APM, session replay, analytics, crash dumps, CI output, support bundles.
- Search each for shapes: `Bearer `, `eyJ` (start of a JWT), `password=`, `@` near `email`, 13 to 19 digit runs passing the Luhn check. Print counts and field paths, not matches, or your search history becomes another leak.

## Workflow

1. **If credentials were exposed, rotate first.** Purging comes second, because log copies have readers and exports you cannot recall.
2. **Fix the source with allowlists.** Log named fields; never whole request, user or config objects. A denylist of keys fails on the next new field.
3. **Give secrets a type that refuses to print**:

   ```python
   class Secret:
       __slots__ = ("_value",)

       def __init__(self, value: str):
           self._value = value

       def reveal(self) -> str:
           return self._value

       def __repr__(self) -> str:
           return "Secret(***)"

       __str__ = __repr__
   ```

4. **Move secrets out of URLs.** Reset tokens and API keys in query strings are recorded by every proxy, browser history and `Referer` on the way.
5. **Correlate with a keyed hash.** Log `HMAC(key, user_email)` cut to 16 hex characters, or an internal ID.
6. **Add a second layer in the pipeline**: a collector processor that deletes known attributes and masks patterns before export.
7. **Purge or expire old data** in each sink, check archives and SIEM copies, and record what was exposed, to whom and for how long. Unauthorised access to personal data may be a notifiable breach; under EU and UK GDPR the 72-hour clock runs from awareness, so tell privacy counsel early.

## Leaks people miss

- **PostgreSQL error details.** A unique violation reports `Key (email)=(ana@example.com) already exists`, and the driver puts that in the exception message. Log SQLSTATE and constraint name instead.
- **Local variables in stack traces.** Error trackers may capture them; disable it or scrub before sending.
- **HTTP client debug mode** prints headers. A temporary log-level change in production does this quietly.
- **Trace attributes** for SQL text, URLs and captured headers.
- **Validation errors that echo input**, including the rejected password.

## Pitfalls

- **Path-based redactors match exact paths.** A rule for `password` misses `user.password` and arrays.
- **Regex over free text** is slow and misses split or encoded values. It is a net under the allowlist, never the main control.
- **Ingest-time masking is not retroactive.** CloudWatch data protection policies, for example, act on events received after the policy exists.
- **Masking the last four digits plus full BIN plus expiry** can still exceed card-industry display rules; check with your PCI assessor.
- **Over-redaction** pushes engineers to add `print`. Keep request IDs, error codes and sizes.

## Verify

- An end-to-end test submits a unique canary as password, email, header and card field, exercises success and failure paths, then queries every sink. Zero hits.
- Raise the log level to debug in staging and repeat.
- Run the shape search on a schedule and alert on nonzero counts.

## References

- [OWASP logging cheat sheet: data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)
- [OpenTelemetry: handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
- [CloudWatch Logs data protection](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/mask-sensitive-log-data.html)
