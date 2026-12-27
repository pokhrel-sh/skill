---
name: debug-dns-resolution
description: Work out why a name resolves wrongly, slowly or not at all by comparing the application's resolver path with direct queries at each step. Use when seeing NXDOMAIN, SERVFAIL, "temporary failure in name resolution", ENOTFOUND, EAI_AGAIN, five-second lookup delays, or when dig works but the application does not. Not for running your own zones; see operate-authoritative-dns.
license: MIT
metadata:
  subcategory: names-and-trust
  technologies: dns, linux, macos
  stage: debug
  level: mid
  environment: any
  tools: dig, resolvectl, scutil, getent, tcpdump
  outputs: faulty resolver or record identified, fix, cache expiry time
  related: operate-authoritative-dns, implement-service-discovery, debug-kubernetes-networking, manage-cloud-dns-and-cutovers
  version: '1.0'
  provenance: original
---

# Debug DNS resolution

End state: you know which component returned the wrong answer (application cache, stub, recursive resolver or authoritative server) and when the last cached copy expires.

## Workflow

1. **Ask the way the application asks.** `dig` reads only the DNS server; it skips `/etc/hosts`, NSS modules, mDNS and per-domain resolvers.

   ```bash
   getent ahosts "$NAME"                     # Linux: the libc path, both families
   dscacheutil -q host -a name "$NAME"       # macOS: the system path
   ```

2. **Find the resolver in use.** On Linux with systemd-resolved, `/etc/resolv.conf` shows only `127.0.0.53`; the real servers are in `resolvectl status`, per link. On macOS `scutil --dns` lists scoped resolvers, including those a VPN installed; `/etc/resolv.conf` is not consulted by most applications.
3. **Compare answers** and read the status and flags, not only the address:

   ```bash
   dig "$NAME" A                             # the default resolver
   dig @1.1.1.1 "$NAME" A                    # an independent resolver
   dig +norecurse @"$AUTH_NS" "$NAME" A      # the authoritative server: expect the aa flag
   dig +trace "$NAME"                        # delegation walk, bypassing the resolver's cache
   ```

4. **Interpret the result.**

   | Response | Meaning | Next |
   |---|---|---|
   | NXDOMAIN | The name does not exist, for *any* type | Typo, search suffix, or a negative cache entry |
   | NOERROR with zero answers | The name exists but not this type | Query A and AAAA separately |
   | SERVFAIL | The resolver could not get a valid answer | Retry with `+cd`; success means DNSSEC validation fails |
   | REFUSED | That server does not serve you or the zone | Wrong server, or an ACL |
   | Timeout | Filtering, or a large response lost | `+tcp`, then `+bufsize=1232` |

5. **Compute when it heals.** Run `dig` twice against the caching resolver; the TTL counts down to the refresh. A negative answer lives for the smaller of the SOA record's TTL and its last field (RFC 2308).
6. **Flush only what you control.** Linux: `resolvectl flush-caches`. macOS: `sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder`. Then restart runtimes that hold their own cache.

## Pitfalls

- **Delays of exactly 5 s, or multiples,** are a lost query. That is glibc's default timeout before it tries the next server. With A and AAAA sent in parallel from one socket, a conntrack race on NAT hosts can drop one. Test with `RES_OPTIONS=single-request-reopen`.
- **`ndots:5` in Kubernetes** makes `api.example.com` try every search suffix first, multiplying queries. A trailing dot on the name avoids it.
- **An AAAA lookup that answers NXDOMAIN poisons the A record.** Broken load balancers do this. The resolver caches "no such name" for all types.
- **More than three `nameserver` lines are ignored** by glibc. The servers are a failover list, so split views across them do not merge.
- **Alpine differs.** musl queries all nameservers in parallel and takes the first answer, so mixing an internal and a public server gives random NXDOMAINs.
- **JVMs cache on their own**: 30 s for success by default, and forever where an old security-manager setup is in place. Check `networkaddress.cache.ttl`.
- **`+trace` can mislead behind split-horizon DNS**, as it goes to the public servers your clients never use.
- **The dig bundled with macOS is old** and prints extended error codes as a raw `OPT=15` line. Newer builds spell out the DNSSEC reason.

## Verify

- The system path (step 1) and the authoritative answer agree on every affected host, for A and AAAA.
- Lookup time on a cache miss stays below 100 ms or so for 100 consecutive names. `dig` prints it as "Query time".
- The application, not only the shell, connects to the new address: confirm with `ss -tnp` or `lsof -nP -i`.

## References

- [RFC 2308: Negative caching](https://www.rfc-editor.org/rfc/rfc2308.html)
- [RFC 8914: Extended DNS errors](https://www.rfc-editor.org/rfc/rfc8914.html)
- [resolv.conf manual](https://man7.org/linux/man-pages/man5/resolv.conf.5.html)
