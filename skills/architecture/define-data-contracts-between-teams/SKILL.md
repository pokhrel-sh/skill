---
name: define-data-contracts-between-teams
description: Turn a table, topic or file that another team depends on into a versioned contract with owner, semantics, service levels and CI checks for breaking changes. Use when an upstream change silently broke a dashboard or model, when teams read each other's production tables, when a column changed meaning without changing type, or when nobody knows who consumes a dataset. Not for API behaviour tests between services; see write-consumer-driven-contract-tests.
license: MIT
metadata:
  subcategory: boundaries
  technologies: odcs, datacontract-cli, kafka, schema-registry
  stage: design
  level: senior
  environment: data platform
  tools: datacontract cli, ci
  outputs: contract file, breaking-change gate, consumer register, deprecation policy
  related: write-consumer-driven-contract-tests, evolve-dataset-schemas, build-data-products-and-mesh, validate-data-quality-with-expectations, evolve-protobuf-schemas-safely
  version: '1.0'
  provenance: original
---

# Define data contracts between teams

End state: the producing repository holds a machine-checked contract for each shared dataset, a breaking change fails the producer's own build, and consumers are known by name.

## Workflow

1. **Choose the few datasets that matter.** Start where a break has already cost something. Contracts on every table become paperwork that people bypass.
2. **Publish an interface, not the table.** Expose a view, a topic or an exported model, so that internal columns can still change. A contract on the service's own OLTP table freezes its schema.
3. **Write the contract in the producer's repository.** The Open Data Contract Standard gives a vendor-neutral format:

   ```yaml
   apiVersion: v3.1.0
   kind: DataContract
   id: orders-placed
   version: 1.2.0
   status: active
   schema:
     - name: orders_placed
       description: One row per order, written once payment is authorised
       properties:
         - name: order_id
           logicalType: string
           required: true
           unique: true
         - name: total_minor
           logicalType: integer
           required: true
           description: Gross total in minor units, tax included, refunds excluded
   slaProperties:
     - property: latency
       value: 15
       unit: minutes
   ```

   The two descriptions carry most of the value: what one row is, and exactly what the number includes.
4. **Gate changes in the producer's pipeline** by comparing with the released version:

   ```bash
   datacontract lint contract.yaml
   datacontract breaking released.yaml contract.yaml
   ```

   With datacontract-cli 1.3.1, `breaking` exits 1 for a removed property, a type change, or `required` turned off.
5. **Test the data, not only the file.** `datacontract test contract.yaml --server production` checks the live source. Run it on a schedule as well, because data drifts without commits.
6. **Register consumers** with a contact and purpose, granted through access roles. Query logs reveal the ones who never registered.
7. **Agree how things end.** A breaking change ships as a new major version beside the old one, with a removal date and a fixed overlap, for example two of the slowest consumer's release cycles.

## What automated checks miss

The same tool reports these as informational and exits 0, so they need human review:

- `total_minor` changing from tax included to tax excluded. Same name, same type, wrong revenue everywhere.
- Freshness relaxed from 15 minutes to 600.
- A new enum value, or a filter that now drops test orders.

Add a pull request rule that edits to `description` or `slaProperties` need approval from a registered consumer.

## Pitfalls

- **Contracts written by consumers alone** record hopes. The producer must be paged when it is violated, or nothing changes.
- **Registry compatibility modes misread.** Under `BACKWARD`, the Confluent default, consumers must upgrade before producers. It compares only with the latest version unless the `_TRANSITIVE` form is set, so a consumer replaying old data can still fail.
- **Quality thresholds nobody measured.** A 99.9% completeness promise on data that is 97% today makes the first week all alerts. Measure for a month, then commit.
- **Personal data absent from the contract.** Mark classification per field, or it spreads through downstream copies.

## Verify

- Open a pull request that drops a column. The producer's build fails and names the contract.
- Ask a consumer to compute one figure using only the contract text, and compare with the producer's figure.
- Review last quarter's data incidents: for each, state which contract clause would have caught it.

## References

- [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/)
- [datacontract breaking command](https://cli.datacontract.com/commands/breaking)
- [Confluent: schema evolution and compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html)
