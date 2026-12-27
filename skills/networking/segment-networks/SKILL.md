---
name: segment-networks
description: Divide a flat network into zones with explicit allowed flows, introduced from observed traffic without breaking production. Use when one compromised host could reach everything, when an auditor asks for PCI scope reduction, when mixing IoT, office and server devices, or when moving to default deny. Not for the rule syntax on a host; see write-nftables-firewall-rules.
license: MIT
metadata:
  subcategory: infrastructure
  technologies: vlan, firewall, kubernetes
  stage: design
  level: senior
  environment: any
  tools: flow logs, nmap, nc
  outputs: zone and flow matrix, staged enforcement plan, segmentation test report
  related: write-nftables-firewall-rules, design-zero-trust-service-access, design-ip-addressing-and-subnets, threat-model-with-stride, design-aws-vpc-networking
  version: '1.0'
  provenance: original
---

# Segment networks

End state: a flow matrix defines what may talk to what, everything else is denied and logged, and a test from inside each zone demonstrates it.

## Workflow

1. **Name the assets that matter** (customer data, identity provider, backups, deployment system, hypervisor management), and list what must reach each. Zones exist to protect these, not to mirror the organisation chart.
2. **Observe before designing.** Collect flow records (cloud flow logs, NetFlow or firewall logs) for one complete business cycle, including month end and a backup restore test. Rare jobs are the ones that break.
3. **Draw few zones first.** Five or six usually suffice: user devices, servers by environment, data stores, management, untrusted devices (IoT, printers, guests), and a DMZ. Each extra zone adds rules that somebody must maintain.
4. **Write the matrix** with source zone, destination zone, port, reason, owner and review date. An entry without an owner is removed.
5. **Enforce in stages:** log what *would* be denied, fix or approve each flow, then deny for one zone at a time. Start with management and backups, which offer the largest risk reduction and the fewest legitimate clients.
6. **Control egress.** Default-deny outbound from servers and data stores, with an allowlisting proxy, blocks most command-and-control and exfiltration. Force DNS through your resolver, or it becomes the open channel.
7. **Keep an emergency path**: console or out-of-band access that does not cross the segmentation device.

## Decisions

| Mechanism | Fits | Limit |
|---|---|---|
| VLAN plus firewall between VLANs | Offices, server rooms | Nothing stops hosts within one VLAN |
| Cloud security groups that reference groups | Instances that scale | No deny rules on AWS; also needs egress rules set |
| Kubernetes NetworkPolicy | Pod to pod | Has no effect unless the CNI implements it |
| Host firewall or agent | Lateral movement inside a zone | An administrator on the host can disable it |
| Identity-based access (mTLS, proxy) | Services that move between networks | Every client must take part |

For PCI DSS v4, segmentation is optional, but if you use it to reduce scope it must be penetration tested: at least every 12 months for merchants and every six months for service providers. Confirm scope with your assessor.

## Pitfalls

- **VLANs without filtering are not segmentation.** If the router forwards freely between them, you have only smaller broadcast domains.
- **Shared services join the zones again.** Monitoring, backup, configuration management and hypervisors reach everywhere. Compromise of one crosses every boundary, so place them in the most restricted zone and make connections flow outwards from it.
- **Trunk defaults.** Disable automatic trunk negotiation on access ports, and use an otherwise unused native VLAN, to prevent VLAN hopping.
- **NetworkPolicy selector lists.** `namespaceSelector` and `podSelector` in *one* list item mean AND; as two items they mean OR, which usually opens more than intended.
- **IPv6 left out.** Hosts reach each other over link-local or autoconfigured addresses while only IPv4 is filtered.
- **"Temporary" any-to-any rules** outlive their ticket. Give exceptions an expiry that the firewall or a CI job enforces.
- **Identity traffic is chatty.** Active Directory needs many ports plus a dynamic RPC range. Restrict by destination controller, not by guessing ports.

## Verify

- From a host in every zone, scan the others with authorisation: `nmap -Pn -p- TARGET`. Compare results with the matrix in *both* directions: nothing extra is open, and nothing listed is closed.
- Simulate a compromise. From a user workstation, attempt to reach the backup server, hypervisor and database. All attempts fail and raise an alert.
- Denied-flow logs reach a person, and an unexplained rise is investigated.
- Repeat automatically after each network change.

## Rollback

Keep log-only mode available per zone, so that one command returns a zone to observation. Never respond to a broken flow by disabling enforcement globally.

## References

- [NIST SP 800-207: Zero trust architecture](https://www.nist.gov/publications/zero-trust-architecture)
- [Kubernetes network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [PCI Security Standards document library](https://www.pcisecuritystandards.org/document_library/)
