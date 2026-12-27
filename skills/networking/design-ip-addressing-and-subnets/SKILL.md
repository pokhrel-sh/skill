---
name: design-ip-addressing-and-subnets
description: Create an IPv4 and IPv6 address plan that avoids overlap, summarises cleanly and leaves room for growth across sites, clouds, VPNs and containers. Use when choosing VPC or office ranges, when two networks to be connected share 10.0.0.0/16, when a subnet or pod range runs out, or when Docker breaks access to an internal host. Not for provider-specific routing; see design-aws-vpc-networking.
license: MIT
metadata:
  subcategory: infrastructure
  technologies: ipv4, ipv6
  stage: design
  level: mid
  environment: any
  tools: python, ip, netstat
  outputs: address plan with owners, overlap check, growth thresholds
  related: design-aws-vpc-networking, connect-private-networks-across-clouds, segment-networks, configure-bgp-routing-basics
  version: '1.0'
  provenance: original
---

# Design IP addressing and subnets

End state: one registry records every range and its owner, no two networks that might ever connect overlap, and each site can be described by a single prefix.

## Discover

- Collect ranges that are *in use*, not only documented: route tables, VPN configurations, DHCP scopes, container and pod networks, and partners' ranges.
- `ip route` on Linux, or `netstat -rn` on macOS, on a well-connected host reveals networks nobody listed.
- Check container defaults. Docker allocates from 172.17.0.0/16 upwards and then parts of 192.168.0.0/16, and will quietly shadow a real network there.

## Workflow

1. **Take the largest practical block and split it hierarchically**: region or site, then environment, then tier. Each level gets one contiguous prefix, so a route or firewall rule can name it.
2. **Allocate on nibble or octet boundaries** where space allows (/16 per site, /20 per zone, /24 per subnet). People read these correctly during an outage.
3. **Reserve before assigning.** Leave the adjacent block empty so that a subnet can double by shortening its prefix. Allocate sparsely (0, 64, 128, 192), not consecutively.
4. **Size subnets from peak, not current, use.** Include rolling deployments, autoscaling limits, load balancers and one address per pod if your CNI does that. AWS reserves five addresses in each subnet, so a /28 yields 11.
5. **Plan IPv6 alongside.** A /48 per site and always /64 per LAN, as SLAAC does not work with longer prefixes. For private space, generate a random ULA prefix under fd00::/8; choosing `fd00::/48` by hand brings back the overlap problem.
6. **Check for overlap in CI** against the registry:

   ```python
   import ipaddress, itertools
   plan = {"prod-eu": "10.16.0.0/16", "office": "10.32.0.0/20", "pods": "100.64.0.0/14"}
   nets = {name: ipaddress.ip_network(cidr) for name, cidr in plan.items()}
   for (a, x), (b, y) in itertools.combinations(nets.items(), 2):
       if x.version == y.version and x.overlaps(y):
           raise SystemExit(f"{a} {x} overlaps {b} {y}")
   ```

7. **Record owner, purpose, allocation date and expected growth.** Set an alert at 70% use per subnet; renumbering takes longer than the remaining 30%.

## Decisions

- **Which private block?** Avoid 192.168.0.0/24, 192.168.1.0/24 and 10.0.0.0/24 for anything reached by VPN, since home routers use them and the user's local route wins. Prefer an unusual part of 10.0.0.0/8.
- **100.64.0.0/10** is shared carrier space. It suits pod networks that are never routed outside a cluster. It conflicts with ISPs that use CGNAT, and with overlay VPNs that number their nodes from it.
- **Existing overlap:** renumber the smaller side if you can. Otherwise use 1:1 NAT with a mapped range and DNS that returns mapped addresses. Treat it as debt with an end date, because each protocol that embeds addresses needs special handling.
- **Point-to-point links:** /31 for IPv4 (RFC 3021) and /127 for IPv6 (RFC 6164).

## Pitfalls

- **A cloud network's primary range cannot be changed later.** You can often add secondary blocks, but peers and firewalls must learn each one.
- **Peering is not transitive.** Ranges that never meet directly can still collide at a shared hub or during a merger.
- **A /24 per Kubernetes node** is a common default: a /16 pod range then stops at 256 nodes, no matter how few pods run.
- **Hard-coded addresses** in allowlists, licences and scripts are the true cost of renumbering. Search for them before committing to a date.
- **Filtering all ICMPv6** disables neighbour discovery and path MTU discovery, so IPv6 fails in ways IPv4 never did.

## Verify

- The overlap check passes with partner, VPN and container ranges included.
- Each site is reachable through one summary route; count the prefixes at the hub.
- A model of the largest planned deployment, doubled, fits without a new subnet.
- From a laptop on a typical home network, internal hosts are reachable over the VPN.

## References

- [RFC 1918: Private address allocation](https://www.rfc-editor.org/rfc/rfc1918.html)
- [RFC 6598: Shared address space](https://www.rfc-editor.org/rfc/rfc6598.html)
- [RFC 4193: Unique local IPv6 addresses](https://www.rfc-editor.org/rfc/rfc4193.html)
- [Python ipaddress module](https://docs.python.org/3/library/ipaddress.html)
