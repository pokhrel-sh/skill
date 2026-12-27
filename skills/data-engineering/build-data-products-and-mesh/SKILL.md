---
name: build-data-products-and-mesh
description: Turn shared tables into owned data products with contracts, service levels and versioning, and judge whether a decentralised data mesh fits the organisation. Use when a central data team is the bottleneck, when nobody owns a broken table, when leadership wants a data mesh, or when a published table must change without breaking consumers. Not for the contract format itself; see define-data-contracts-between-teams.
license: MIT
metadata:
  subcategory: governance
  technologies: any
  stage: design
  level: staff
  environment: organisation
  tools: data catalog, dbt
  outputs: fit assessment, product specification, version policy, adoption metrics
  related: define-data-contracts-between-teams, define-ownership-boundaries, implement-data-access-governance, evolve-dataset-schemas, monitor-data-freshness-and-volume
  version: '1.0'
  provenance: original
---

# Build data products and a mesh

End state: the datasets others rely on have an owning team, a promise and a change process. Decentralisation goes only as far as teams can really carry it.

## Decide whether a mesh fits

| Observation | Suggests |
|---|---|
| Fewer than about 5 data-producing domains, or one data team under 10 people | Keep it central. Apply the product rules below to the top tables |
| Requests wait mainly for domain knowledge | Move ownership to domains |
| Requests wait mainly for engineering capacity | Better tooling or more people. A mesh spreads the shortage |
| Domains have no engineers able to be on call for data | Not yet |
| Conflicting definitions between domains | Shared definitions first, or the conflict becomes permanent |

The numbers are starting points. What decides is whether a domain team will accept a page about its data.

## Workflow

1. **Rank tables by number of consuming teams** using query logs. The top 10 are product candidates. Most tables should stay private.
2. **Pilot one product** with a willing producer and a consumer who has a deadline.
3. **Write a one-page specification**: purpose and what it is *not* for, owner and contact, grain, schema, freshness and completeness target, access route, sensitivity, version and support period.
4. **Separate the interface from the internals.** Consumers read a published model or view. Staging tables are not readable by others, which is what allows refactoring.
5. **Version breaking changes.** In dbt:

   ```yaml
   models:
     - name: dim_customers
       access: public
       latest_version: 1
       config:
         contract:
           enforced: true
       columns:
         - name: customer_id
           data_type: bigint
       versions:
         - v: 1
           deprecation_date: 2027-03-31
         - v: 2
   ```

   Run both versions through the support period, publish the usage of v1 by team, and remove it when the usage reaches zero.
6. **Provide the platform before the second domain**: a template with pipeline, tests, monitoring, catalogue entry and access request. If creating a product takes more than a day or two of setup, domains will go around it.
7. **Agree on the few global rules**: identifiers for customer, product and location, time zone, currency, classification, naming. Enforce them in CI rather than in a committee.

## Pitfalls

- **Renaming tables "products"** without on-call, targets and a budget changes nothing.
- **An unpinned `ref('dim_customers')` moves to the new version** the day `latest_version` changes. Consumers in other teams must pin with `v=1`.
- **Source-aligned products only.** Copies of operational tables push all integration to consumers. Someone must own the combined views, such as customer 360, or five teams will build them.
- **One domain's word is another's homonym.** "Order" in logistics may be a shipment. Publish under a qualified name rather than force one definition.
- **Governance without automation** becomes a queue, which is the original problem.
- **Costs move unseen.** Decide who pays for heavy consumer queries before the first invoice dispute.

## Verify

- A new consumer finds, understands and queries a product without contacting the owner. Time it.
- Attempt a breaking change in a pull request. CI refuses it without a new version.
- Report quarterly: targets met, consumers per product, incidents found by the owner versus by consumers, waiting time for a new dataset.
- Products without a reader for 90 days are retired.

## References

- [Data mesh principles and logical architecture](https://martinfowler.com/articles/data-mesh-principles.html)
- [dbt model versions](https://docs.getdbt.com/docs/mesh/govern/model-versions)
- [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/)
