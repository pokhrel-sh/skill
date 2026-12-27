---
name: configure-bgp-routing-basics
description: Bring up BGP sessions with strict import and export filters, controlled failover and safe maintenance, using FRRouting examples. Use when connecting to an ISP, cloud VPN or top-of-rack switch by BGP, when a session stays in Idle or Active, when it is Established but no routes appear, or when worried about leaking routes. Not for planning the prefixes themselves; see design-ip-addressing-and-subnets.
license: MIT
metadata:
  subcategory: infrastructure
  technologies: bgp, frr, linux
  stage: implement
  level: senior
  environment: linux router
  tools: vtysh, tcpdump, birdseye
  outputs: filtered session configuration, failover test, maintenance procedure
  related: design-ip-addressing-and-subnets, connect-private-networks-across-clouds, investigate-intermittent-network-problems, segment-networks
  version: '1.0'
  provenance: original
---

# Configure basic BGP routing

End state: sessions exchange exactly the intended prefixes, a mistake on either side cannot make you carry someone else's traffic, and maintenance drains traffic before links go down.

## Discover

- Agree in writing: both AS numbers, peering addresses, prefixes in each direction, authentication, and the maximum number of prefixes. Private AS numbers are 64512 to 65534, and 4200000000 to 4294967294.
- For public prefixes, confirm that your route object and RPKI ROA exist and match the origin AS *and the prefix length* you will announce. A /24 announced under a ROA with maxLength 22 is invalid and widely dropped.

## Workflow

1. **Write filters before the neighbour.** FRR's traditional defaults apply RFC 8212: an eBGP session without policy accepts and announces nothing.

   ```text
   ip prefix-list OURS seq 5 permit 198.51.100.0/24
   ip prefix-list DEFAULT-ONLY seq 5 permit 0.0.0.0/0
   !
   route-map TRANSIT-IN permit 10
    match ip address prefix-list DEFAULT-ONLY
   !
   route-map TRANSIT-OUT permit 10
    match ip address prefix-list OURS
   !
   ip route 198.51.100.0/24 blackhole
   !
   router bgp 64512
    no bgp default ipv4-unicast
    neighbor 203.0.113.1 remote-as 64496
    neighbor 203.0.113.1 ttl-security hops 1
    address-family ipv4 unicast
     network 198.51.100.0/24
     neighbor 203.0.113.1 activate
     neighbor 203.0.113.1 soft-reconfiguration inbound
     neighbor 203.0.113.1 route-map TRANSIT-IN in
     neighbor 203.0.113.1 route-map TRANSIT-OUT out
     neighbor 203.0.113.1 maximum-prefix 10
   ```

   The blackhole route satisfies the rule that `network` announces only what is in the routing table, and stops loops for unused addresses.
2. **Bring the session up** and check `show bgp ipv4 unicast summary`. A number in the last state column means Established. "(Policy)" there means that a filter is missing.
3. **Compare both directions:** `show bgp ipv4 unicast neighbors 203.0.113.1 advertised-routes`, then the same with `received-routes` (needs the soft-reconfiguration line) and `routes` (after filtering).
4. **Set preferences.** Outbound: `local-preference`, higher wins, applied on import. Inbound: AS-path prepending or the provider's communities. These are requests, since the remote network decides.
5. **Apply policy changes softly**: `clear bgp ipv4 unicast 203.0.113.1 soft`. A plain `clear` tears the session down.
6. **Speed up failure detection** with BFD if both sides support it. Default hold time is up to 180 s of blackholed traffic when a link fails without going down.

## Decisions

- **Idle:** no route to the peer, administratively down, or stopped by maximum-prefix.
- **Active:** TCP 179 fails. Check the firewall, the source address (`update-source`) and the TTL settings on both sides.
- **OpenSent or OpenConfirm, then reset:** wrong AS number, capability, or router ID clash. The NOTIFICATION message says which.
- **Established, then dropping every hold time:** large UPDATEs are lost to an MTU mismatch, while small keepalives pass at first.
- **Full table or default only:** take the default route unless you must choose between providers per destination.

## Pitfalls

- **Becoming transit by accident.** With two providers and no export filter, you announce each one's routes to the other. The filter must *permit your own list*, never "deny the known bad ones".
- **Route present but unused:** the next hop is unreachable. iBGP does not rewrite it, so use `next-hop-self` on border routers.
- **iBGP does not pass on routes learned by iBGP.** You need a full mesh or a route reflector.
- **`maximum-prefix` disconnects the peer.** It is an emergency brake. The prefix list is the control that rejects gracefully.
- **Asymmetric paths** are normal with BGP, but break stateful firewalls and strict reverse-path filtering.
- **Prefixes longer than /24 (IPv4) or /48 (IPv6)** are generally not accepted between networks.

## Verify

- `advertised-routes` lists your prefixes and nothing else. Confirm from outside with a public looking glass.
- Ask the peer to send one unexpected prefix, or do so in a lab. It must not reach the routing table.
- Shut the primary link during a continuous ping, and record the interruption. Restore it and confirm traffic returns.

## Rollback

Before maintenance, configure `bgp graceful-shutdown`. It tags routes with community 65535:0 (RFC 8326) so that peers which honour it move away first. Wait until traffic falls, then shut the neighbour. Keep out-of-band access, because a bad policy can remove your own route to the router.

## References

- [FRRouting BGP](https://docs.frrouting.org/en/latest/bgp.html)
- [RFC 7454: BGP operations and security](https://www.rfc-editor.org/rfc/rfc7454.html)
- [RFC 8212: Default eBGP route propagation](https://www.rfc-editor.org/rfc/rfc8212.html)
- [MANRS routing security norms](https://manrs.org/)
