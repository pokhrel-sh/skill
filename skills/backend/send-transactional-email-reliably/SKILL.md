---
name: send-transactional-email-reliably
description: Deliver receipts, password resets and verification mail once, authenticated and into the inbox, with bounce handling and separated streams. Use when emails land in spam, when Gmail rejects mail as unauthenticated, when users get duplicate receipts, when reset links are "already used" on first click, or when setting up SPF, DKIM and DMARC. Not for choosing among channels; see build-multichannel-notification-system.
license: MIT
metadata:
  subcategory: capabilities
  technologies: smtp, dns, any
  stage: implement
  level: mid
  environment: backend service
  tools: dig, email provider console
  outputs: dns records, send pipeline, bounce and complaint handling, deliverability checks
  related: build-multichannel-notification-system, build-reliable-background-jobs, receive-and-verify-webhooks, implement-password-storage-and-reset
  version: '1.0'
  provenance: original
---

# Send transactional email reliably

End state: each business event produces one message, receiving servers see aligned authentication, and addresses that bounce or complain are never mailed again.

## Workflow

1. **Authenticate the domain that people see.** DMARC passes only when SPF or DKIM passes *and* its domain aligns with the `From:` domain. Many providers use their own bounce domain by default, so SPF passes without aligning; configure a custom return-path and DKIM for your domain.

   ```bash
   dig +short TXT "$DOMAIN" | grep spf1
   dig +short TXT "$SELECTOR._domainkey.$DOMAIN"
   dig +short TXT "_dmarc.$DOMAIN"
   ```

2. **Move DMARC up in stages**: `p=none` with a `rua` address, read the reports until every legitimate sender aligns, then `quarantine`, then `reject`.
3. **Split the streams.** Put marketing on a different subdomain, and ideally different IPs, so a campaign's complaints cannot sink password resets.
4. **Enqueue from the business transaction** through an outbox row that is unique on `(event_id, template, recipient)`. Send from a worker, passing that key to the provider where it supports idempotency.
5. **Prioritise.** Login codes and resets need their own queue. Behind a 200,000-message digest they expire before delivery. Drop a code message once the code itself has expired.
6. **Consume delivery webhooks.** A successful API call means *accepted*. Store delivered, bounced and complained states; suppress the address on a hard bounce or complaint, and check the list before each send.

## Decisions

| Response | Action |
|---|---|
| SMTP 4xx, or API 429/5xx | Retry with backoff for hours, bounded by the message's useful life |
| SMTP 5xx, or API validation error | Do not retry; suppress if the mailbox does not exist |
| Timeout after the message body was sent | Unknown outcome. Retry with the same key; without provider idempotency, decide per template whether a duplicate or a gap is worse |

## Pitfalls

- **Security scanners open links.** Corporate gateways issue a `GET` on each URL and burn one-time tokens, which users report as "already used". Let the link show a page, and consume the token on an explicit `POST`.
- **SPF allows ten DNS lookups.** Adding one more `include:` can turn the whole record into a permanent error, which then fails for every sender.
- **Two SPF records are also a permanent error.** Merge them.
- **Gmail's bulk rules start at 5,000 messages a day** to personal accounts: SPF, DKIM and DMARC all present, and a complaint rate under 0.3% (aim for under 0.1%). One-click unsubscribe applies to promotional mail and not to transactional mail.
- **An upsell inside a receipt** can make it promotional, in law as well as in filters. CAN-SPAM and GDPR/ePrivacy differ here, so take legal advice before mixing them.
- **Newlines in user-supplied names** that reach a header allow header injection. Use a mail library's address type instead of string concatenation.
- **Gmail clips HTML beyond about 102 KB**, hiding the footer.

## Verify

- Send to Gmail and Outlook, open "Show original", and confirm `spf=pass`, `dkim=pass` and `dmarc=pass` with your own domain in each.
- Kill the worker between the provider call and the status update; the recipient still gets one copy.
- Send to the provider's bounce and complaint simulator addresses; the second attempt is suppressed.
- Track request-to-delivered time at the 95th percentile for login codes, and alert on it separately.

## References

- [Google email sender guidelines](https://support.google.com/a/answer/81126)
- [RFC 7489, DMARC](https://www.rfc-editor.org/rfc/rfc7489)
- [RFC 7208, SPF processing limits](https://www.rfc-editor.org/rfc/rfc7208#section-4.6.4)
