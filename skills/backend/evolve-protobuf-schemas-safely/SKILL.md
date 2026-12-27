---
name: evolve-protobuf-schemas-safely
description: Change .proto files without corrupting stored data or breaking peers on older builds, and enforce it with buf breaking. Use when renumbering, renaming, retyping or deleting protobuf fields, moving a field into a oneof, seeing garbage or missing values after a deploy, or adding fields that JSON-transcoding clients reject. Not for deadlines, retries or status codes; see design-grpc-services-and-deadlines.
license: MIT
metadata:
  subcategory: apis
  technologies: protobuf, buf, grpc
  stage: maintain
  level: mid
  environment: backend service, ci
  tools: buf, protoc
  outputs: compatible schema change, ci breaking check, rollout order
  related: design-grpc-services-and-deadlines, evolve-dataset-schemas, choose-data-serialization-formats, prevent-breaking-changes-in-public-apis, define-data-contracts-between-teams
  version: '1.0'
  provenance: original
---

# Evolve Protobuf schemas safely

End state: every reader and writer version that can coexist, including messages already in queues and databases, decodes the other's bytes to the same meaning.

## Discover

- Find where bytes outlive a deploy: Kafka topics, blob columns, caches, `google.protobuf.Any`. Those readers can be years apart.
- Find every JSON use: gRPC-Gateway, Connect, transcoding proxies, logs re-parsed later. JSON depends on names; binary depends on numbers.

## Workflow

1. **Pick the buf category by what must survive.** `WIRE` covers binary only. `WIRE_JSON` also covers JSON names and is the floor for transcoded APIs. `FILE`, the default, additionally protects generated source.

   ```yaml
   version: v2
   breaking:
     use:
       - WIRE_JSON
   ```

2. **Run it against what is deployed**, for example a release tag, rather than only the branch you forked from:

   ```bash
   buf breaking --against ".git#tag=$LAST_RELEASED_TAG"
   ```

3. **Delete by reserving both** the number and the name: `reserved 7; reserved "legacy_total";`. The name matters because JSON and text format would accept a reused one.
4. **Change a type by adding a new field.** Write both, backfill, switch readers, stop writing the old one, reserve it.
5. **Give each enum a zero value named `..._UNSPECIFIED`** and treat it as "sender did not say". Old senders and unset fields both arrive as zero.
6. **Mark scalars `optional`** wherever "absent" differs from 0 or "". Retrofitting presence is wire-safe, but old writers still omit zeros, so absence stays ambiguous until they are gone.
7. **Order the rollout**: readers first, then writers.

## Which edits are safe on the wire

| Edit | Result |
|---|---|
| `int32` to `int64` | Compatible, but an old reader truncates values above 32 bits |
| `int32` to `sint32` | Corrupt: ZigZag encoding differs |
| `string` to `bytes` | Compatible if the content is valid UTF-8 |
| Singular to `repeated` | Works for strings and messages, wrong for numbers because repeated numerics are packed |
| One field into a **new** `oneof` | Safe |
| Any field into an **existing** `oneof` | Unsafe: another member can clear it |
| Rename a field | Fine in binary, breaks JSON |

## Pitfalls

- **Adding a field breaks JSON clients.** Binary parsers preserve unknown fields, while ProtoJSON parsers reject them by default. Enable ignore-unknown on consumers before the producer adds anything.
- **Moving a message to another package** changes the `Any` type URL and, for services, the HTTP/2 path `/package.Service/Method`. Old clients get `UNIMPLEMENTED` although no field moved.
- **Rebuilding a message field by field in a proxy** drops unknown fields. Mutate the parsed message instead.
- **Closed proto2 enums**: an unrecognised value lands in unknown fields and the accessor returns the default, so it looks unset rather than new.
- **Serialized bytes as a cache key or signature input.** Encoding is not canonical across languages or versions.

## Verify

- Keep golden binary messages from each released version. New code parses all, and the oldest supported build parses messages from the new one with expected values.
- Round-trip through an old binary: fields it does not know survive.
- Introduce a deliberate field renumber in a pull request. CI fails.
- Query for non-zero use of the old field in stored data before reserving it.

## References

- [Updating a message type](https://protobuf.dev/programming-guides/proto3/#updating)
- [Protobuf best practices](https://protobuf.dev/best-practices/dos-donts/)
- [ProtoJSON format](https://protobuf.dev/programming-guides/json/)
- [Buf breaking change rules](https://buf.build/docs/breaking/rules/)
