---
name: choose-data-serialization-formats
description: Pick Parquet, ORC, Avro, Protobuf, JSON, CSV or Arrow per hop of a data pipeline and set the options that prevent type loss and slow reads. Use when CSV or JSON files are slow or lose types, on "Unknown magic byte!" from a Kafka deserializer, when timestamps shift by hours between engines, or when large integers change value. Not for changing an existing schema; see evolve-dataset-schemas.
license: MIT
metadata:
  subcategory: storage
  technologies: parquet, avro, protobuf, arrow, json
  stage: design
  level: mid
  environment: any
  tools: python, pyarrow
  outputs: format per hop, type mapping, round-trip test
  related: evolve-dataset-schemas, evolve-protobuf-schemas-safely, build-lakehouse-with-iceberg-or-delta, process-large-files-in-streams, tune-spark-shuffles-and-memory
  version: '1.0'
  provenance: original
---

# Choose data serialization formats

End state: each hop has a format chosen for its access pattern, and a test shows that values, nulls and types survive the whole path.

## Decisions

| Hop | Default | Because |
|---|---|---|
| Analytical storage | Parquet with zstd | Reads only needed columns and skips row groups by statistics |
| Events in Kafka | Avro or Protobuf with a schema registry | Row-oriented, compact, compatibility is checked before publishing |
| RPC between services | Protobuf | Generated code and field numbers |
| Between processes or languages in memory | Arrow | No parsing. Its file form is not meant as an archive format |
| Third parties and people | CSV or JSON Lines, with a schema document | Everyone can open it |
| Append-heavy raw landing | JSON Lines or Avro | Parquet cannot be appended to, and small batches make bad Parquet files |

Keep ORC if the platform already uses it. Converting a working ORC estate to Parquet rarely repays the effort.

## Workflow

1. For each hop write down writer, readers, whether whole rows or few columns are read, and the batch size.
2. Choose from the table, then fix the type mapping for the four risky types: decimals, timestamps, 64-bit integers and nested or optional fields.
3. Set file size to roughly 128-512 MB for analytics, and sort by the main filter column before writing. Statistics on unsorted data skip nothing.
4. Inspect a real file rather than trusting the writer:

   ```python
   import pyarrow.parquet as pq

   f = pq.ParquetFile("part-0.parquet")
   print(f.schema)
   print(f.metadata.num_row_groups, f.metadata.row_group(0).num_rows)
   col = f.metadata.row_group(0).column(0)
   print(col.compression, col.encodings, col.statistics)
   ```

5. Run the round-trip test below through every engine involved.

## Pitfalls

- **"Unknown magic byte!"** means the record was not written by a registry-aware serializer. Those prepend a zero byte and a four-byte schema ID. Plain Avro, JSON or console-producer data in the topic triggers it. Reading such data with a plain Avro decoder fails in the opposite way.
- **JSON numbers above 2^53 lose precision** in JavaScript and any reader that uses doubles. Send 64-bit IDs as strings.
- **CSV cannot distinguish an empty string from NULL**, and inferred types turn postal code `01234` into 1234. Never infer: supply the schema.
- **Gzip-compressed CSV or JSON cannot be split.** One 20 GB file is one task. Write many files of moderate size.
- **Parquet timestamps have two meanings.** `isAdjustedToUTC=true` is an instant, `false` is local wall time. Engines that ignore the flag shift values by the session offset. Old INT96 timestamps have no flag at all.
- **Tiny row groups** cancel the format's benefits. Streaming writers that flush every few seconds produce Parquet that is slower than JSON.
- **Float for money** survives serialization perfectly and is still wrong after summing. Use decimal with an explicit scale.

## Verify

- Round-trip a fixture containing NULL, empty string, `2^53 + 1`, a maximum-scale decimal, a timestamp inside a daylight-saving change, an empty list versus a NULL list, and non-ASCII text. Compare by value *and* type.
- Compare bytes read, not only file size, for one typical query in old and new formats.
- A consumer built with last month's schema still reads today's file.

## References

- [Parquet file format and metadata](https://parquet.apache.org/docs/file-format/)
- [Parquet logical types: timestamps](https://github.com/apache/parquet-format/blob/master/LogicalTypes.md)
- [Avro specification](https://avro.apache.org/docs/1.12.0/specification/)
- [Confluent wire format](https://docs.confluent.io/platform/current/schema-registry/fundamentals/serdes-develop/index.html#wire-format)
