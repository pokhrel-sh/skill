---
name: integrate-open-banking-apis
description: Connect to bank account-information and payment-initiation APIs through aggregators or directly, handling consent expiry, strong authentication and unstable transaction IDs. Use when bank links die after a few months, transactions duplicate when pending becomes booked, consent redirects fail, or someone asks about PSD2, UK Open Banking, FAPI or CFPB section 1033. Not for card acquiring; see integrate-payment-provider-safely.
license: MIT
metadata:
  subcategory: fintech
  technologies: oauth, fapi, rest
  stage: implement
  level: senior
  environment: backend service
  tools: none
  outputs: consent model, sync worker, payment status handling
  related: implement-oauth-authorization-code-with-pkce, configure-mutual-tls, implement-idempotency-keys, reconcile-financial-transactions, build-resilient-api-client
  version: '1.0'
  provenance: original
---

# Integrate open banking APIs

End state: consent is a first-class record with an expiry you act on before it lapses, and re-importing any date range produces no duplicates.

## Discover

- **Who is regulated?** In the EU and UK, reading accounts directly needs AISP authorisation, and initiating payments needs PISP authorisation. Otherwise you act through a licensed provider. Get legal confirmation before choosing direct access.
- **Which regime?** EU: PSD2 with Delegated Regulation (EU) 2018/389. PSD3 and the Payment Services Regulation were adopted in December 2026, with application expected around 2028; confirm the dates in the Official Journal. US: the CFPB's section 1033 rule (12 CFR 1033) exists, but a court stayed its compliance dates on 29 October 2025 and the Bureau is reconsidering it. Do not build a US roadmap on the original dates.

## Workflow

1. **Model consent** with scopes, account list, granted time, expiry, status and the bank's consent ID. Never infer consent from a valid access token.
2. **Schedule renewal ahead of expiry.** In the EU the account-information exemption lasts 180 days between strong authentications. In the UK, the customer instead reconfirms consent with the third party every 90 days. Prompt inside your app about two weeks before, since a lapsed link needs a full bank redirect.
3. **Use the security profile the bank publishes.** FAPI 2.0 requires pushed authorisation requests and sender-constrained tokens (mutual TLS or DPoP). Authorisation codes live at most 60 seconds, so exchange the code in the callback itself, not in a queued job.
4. **Budget unattended calls.** Under Article 36(5) of the EU technical standards, access without the customer present is limited to four times in 24 hours unless agreed otherwise. Mark requests made while the user is active, and send the customer IP header the bank specifies.
5. **Import by overlap.** Re-fetch a trailing window each run and replace pending items as a set instead of updating them one at a time.
6. **Track payment initiation to a final status.** Return from the bank redirect means the customer finished a screen, not that money moved. Poll or receive events until the payment settles or is rejected.

## Decisions

| | Aggregator | Direct |
|---|---|---|
| Choose when | Several banks or countries, no licence | Few banks, licence held, volume justifies it |
| Cost you inherit | Another consent screen, vendor outages | Certificates, per-bank quirks, regulator duties |

## Pitfalls

- **Transaction IDs may change** between pending and booked, or be missing. Match a booked item to a pending one on amount, currency, account and a date tolerance, then keep your own stable ID.
- Two genuine coffees on one day share amount, date and merchant. A content hash alone deletes one; add an occurrence index within the day.
- A `401` can mean an expired token, a revoked consent or a bank outage. Retrying a refresh on revoked consent loops forever, so read the consent resource before retrying.
- App-to-app redirects lose browser session cookies on mobile. Bind `state` to a server-side record.
- History depth often shrinks after the first hour of consent. Pull the full history immediately after authorisation.

## Verify

- Revoke access from the bank's own site. The link shows as disconnected and sync stops within one cycle.
- Import the same 30 days three times; row count and total are unchanged.
- Close the browser during a payment redirect and confirm the final status still arrives.
- Report links by days to expiry, and alert when renewals fall behind lapses.

## References

- [FAPI 2.0 Security Profile](https://openid.net/specs/fapi-security-profile-2_0-final.html)
- [Delegated Regulation (EU) 2018/389](https://eur-lex.europa.eu/eli/reg_del/2018/389/oj/eng)
- [CFPB personal financial data rights status](https://www.consumerfinance.gov/compliance/compliance-resources/other-applicable-requirements/personal-financial-data-rights/)
