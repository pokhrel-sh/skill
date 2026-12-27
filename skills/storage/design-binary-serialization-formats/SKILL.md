---
name: design-binary-serialization-formats
description: Specify a custom binary file or wire format with magic bytes, versioning, framing, checksums and safe parsing. Use when creating a file format, save file, index or packet layout, when files written on one platform are unreadable on another, when old readers crash on new files, or when a parser trusts lengths from input. Not for picking an existing format; see choose-data-serialization-formats.
license: MIT
metadata:
  subcategory: formats
  technologies: binary formats, c, rust, protobuf
  stage: design
  level: senior
  environment: any
  tools: hexdump, libfuzzer
  outputs: format specification, golden files, bounded parser, compatibility tests
  related: choose-data-serialization-formats, evolve-protobuf-schemas-safely, fuzz-test-parsers-and-apis, build-document-based-app-persistence, write-crash-consistent-files
  version: '1.0'
  provenance: original
---

# Design a binary serialization format

End state: a written specification precise enough for a second implementation, a parser that cannot be made to read or allocate out of bounds, and rules for readers and writers of different ages.

## Workflow

1. **Justify the custom format first.** Use Protocol Buffers, CBOR, FlatBuffers, SQLite or Parquet unless you need a specific layout, such as memory mapping, in-place update or hardware compatibility. The specification and tooling cost lasts as long as the files do.
2. **Design the header.** Copy PNG's idea: a non-ASCII first byte, a readable tag, then `\r\n\x1a\n`, so that text-mode transfers and truncation show up in the first eight bytes. Follow it with a major version, minor version, header length and flags.
3. **Fix the primitives in the document**: little-endian, exact widths, two's complement, UTF-8 with a byte length, IEEE 754, UTC with a stated epoch and unit. Never write a compiler's struct layout; padding and enum width change with compiler and target.
4. **Divide the body into typed, length-prefixed sections.** A reader can skip what it does not know. Reserve one type bit for "critical": an old reader ignores unknown optional sections and must refuse unknown critical ones.
5. **Define change rules**: a minor version adds optional sections or fields at the end, a major version breaks readers. State whether an editor must preserve unknown sections when rewriting.
6. **Place checksums so they are useful.** Give the header and every section or block its own CRC-32C, covering the type and length as well as the payload. One checksum for the whole file makes partial recovery impossible and prevents random access.
7. **Choose index placement by writer.** Streaming writers put the index in a footer with a fixed-size trailer (offset, length, magic) and read from the end. In-place writers keep it in the header and need a journal or two alternating header slots.

## Decisions

| Choice | Take the first when | Take the second when |
|---|---|---|
| Varint or fixed width | Values are mostly small and read in order | Random access, SIMD or memory mapping |
| Aligned or packed | Sections will be mapped and cast; align to 8 bytes, or 64 for vector data | Size on the wire dominates |
| Offsets or nesting | Lazy access to large parts | Small messages read completely |

## Pitfalls

- **`offset + length > size` overflows.** Test `length > size - offset` after checking `offset <= size`, in an unsigned type wide enough for the file.
- **Allocating from a declared count.** A 20-byte file can claim four billion entries. Bound the count by the remaining bytes divided by the minimum entry size.
- **Unbounded nesting** exhausts the stack in recursive parsers. State a maximum depth in the specification.
- **Treating CRC as security.** It detects accidents only. For tampering, add a MAC or a signature and verify it before parsing further.
- **Hashing or signing encodings that are not canonical.** Map order, varint padding and NaN bits can differ for equal data. Sign the stored bytes, or define one deterministic encoding.
- **Reserved fields that nobody checks.** Writers must set zero and readers must reject anything else, or old files will hold garbage when you finally use the field.

## Verify

- Check in golden files from each released writer. Every reader version opens those it promises to and refuses the others with a version message.
- Fuzz the parser with address and undefined-behaviour sanitizers, seeded with the golden files, and keep crashing inputs as tests.
- Truncate a valid file at each byte offset: every case returns an error, none crashes or reports success.
- Have a colleague write a minimal reader in another language from the document alone. Each question they ask is a hole in it.

## References

- [PNG signature and chunk layout](https://www.w3.org/TR/png-3/#5PNG-file-signature)
- [Protocol Buffers encoding](https://protobuf.dev/programming-guides/encoding/)
- [RFC 8949: CBOR deterministic encoding](https://www.rfc-editor.org/rfc/rfc8949#name-deterministically-encoded-c)
