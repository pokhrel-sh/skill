---
name: design-azure-landing-zones-and-networking
description: Plan Azure management groups, subscriptions, Azure Policy, hub-and-spoke or Virtual WAN networks, private endpoints and egress. Use when starting on Azure at scale, when new VMs have no internet access, when private endpoint names resolve to public IPs, when spokes cannot reach each other, or when policy does not fix existing resources.
license: MIT
metadata:
  subcategory: azure
  technologies: azure, azure policy, azure virtual network
  stage: design
  level: staff
  environment: azure tenant
  tools: azure cli, bicep, terraform
  outputs: management group tree, policy assignments, hub network, private dns design
  related: design-azure-entra-identity-and-rbac, connect-private-networks-across-clouds, structure-aws-multi-account-organizations, design-ip-addressing-and-subnets
  version: '1.0'
  provenance: original
---

# Design Azure landing zones and networking

End state: teams receive a subscription that is already connected, governed and logging, and nothing in it depends on implicit internet egress.

## Workflow

1. **Start from Microsoft's landing zone accelerator** (Bicep or Terraform) and delete what you do not need. Writing the policy set from nothing takes months and misses the diagnostics policies.
2. **Keep the management group tree shallow.** Six levels are allowed below root; use about three: Platform (connectivity, identity, management) and Landing Zones split into Corp (private) and Online (internet-facing), plus Sandbox and Decommissioned. Environment is a subscription, not a management group.
3. **Assign policy at the management group.** Begin new rules with `audit`, read the compliance results, then move to `deny`. `modify` and `append` run before `deny`, so a resource can be corrected instead of rejected.
4. **Choose the hub.**

   | Condition | Topology |
   |---|---|
   | One or two regions, custom routing or appliances | Hub virtual network with Azure Firewall |
   | Many regions and branches, transit wanted without managing routes | Virtual WAN |

5. **Reserve hub subnets at full size**: `AzureFirewallSubnet` at `/26`, `GatewaySubnet` at `/27` or larger, and `/28` for each Private Resolver endpoint. The first two names are mandatory, and resizing later means redeployment.
6. **Declare egress.** New virtual networks created with API versions after 31 March 2026 have private subnets by default, so a VM has no internet path without a NAT gateway, firewall route or public IP. Older networks keep the implicit address; set `defaultOutboundAccess` to false there too.
7. **Centralise private DNS.** Keep all `privatelink.*` zones in the connectivity subscription, link them to the hub resolver's network, and let a `deployIfNotExists` policy register each new private endpoint.

## Pitfalls

- **Peering is not transitive.** Spoke A reaches spoke B only through a firewall or router in the hub, with a user-defined route on both sides. One missing route gives asymmetric traffic, which the firewall drops as an invalid session.
- **`deployIfNotExists` leaves existing resources alone.** They show as non-compliant until you create a remediation task, and the assignment's managed identity needs the right roles.
- **A private endpoint without its DNS record looks healthy.** Clients resolve the public address and are refused by the service firewall, so the error is a 403, not a timeout.
- **A spoke's own copy of a `privatelink` zone hides the central one.** Every name absent from the copy returns NXDOMAIN.
- **Route tables and NSGs ignore private endpoints** unless network policies are enabled on that subnet. Traffic can bypass the firewall unnoticed.
- **Changing a peered network's address space needs a peering sync.** Until then the new range is unreachable from the other side.
- **Explicit egress does not remove an existing default outbound IP.** The subnet must be private and the VM stopped and deallocated.

## Verify

- From a spoke VM, `nslookup $ACCOUNT.blob.core.windows.net` returns a private address, and the same from on-premises.
- Deploy a non-compliant resource, such as a storage account with public access. Policy rejects it and names the assignment.
- `az network nic show-effective-route-table` on a spoke NIC shows `0.0.0.0/0` pointing at the firewall.
- Vend a test subscription end to end. It has peering, budgets, logs and policy with no manual step.

## References

- [Azure landing zones](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ready/landing-zone/)
- [Default outbound access retirement](https://learn.microsoft.com/en-us/azure/virtual-network/ip-services/default-outbound-access)
- [Private endpoint DNS zone values](https://learn.microsoft.com/en-us/azure/private-link/private-endpoint-dns)
- [deployIfNotExists effect](https://learn.microsoft.com/en-us/azure/governance/policy/concepts/effect-deploy-if-not-exists)
