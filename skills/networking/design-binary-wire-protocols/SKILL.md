---
name: design-binary-wire-protocols
description: Specify a binary protocol between programs over a socket, covering framing, length limits, versioning, extension rules, error handling and test vectors. Use when defining messages for TCP, serial or custom transports, when a parser breaks on partial reads, when old and new versions must talk, or when deciding between a custom format and Protobuf. Not for data stored in files; see design-binary-serialization-formats.
license: MIT
metadata:
  subcategory: realtime
  technologies: tcp, udp, protobuf
  stage: design
  level: senior
  environment: any
  tools: wireshark, fuzzer, hexdump
  outputs: written protocol specification, test vectors, dissector, conformance tests
  related: design-binary-serialization-formats, evolve-protobuf-schemas-safely, design-reliable-protocols-over-udp, fuzz-test-parsers-and-apis, build-robust-uart-protocols
  version: '1.0'
  provenance: original
---

# Design binary wire protocols

End state: two teams could implement the protocol from the document alone, interoperate, and later extend it without a coordinated upgrade.

## Decisions

- **Custom or existing?** Use length-prefixed Protobuf, FlatBuffers or CBOR unless you have a fixed hardware layout, a budget of a few bytes, or a parser that must not allocate. A custom envelope around a standard payload gives most of the benefit.
- **Framing:** a length prefix by default. Delimiters need escaping. A sync word plus CRC is required on serial links, where bytes vanish and the receiver must find the next frame; TCP needs neither.
- **Fixed or variable integers:** varints save space for small numbers, but cost a branch per byte and allow several encodings of one value. Prefer fixed widths in headers.

## Workflow

1. **Write the header as a table** with offset, size, type and meaning. An example of twelve bytes:

   ```text
   offset size field
   0      2    magic          0x5A 0x31
   2      1    version        major version of the framing
   3      1    flags          bit 0: compressed; other bits: send 0, reject if set
   4      2    message type
   6      2    request id     echoed in the reply
   8      4    payload length bytes after this header, at most 1048576
   ```

   State the byte order once (big-endian by convention, little-endian if every target is), and align fields naturally.
2. **Limit the length before allocating.** Check against the maximum for that message type and in the current state; before authentication, a few kilobytes suffice.
3. **Define the extension rule for each part.** For every unknown type, flag and field, say whether the receiver ignores it, rejects the message, or closes. A useful scheme reserves one range of type numbers as "ignorable" and treats the rest as critical.
4. **Negotiate once at connect.** Each side sends its supported version range and feature list; the result is the highest common version. Put optional behaviour in features, not in versions.
5. **Draw the state machine**: which messages are legal in which state, who may speak first, and what each timeout is. Most security faults are valid messages in the wrong state.
6. **Specify errors**: a code for programs, text for logs, and whether the connection survives. After a framing error it cannot, because the receiver has lost its position.
7. **Publish test vectors**: hex dumps with decoded meaning, including the largest, the empty and several invalid messages. They settle disputes that prose cannot.
8. **Write a Wireshark dissector** (Lua is sufficient) alongside the first implementation. It pays for itself in the first interoperability problem.

## Pitfalls

- **One `recv` is not one message.** TCP may deliver half a header or three messages together. Loopback testing hides this, because small writes usually arrive whole.
- **`struct` overlays.** Casting a buffer to a C struct depends on padding, alignment and endianness, and is undefined behaviour in C and C++ when misaligned. Read fields explicitly.
- **Integer overflow in `offset + length`.** Compare `length > remaining` instead.
- **Reserved bits that receivers ignore can never be used safely.** Old senders may already be transmitting garbage in them. Require zero and *enforce* it. Conversely, exercise the ignorable range now by sending random unknown values occasionally (greasing, RFC 8701), or implementations will ossify.
- **Small writes with Nagle and delayed ACK** add about 40 ms. Write header and body in one call (`writev`), and set `TCP_NODELAY` for request and response traffic.
- **No heartbeat in the design** means that half-open connections are discovered only on the next write. Add ping with a deadline.
- **Compression bombs.** Limit the decompressed size as well as the wire size.
- **Compressing secrets with attacker-controlled data** in one context leaks the secret through length.

## Verify

- Feed every test vector to the parser one byte at a time, then all vectors concatenated in one buffer. The results are identical.
- Fuzz the parser with memory sanitizers for hours, starting from the vectors as the corpus.
- Run old client with new server and the reverse in CI, for every version you support.
- Have someone else write a small client from the document alone. Each question they ask is a gap in the specification.
- Send a header that claims the maximum length and then stop. The connection times out, and memory use stays bounded with 10,000 such clients.

## References

- [RFC 9170: Long-term viability of protocol extension mechanisms](https://www.rfc-editor.org/rfc/rfc9170.html)
- [RFC 8701: GREASE](https://www.rfc-editor.org/rfc/rfc8701.html)
- [Protocol Buffers encoding](https://protobuf.dev/programming-guides/encoding/)
- [Wireshark Lua dissectors](https://www.wireshark.org/docs/wsdg_html_chunked/wsluarm.html)
