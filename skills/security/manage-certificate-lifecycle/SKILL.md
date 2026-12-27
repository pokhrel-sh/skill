---
name: manage-certificate-lifecycle
description: Inventory, automate, monitor and renew TLS certificates as public lifetimes fall to 100 and then 47 days. Use when a site shows NET::ERR_CERT_DATE_INVALID, renewals are calendar reminders, ACME succeeded but the server still presents the old certificate, clientAuth certificates stop being issued, or a renewal plan is needed for vendors and appliances. Not for diagnosing a failed handshake; see debug-tls-handshake-failures.
license: MIT
metadata:
  subcategory: crypto
  technologies: acme, tls, cert-manager, certbot
  stage: operate
  level: mid
  environment: linux, kubernetes, cloud
  tools: openssl, certbot
  outputs: certificate inventory, automated renewal, served-certificate monitoring, emergency reissue runbook
  related: debug-tls-handshake-failures, configure-mutual-tls, rotate-cryptographic-keys, manage-cloud-dns-and-cutovers, provision-iot-devices-securely
  version: '1.0'
  provenance: original
---

# Manage the certificate lifecycle

End state: no public certificate is renewed by hand, monitoring looks at what clients receive, and reissuing everything in a day is a practised operation.

## Discover

- Combine Certificate Transparency search results for your domains, cloud provider listings, Kubernetes `Certificate` objects and a TLS scan of owned address ranges. CT finds certificates other teams bought.
- Record per entry: names, issuer, where the key lives, what reloads it, owner, and any client that pins it.

## The schedule to plan for

| Public TLS certificates issued from | Maximum validity | Domain-validation reuse |
|---|---|---|
| 15 March 2026 | 200 days | 200 days |
| 15 March 2027 | 100 days | 100 days |
| 15 March 2029 | 47 days | 10 days |

These come from CA/Browser Forum ballot SC-081v3. Let's Encrypt moves faster: its default profile goes to 64 days on 10 February 2027 and 45 days on 16 February 2028. Private CAs are outside these rules.

## Workflow

1. **Rank by manual effort.** Appliances, partner portals and mail gateways are the real project; web servers are easy.
2. **Automate with ACME.** Use DNS validation for wildcards and hosts without inbound HTTP, delegating `_acme-challenge` by CNAME to a zone whose credentials can change nothing else.
3. **Renew by ratio or by the CA's hint.** ACME Renewal Information (RFC 9773) lets the CA move the window earlier when it must revoke. Otherwise renew when a third of the lifetime remains. "30 days before expiry" is wrong for a 45-day certificate.
4. **Couple renewal to reload.** Use a deploy hook, then check the running listener.
5. **Restrict issuance** with CAA records, including the `accounturi` parameter if your CA supports it.
6. **Monitor the served chain from outside**:

   ```bash
   openssl s_client -connect "$HOST:443" -servername "$HOST" </dev/null 2>/dev/null \
     | openssl x509 -noout -serial -enddate -checkend 1209600
   ```

   Alert on remaining fraction of lifetime, and separately on a renewal that has not happened when due.
7. **Write the mass-reissue runbook.** Baseline Requirements oblige CAs to revoke some certificates within 24 hours or 5 days, whatever your change freeze says.

## Pitfalls

- **Renewed on disk, old in memory.** Processes read certificates at start. The job reports success for weeks and the outage arrives on the original expiry date.
- **One node of many** missed the reload, so checks through the load balancer pass intermittently. Test each backend by address.
- **Public certificates for mutual TLS clients are ending.** Browser root programmes require server-only hierarchies, so `clientAuth` disappears from public issuance; move client identity to a private CA.
- **Pinned leaf or intermediate** in a mobile app breaks at the next issuer change. Pin a backup key you hold, or do not pin.
- **Rate limits.** A crash loop that requests new certificates locks you out for days. Persist the ACME account and certificates, and test on the staging endpoint.
- **OCSP-dependent settings.** Let's Encrypt shut down its OCSP service in 2025; `must-staple` and stapling checks fail there.

## Verify

- Force a renewal in staging and observe the new serial on every listener with no restart by hand.
- Block the ACME endpoint; the alert fires with at least a week of validity left.
- Reissue and deploy a sample of ten certificates under the runbook and time it.

## References

- [CA/Browser Forum ballot SC-081v3](https://cabforum.org/2025/04/11/ballot-sc081v3-introduce-schedule-of-reducing-validity-and-data-reuse-periods/)
- [Let's Encrypt: from 90 to 45 days](https://letsencrypt.org/2025/12/02/from-90-to-45)
- [RFC 9773 ACME Renewal Information](https://www.rfc-editor.org/rfc/rfc9773)
