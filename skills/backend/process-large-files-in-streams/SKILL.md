---
name: process-large-files-in-streams
description: Read, transform and write files larger than memory with constant RSS, checkpoints and correct handling of chunk boundaries. Use when an import is OOM-killed, when "field larger than field limit (131072)" or "JavaScript heap out of memory" appears, when a CSV job dies at row 3 million and restarts from zero, or when an export returns a truncated 200. Not for getting files to the server; see implement-resumable-file-uploads.
license: MIT
metadata:
  subcategory: capabilities
  technologies: python, nodejs, postgresql, s3
  stage: implement
  level: mid
  environment: backend service
  tools: psql, time, docker
  outputs: streaming pipeline, checkpoint table, memory measurement
  related: implement-resumable-file-uploads, implement-backpressure, build-reliable-background-jobs, diagnose-unexplained-memory-growth
  version: '1.0'
  provenance: original
---

# Process large files in streams

End state: peak memory is the same for a 1 GB and a 20 GB input, a crash resumes from the last committed point, and partial output is never mistaken for complete output.

## Workflow

1. **Check that the format can stream.** CSV, NDJSON and gzip can. A single large JSON array needs an incremental parser (`ijson`, `stream-json`). ZIP keeps its directory at the end, so it needs a seekable source. XLSX needs a reader's streaming mode (`load_workbook(read_only=True)`).
2. **Find the stage that materialises everything.** The usual suspects are a client-side database cursor, `response.content`, `readFile`, a list comprehension before a bulk insert, and an ORM session that tracks each object.
3. **Connect the stages with backpressure.** In Node use `pipeline` from `node:stream/promises`. Hand-written `on('data')` handlers that ignore a `false` return from `write()` buffer the difference in memory.
4. **Load through a staging table.** Stream into PostgreSQL with `COPY`, then validate and merge in SQL:

   ```python
   with conn.cursor() as cur, cur.copy("COPY staging_orders FROM STDIN (FORMAT csv, HEADER)") as copy:
       while chunk := source.read(1 << 20):
           copy.write(chunk)
   ```

   This is far faster than row inserts, and rejected rows become a query result instead of a log line.
5. **Checkpoint in the same transaction as the batch**: input identity (ETag or checksum), rows done, and a byte offset if the format permits seeking. A checkpoint committed separately will disagree with the data after a crash.
6. **Publish atomically.** Write to a temporary name or key, verify the row count, then rename or complete the upload.

## Decisions

- **Split by bytes or stay sequential?** Parallel byte ranges work for NDJSON: start at the next newline after the offset. CSV with quoted fields may contain newlines, so a range can begin inside a record. Split such files with a real parser, or convert them once to NDJSON or Parquet.
- **Resume inside a gzip file?** It is not seekable. Skip forward by re-reading, or ask the producer for many smaller members.

## Pitfalls

- **Multi-byte characters straddle chunks.** Decoding each chunk separately corrupts data or raises at random offsets. Use an incremental decoder, such as `TextDecoder` with `{stream: true}` or `codecs.getincrementaldecoder`.
- **The first column is "missing".** A UTF-8 byte order mark is glued to its header name; open the file with `utf-8-sig`.
- **Slow consumers lose the socket.** Holding one S3 GET open for hours while the database works ends in a reset. Fetch ranges, and send `If-Match` with the original ETag so that a replaced object causes an error and not a spliced file.
- **Node `readline` drops lines** if you await something between creating the interface and starting `for await`. Create it immediately before the loop.
- **psycopg fetches the entire result on `execute`** unless you use a named (server-side) cursor.
- **Streaming responses cannot change their status.** An error at row 90,000 follows a 200. Destroy the connection so that the client sees a failure, or end the file with a row-count trailer.
- **Decompression bombs.** Enforce a limit on *output* bytes and stop when it is crossed.
- **Raising `csv.field_size_limit`** may hide an unclosed quote that is swallowing the rest of the file. Look at the offending row first.

## Verify

- Measure peak memory at two sizes; the results should be nearly equal.

  ```bash
  /usr/bin/time -v python import.py sample_1gb.csv 2>&1 | grep "Maximum resident"
  docker run --rm --memory 256m "$IMAGE" python import.py sample_10gb.csv
  ```

  On macOS the flag is `-l`.
- Kill the job at several points and resume it. Final row count and an aggregate checksum equal those of an uninterrupted run.
- Include a fixture with emoji, quoted newlines, a byte order mark, an empty last line and a malformed row.

## References

- [Node.js stream pipeline](https://nodejs.org/api/stream.html#streampipelinesource-transforms-destination-options)
- [Node.js readline async iteration caveat](https://nodejs.org/api/readline.html#rlsymbolasynciterator)
- [psycopg COPY support](https://www.psycopg.org/psycopg3/docs/basic/copy.html)
- [PostgreSQL COPY](https://www.postgresql.org/docs/current/sql-copy.html)
