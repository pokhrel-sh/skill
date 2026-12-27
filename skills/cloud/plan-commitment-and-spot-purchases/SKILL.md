---
name: plan-commitment-and-spot-purchases
description: Decide how much cloud usage to cover with savings plans, reservations or committed use discounts and which workloads to run on spot capacity. Use before buying or renewing a commitment, when utilisation is low or coverage unknown, when finance asks for a one or three year deal, or when spot interruptions break jobs.
license: MIT
metadata:
  subcategory: operations
  technologies: aws, gcp, azure, finops
  stage: optimize
  level: senior
  environment: cloud
  tools: billing export, cloud cost console
  outputs: commitment plan, purchase ladder, spot placement policy
  related: reduce-cloud-costs-systematically, tag-and-allocate-cloud-spend, autoscale-compute-with-correct-signals, autoscale-kubernetes-workloads-and-nodes
  version: '1.0'
  provenance: original
---

# Plan commitment and spot purchases

End state: the stable floor of usage is committed in tranches, interruptible work runs on spot, and the rest stays on demand on purpose.

## Workflow

1. **Finish waste removal, rightsizing and planned migrations first.** A commitment outlives the architecture it was sized for.
2. **Find the floor.** From hourly data for 60-90 days, take eligible usage at a low percentile (start at p5-p10), per family or as spend. An average buys commitment that idles every night.
3. **Work out break-even.** A discount `d` pays off when utilisation is above `1 - d`. With a 30% discount, anything under 70% use costs more than on demand. Take current rates from the provider's pricing page.
4. **Choose by how sure you are about the shape.**

   | Confidence | Instrument |
   |---|---|
   | Same family and Region for the full term | Instance-specific plan or resource-based commitment |
   | Spend is stable, shape will change | Compute Savings Plan, compute flexible CUD, Azure savings plan |
   | Managed databases | Database-specific plans or reservations |
   | Guaranteed capacity needed in one zone | Capacity reservation, a separate product from any discount |

5. **Buy in tranches**, for example a quarter of the target every three months. Expiry dates then spread out, and each step corrects the last forecast.
6. **Put spot under work that can restart**: batch, CI runners, stateless replicas above a base. Diversify over many instance types and zones and use the `price-capacity-optimized` allocation strategy on AWS. "Lowest price" picks the pools most likely to be reclaimed.
7. **Handle the interruption notice** and rehearse it.

   | Cloud | Warning |
   |---|---|
   | AWS | 2 minutes |
   | Azure | 30 seconds, through Scheduled Events |
   | Google Cloud | Shutdown period of up to 30 seconds; an optional 120-second notice can be set when the VM is created |

## Exit rules to read first

- AWS: a Savings Plan of up to $100 per hour can be returned within 7 days *and* in the same calendar month. A purchase on the 30th has a day or two.
- Azure: savings plans cannot be cancelled or exchanged. Reservation refunds are capped at 50,000 USD per rolling 12 months. Reservations bought after 1 February 2027 lose exchange rights where a savings plan covers the service, and earlier ones keep one final exchange.
- Google Cloud: commitments cannot be cancelled.

## Pitfalls

- **High utilisation is not success.** It can mean you bought too little. Read coverage and utilisation together.
- **Discounts float to other accounts.** With sharing on, unused commitment covers any account in the organization, so the buying team may not see its saving. Agree on the accounting first.
- **AWS applies reservations before Savings Plans**, then the plan to the highest discount percentage. Overlapping purchases can leave the plan idle.
- **Commitments discourage improvement.** If a planned move to managed services would strand it, choose one year or none.
- **Spot fallback is not automatic.** Without an on-demand base, a regional shortage takes the whole tier down at once.
- **Shutdown periods are best effort.** Checkpoint on a schedule rather than only on notice.

## Verify

- Weekly: utilisation above the break-even point, with an alert when it falls below.
- Simulate the last 90 days with the proposed purchase before approving it, including the month with least use.
- Interrupt a spot node with AWS Fault Injection Service or a manual delete during a job. The job resumes from its checkpoint.
- Set calendar reminders 60 days before each expiry.

## References

- [Returning a Savings Plan](https://docs.aws.amazon.com/savingsplans/latest/userguide/return-sp.html)
- [How Savings Plans apply](https://docs.aws.amazon.com/savingsplans/latest/userguide/sp-applying.html)
- [Azure reservation exchanges and refunds](https://learn.microsoft.com/en-us/azure/cost-management-billing/reservations/exchange-and-refund-azure-reservations)
- [Google Cloud Spot VMs](https://docs.cloud.google.com/compute/docs/instances/spot)
