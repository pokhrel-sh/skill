---
name: parse-hl7-v2-messages
description: Receive, parse and acknowledge HL7 v2 messages such as ADT, ORM and ORU over MLLP without losing or duplicating clinical events. Use when a hospital interface queue is stuck, the sender keeps resending, fields are off by one, results show the wrong patient after a merge, or accents and ampersands come out garbled. Not for REST-based exchange; see exchange-health-data-with-fhir.
license: MIT
metadata:
  subcategory: healthcare
  technologies: hl7 v2, mllp, tcp
  stage: implement
  level: mid
  environment: healthcare integration
  tools: interface engine, wireshark
  outputs: mllp listener, parser, ack policy, message archive
  related: exchange-health-data-with-fhir, build-idempotent-message-consumers, engineer-for-hipaa-safeguards, fuzz-test-parsers-and-apis, handle-dead-letter-queues-and-replay
  version: '1.0'
  provenance: original
---

# Parse HL7 v2 messages

End state: each message is archived raw, acknowledged only once durable, applied once, and tolerant of the site's local variations.

## Workflow

1. **Get the site's interface specification and 100 or more real sample messages** (de-identified). HL7 v2 sites differ in optional fields, local codes and `Z` segments, and the samples are more truthful than the document.
2. **Frame MLLP by bytes:** `0x0B`, message, `0x1C 0x0D`. A TCP read may hold half a message or three, so buffer until the end block. Set an idle timeout that tolerates quiet nights.
3. **Read delimiters from MSH**, not from constants. The character after `MSH` is the field separator, then MSH-2 gives component, repetition, escape and subcomponent characters, normally `^~\&`.
4. **Split segments on carriage return (`0x0D`) only.** Test files edited on a laptop contain line feeds, and accepting only those is why code passes tests and fails live.
5. **Archive, then acknowledge.** Write the raw bytes to durable storage, then answer with `MSA|AA|` plus the sender's MSH-10 control ID. Process asynchronously from the archive.
6. **Deduplicate** on sending application, sending facility and MSH-10 together. Control IDs are unique only per sender, and some reset them.
7. **Apply in order per patient.** An A08 update processed before its A01 admission is a classic parallel-consumer bug.

## Acknowledgement rules

| Reply | Sender's usual reaction | Use for |
|---|---|---|
| `AA` | Sends the next message | Stored safely, even when a later mapping step fails |
| `AE` | Resends or halts the queue | Transient failure you want retried |
| `AR` | Depends on the site | Wrong version, type or processing ID |

Returning `AE` for one malformed message blocks every message behind it on that connection. Store it, reply `AA`, and route it to an error queue that a person watches. Agree this with the sending team in writing. If MSH-15 or MSH-16 are populated, the sender expects enhanced mode, with commit codes `CA`, `CE` and `CR`.

## Pitfalls

- **MSH is off by one.** MSH-1 is the separator itself, so after splitting on `|`, index 1 holds MSH-2. All other segments line up normally.
- **Empty is not null.** An empty field means "no information, leave as is"; a field with `""` means "delete the stored value". Merging the two either wipes allergies or keeps removed ones.
- Unescape after splitting, never before: `\F\` `\S\` `\T\` `\R\` `\E\` stand for the delimiters. A company called `Smith \T\ Jones` breaks a parser that reverses the order.
- Character encoding is declared in MSH-18 and often wrong. Record it, and test with accented names.
- OBX-11 separates preliminary (`P`), final (`F`) and corrected (`C`) results. Appending every OBX shows a superseded value beside its correction.
- A40 merges two patient identifiers. Ignoring it splits one person's history. Applying it without a log is hard to undo.
- Timestamps frequently lack an offset. They are in the sending facility's local time, including the repeated hour in autumn.

## Verify

- Feed the listener one byte at a time, and also three messages in one write; both give correct counts.
- Kill the process after the archive write but before the ACK. The resend is recognised and applied once.
- Round-trip a message containing every escape sequence and compare bytes.
- Reconcile daily message counts by type with the sending system.
- Alert when no message arrives from a normally busy feed for a set interval, since a dead interface makes no noise.

## References

- [HL7 v2 MSH segment, HL7 Europe browsable edition](https://www.hl7.eu/refactored/segMSH.html)
- [HL7 v2 segment index](https://www.hl7.eu/refactored/seg.html)
