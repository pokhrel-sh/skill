---
name: operate-authoritative-dns
description: Run authoritative zones safely, including delegation, TTL planning, secondaries, provider moves and DNSSEC signing or rollover. Use when changing nameservers, enabling or removing DNSSEC, when a secondary serves stale data, when a parent and child disagree, or when planning a record change without an outage. Not for client-side lookup failures; see debug-dns-resolution.
license: MIT
metadata:
  subcategory: names-and-trust
  technologies: dns, dnssec, bind
  stage: operate
  level: senior
  environment: any
  tools: dig, named-checkzone, rndc, delv
  outputs: zone change plan with wait times, signing policy, monitoring checks
  related: debug-dns-resolution, manage-cloud-dns-and-cutovers, manage-certificate-lifecycle
  version: '1.0'
  provenance: original
---

# Operate authoritative DNS

End state: every nameserver in the delegation gives the same answer, and each change waited for the caches that could contradict it.

## Discover

```bash
dig +short NS "$ZONE"                              # what the child says
dig +norecurse NS "$ZONE" @"$PARENT_SERVER"        # what the parent says: AUTHORITY section
dig +nssearch "$ZONE"                              # SOA serial from every server
dig +short DS "$ZONE"                              # present means signed, so order matters
```

Parent and child NS sets should match. The parent's copy has the parent's TTL, which you do not control: two days for NS under `.com`, and one day for DS.

## Workflow

Pick the procedure that matches the change. Mixing two of them in one window is how zones go dark.

### Change an ordinary record

1. Lower the record's TTL, for example to 60 s. Wait out the *old* TTL before changing anything.
2. Bump the SOA serial, run `named-checkzone $ZONE $FILE`, then reload with `rndc reload $ZONE`.
3. Confirm that all servers report the new serial. Change the record, verify, and restore the TTL afterwards. Permanently tiny TTLs turn a short provider outage into yours.

### Move to another provider

1. Export the zone and import it at the new provider. Compare every record by querying both sides, since imports lose proprietary ALIAS and geo records.
2. **If signed, take the simple path:** remove the DS at the registrar, wait at least the DS TTL, and only then disable signing. The zone stays insecure, not broken, during the move. The alternative is multi-signer DNSSEC (RFC 8901), where both providers publish each other's keys.
3. Change NS at the registrar. Keep the old provider answering, with identical data, for at least the parent's NS TTL plus a margin; one week is cheap.
4. Freeze record changes in that period, or apply them on both sides.
5. Sign at the new provider, confirm signatures with `delv @NEW_NS $ZONE`, and publish the new DS last.

### Sign with BIND

Attach `dnssec-policy` to the zone; `auto-dnssec` no longer exists in 9.20. The policy rolls ZSKs unattended. KSK rollover stalls until BIND knows the parent has the DS: configure `parental-agents`, or run `rndc dnssec -checkds -key TAG published $ZONE`. State is visible in `rndc dnssec -status $ZONE`.

## Pitfalls

- **DS left behind after signing is switched off** makes the domain SERVFAIL on validating resolvers and work elsewhere, so reports look random and regional.
- **Serial went backwards.** Moving from a date-based serial to a small number freezes secondaries, which compare by RFC 1982 arithmetic. Recover by stepping up in two increments of less than 2^31, waiting for transfer in between.
- **The SOA expire timer** makes secondaries stop answering when transfers have failed for that long. Use one to four weeks, and alert on serial mismatch well before that.
- **CNAME beside other data** is invalid, which rules it out at the zone apex, where SOA and NS live.
- **NSEC3 with extra iterations** may be treated as insecure or refused by resolvers. RFC 9276 says zero iterations and no salt.
- **Dangling CNAMEs** to deleted cloud resources let someone else claim the target. Delete the DNS record before the resource.
- **Open zone transfers.** Restrict `allow-transfer` with TSIG keys instead of addresses alone.
- **All nameservers in one network or one provider** fail together, regardless of how many names are listed.

## Verify

- Each listed server returns `aa` and an identical serial over UDP, TCP, IPv4 and IPv6.
- `dig @1.1.1.1 $ZONE SOA +dnssec` shows the `ad` flag for signed zones.
- Expiry of the RRSIG closest to its end is monitored, with an alert threshold longer than your on-call response over a holiday.
- An external probe queries the parent weekly and compares NS and DS with the intended set.

## Rollback

Restoring the old NS set works only while the old provider still serves the zone. A wrong DS is fixed by removing it at the registrar, and recovery takes up to the DS TTL, so test signing on an unimportant zone first.

## References

- [BIND DNSSEC guide](https://bind9.readthedocs.io/en/stable/dnssec-guide.html)
- [RFC 6781: DNSSEC operational practices](https://www.rfc-editor.org/rfc/rfc6781.html)
- [RFC 8901: Multi-signer DNSSEC models](https://www.rfc-editor.org/rfc/rfc8901.html)
- [RFC 9276: NSEC3 parameter guidance](https://www.rfc-editor.org/rfc/rfc9276.html)
