---
name: design-aws-vpc-networking
description: Lay out AWS VPC subnets, routing, NAT, endpoints and security groups for production workloads. Use when planning a new VPC, when subnets run out of IPs, when NAT gateway data charges or ErrorPortAllocation climb, or when private instances cannot reach S3 or ECR. Not for linking VPCs to other networks; see connect-private-networks-across-clouds.
license: MIT
metadata:
  subcategory: aws
  technologies: aws, vpc
  stage: design
  level: senior
  environment: aws
  tools: aws cli, vpc flow logs, reachability analyzer
  outputs: subnet plan, route tables, endpoint list, security group rules
  related: connect-private-networks-across-clouds, design-ip-addressing-and-subnets, configure-cloud-load-balancers, reduce-cloud-costs-systematically
  version: '1.0'
  provenance: original
---

# Design AWS VPC networking

End state: three tiers of subnets per Availability Zone with room to grow, AWS API traffic that avoids NAT where it can, and security groups that name each other instead of CIDR ranges.

## Discover

- List every other network this VPC may ever route to, including acquisitions and VPN partners. A VPC's primary CIDR cannot be changed, and overlapping ranges cannot be peered.
- Count IP consumers rather than servers: each Fargate task, interface endpoint per AZ and, with the AWS CNI, each Kubernetes pod takes an address.

## Workflow

1. **Size subnets from peak plus deployment surge.** AWS reserves 5 addresses in every subnet. Give each Application Load Balancer subnet at least a `/27` with 8 free addresses, or it cannot scale.
2. **Create public, private and isolated tiers in each AZ.** Isolated subnets, for databases, have no default route at all.
3. **Attach the S3 and DynamoDB gateway endpoints on day one.** They have no hourly or data charge, and container image layers come from S3. Each works only through the route tables you associate, so check every private one.
4. **Add interface endpoints by measurement.** Rank NAT traffic by destination in flow logs, then add endpoints for the services at the top. A task in a subnet without internet egress needs `ecr.api`, `ecr.dkr`, S3 and `logs` just to start.
5. **Choose the NAT layout.**

   | Condition | Choice |
   |---|---|
   | Production, stable set of AZs | One zonal NAT gateway per AZ, each private route table pointing at its own |
   | Workloads move between AZs and simpler routing matters | Regional NAT gateway |
   | Development | One zonal NAT gateway, accepting the loss of egress if that AZ fails |

6. **Reference security groups by ID**: the database group allows 5432 from the application group. Leave network ACLs at their default unless you need an explicit deny.

## Pitfalls

- **Regional NAT gateways lag new zones.** Expansion into an AZ can take up to 60 minutes after the first resource appears there. Traffic crosses zones until then.
- **Port exhaustion is per destination.** One NAT address supports 55,000 simultaneous connections to one destination IP, port and protocol. A busy third-party API triggers `ErrorPortAllocation` while total traffic looks low. Add addresses to the gateway or reuse connections.
- **"Connection reset" after a quiet spell** is the 350-second NAT idle timeout, which answers with RST. Set TCP keepalive below it.
- **Gateway endpoints do not extend** across peering, VPN or Transit Gateway. On-premises clients need the S3 interface endpoint.
- **Stateless ACLs drop replies.** Tightening outbound rules without the ephemeral port range looks like a random timeout.
- **Interface endpoints with private DNS capture the name for the whole VPC.** If the endpoint's security group does not admit a subnet on 443, that subnet loses a service it reached through NAT yesterday.

## Verify

- Run Reachability Analyzer from an application interface to the database and to the internet gateway. The database subnet must report no path to the latter.
- From a private host, `dig` an interface endpoint's service name and expect private addresses.
- Watch `ErrorPortAllocation` and `PacketsDropCount` on each NAT gateway under load.
- Do not expect flow logs to show queries to the Amazon DNS server or metadata calls. They are never recorded.

## References

- [NAT gateway basics](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-basics.html)
- [Regional NAT gateways](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateways-regional.html)
- [Gateway endpoints](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html)
- [Flow log limitations](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-limitations.html)
