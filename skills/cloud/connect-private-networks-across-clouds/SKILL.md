---
name: connect-private-networks-across-clouds
description: Connect VPCs, virtual networks and on-premises sites privately with VPN, dedicated interconnects, transit hubs or private endpoints. Use when linking AWS, Google Cloud and Azure, when address ranges overlap, when a tunnel is up but large transfers hang, when BGP routes vanish, or when private names do not resolve across networks.
license: MIT
metadata:
  subcategory: networking
  technologies: aws, gcp, azure, ipsec, bgp
  stage: design
  level: senior
  environment: hybrid cloud
  tools: iperf3, tracepath, cloud cli
  outputs: connectivity choice, routing plan, mtu settings, dns forwarding
  related: design-ip-addressing-and-subnets, configure-bgp-routing-basics, design-aws-vpc-networking, design-azure-landing-zones-and-networking
  version: '1.0'
  provenance: original
---

# Connect private networks across clouds

End state: only the traffic that needs a path has one, each link survives the loss of a tunnel, and names resolve the same way on both sides.

## Decisions

Ask first whether you need a network or one service.

| Condition | Use |
|---|---|
| One service consumed one way, or overlapping ranges | Private endpoint: AWS PrivateLink, Private Service Connect, Azure Private Link |
| Two or three networks in one cloud, no overlap | Peering. It is never transitive |
| Many networks in one cloud | Transit Gateway or Cloud WAN, Network Connectivity Center, Azure hub or Virtual WAN |
| Between clouds, modest bandwidth, needed this week | IPsec VPN with BGP |
| Between clouds, steady high volume or latency targets | Managed cross-cloud links (AWS Interconnect - multicloud, Google Cross-Cloud Interconnect) or colocation circuits |

Check current Region and provider pairs before designing around a managed cross-cloud link.

## Workflow

1. **Settle addressing.** With overlap, choose a private endpoint, or NAT at the edge if both sides must initiate. Renumbering one side is usually cheaper than years of double NAT.
2. **Build redundant tunnels.** Use Google HA VPN with two interfaces, and two AWS VPN connections with two tunnels each. One tunnel to one address does not earn the 99.99% SLA.
3. **Run BGP, not static routes**, so failure withdraws the path. Give each side a unique private ASN, and tunnel addresses from ranges both clouds accept.
4. **Size bandwidth per flow.** A standard AWS VPN tunnel carries up to 1.25 Gbps; large-bandwidth tunnels up to 5 Gbps on Transit Gateway or Cloud WAN. ECMP adds tunnels for many flows but never speeds up one, and a virtual private gateway does not support it.
5. **Set MTU and MSS explicitly.** A Cloud VPN tunnel carries a payload of 1,406 bytes over IPv4. Transit Gateway allows 8,500 bytes between VPCs, but not over VPN.
6. **Forward DNS both ways** with resolver endpoints and conditional rules for each private zone. Allow both TCP and UDP 53 from the peer's *resolver* addresses.
7. **Advertise summaries and filter imports.** Accept only the prefixes you expect.

## Pitfalls

- **Ping works, small queries work, large ones hang**: an MTU black hole. Something blocks ICMP "fragmentation needed". Clamp MSS on the tunnel rather than lowering MTU on every host.
- **Advertising too many prefixes takes the link down.** AWS accepts 100 dynamic routes from a customer gateway on a virtual private gateway and 1,000 on a transit gateway. Growth past the quota can drop the BGP session, not merely the extra routes.
- **Active/active tunnels give asymmetric paths.** Stateful firewalls drop the return half. Prefer one tunnel with AS path prepending or MED, or keep firewalls out of the path.
- **An endpoint service hides the client address.** The provider sees the load balancer's IP, so allowlists by source fail. Use Proxy Protocol.
- **Transit through a peer does not work.** VPC A cannot use B's VPN or gateway endpoints because A is peered with B.
- **Private links are not always encrypted.** AWS Direct Connect and Google Cloud Interconnect circuits are plain unless you turn encryption on. Use MACsec, IPsec over the circuit, or TLS.
- **Egress between clouds is billed on the sending side** even over private links. Model the volume first.

## Verify

- `ping -D -s 1378` (macOS) or `ping -M do -s 1378` (Linux) crosses the tunnel, and a slightly larger one returns an error rather than silence.
- `iperf3 -c "$PEER" -P 8` compared with `-P 1` shows the per-flow ceiling.
- Shut one tunnel during a transfer. Record how long traffic stalls and confirm the route is withdrawn.
- Resolve a private name from each side using the ordinary system resolver, not a pointed `dig`.

## References

- [AWS Site-to-Site VPN quotas](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html)
- [Cloud VPN MTU considerations](https://docs.cloud.google.com/network-connectivity/docs/vpn/concepts/mtu-considerations)
- [AWS Interconnect](https://docs.aws.amazon.com/interconnect/latest/userguide/what-is.html)
- [Share services through PrivateLink](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-share-your-services.html)
