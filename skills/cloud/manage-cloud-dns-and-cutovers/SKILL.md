---
name: manage-cloud-dns-and-cutovers
description: Move domains and traffic between providers or endpoints with DNS without downtime. Use when changing nameservers to Route 53, Cloudflare, Cloud DNS or Azure DNS, when planning a cutover or weighted shift, when some users still reach the old server, or when DNSSEC breaks a domain with SERVFAIL. Not for resolver bugs on one host; see debug-dns-resolution.
license: MIT
metadata:
  subcategory: networking
  technologies: dns, route 53, cloudflare, cloud dns
  stage: migrate
  level: mid
  environment: cloud
  tools: dig, cloud cli, terraform
  outputs: record inventory, cutover schedule, rollback plan
  related: debug-dns-resolution, operate-authoritative-dns, implement-multi-region-disaster-recovery, configure-cloud-load-balancers
  version: '1.0'
  provenance: original
---

# Manage cloud DNS and cutovers

End state: nameserver moves and traffic moves happen on different days, each can be reversed within a known number of minutes, and the old target stays up until its last resolver lets go.

## Discover

- Export the zone file from the current provider. You cannot list a zone from outside, so names absent from the export are missed. Compare with query logs or certificate transparency for forgotten hosts.
- Note the TTL of every record you will change, the SOA negative TTL, and whether a DS record exists: `dig +short DS "$DOMAIN"`.

## Workflow

### Change nameservers

1. **Recreate all records in the new zone**, including MX, SPF/DKIM TXT, CAA and any delegated subdomains.
2. **Compare both sides directly** before anything points to the new one:

   ```bash
   while read -r name type; do
     old=$(dig +short "$name" "$type" "@$OLD_NS" | sort)
     new=$(dig +short "$name" "$type" "@$NEW_NS" | sort)
     [ "$old" = "$new" ] || printf 'DIFF %s %s\n' "$name" "$type"
   done < records.txt
   ```

3. **Handle DNSSEC first.** Remove the DS record at the registrar and wait out its TTL. If nameservers change while the parent still holds the old DS, validating resolvers answer SERVFAIL and everyone behind them loses the domain.
4. **Change the NS set at the registrar.** The parent's NS TTL is out of your control, commonly 48 hours for `.com`. Keep both zones identical and serving for that whole period.
5. **Re-sign in the new provider and publish the new DS** only after the old nameservers no longer receive queries.

### Move traffic

1. **Lower the TTL to 60 seconds, then wait one full *old* TTL.** Lowering it an hour before the move does nothing if it was a day.
2. **Prepare the target**: certificate issued for the real hostname, CAA allowing that CA, and a test with `curl --resolve`.
3. **Shift by weight** if the provider supports it: 5%, 25%, 100%, watching errors at each step. DNS weights apply per resolver, so one large ISP can move your numbers in a lump.
4. **Keep the old endpoint serving or proxying to the new one** for days. Some clients ignore TTL completely.
5. **Raise the TTL again** once stable.

## Pitfalls

- **Querying a new name too early caches its absence** for the SOA negative TTL. Create the record before anyone tests it.
- **An apex cannot be a CNAME.** Provider alias or flattened records solve it, but are not portable in an export.
- **Alias records to AWS resources have no TTL you can set.** Planning a five-second cutover around one fails.
- **A private zone hides the public one completely.** Names present only in the public zone return NXDOMAIN inside the network.
- **DNS failover must not need the control plane.** Changing records by API during a provider incident may be impossible. Configure health-checked failover records in advance.
- **Records left behind can be hijacked.** A CNAME to a deleted bucket or app host can be claimed by someone else. Delete the record before the resource.

## Verify

- `dig +trace "$DOMAIN"` ends at the new nameservers, and at least two public resolvers agree.
- A validating resolver returns the `ad` flag after DNSSEC is re-enabled.
- Send and receive a test email through the new zone.
- Requests to the old endpoint fall to zero, or to known bots, before you turn it off.

## Rollback

For a traffic move, restore the previous value; exposure is the low TTL. For a nameserver move, reversal takes as long as the parent TTL, so fix forward in the new zone instead.

## References

- [Move an in-use domain to Route 53](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/migrate-dns-domain-in-use.html)
- [Route 53 DNS best practices](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/best-practices-dns.html)
- [RFC 2308: negative caching](https://www.rfc-editor.org/rfc/rfc2308)
