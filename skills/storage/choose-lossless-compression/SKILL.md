---
name: choose-lossless-compression
description: Pick a lossless codec, level, window and dictionary by benchmarking on your own data against the real bottleneck. Use when debating gzip, zstd, brotli, lz4 or xz, when compression is CPU-bound or saves almost nothing, when small records barely shrink, or when decompression fails with "Frame requires too much memory".
license: MIT
metadata:
  subcategory: formats
  technologies: zstd, gzip, brotli, lz4, xz
  stage: optimize
  level: mid
  environment: any
  tools: zstd, lz4, xz, brotli
  outputs: benchmark table on real samples, codec and level decision, round-trip check
  related: choose-archive-formats, compress-database-storage, reduce-log-storage-volume, compress-images-without-visible-loss, implement-chunk-level-deduplication
  version: '1.0'
  provenance: original
---

# Choose lossless compression

End state: a codec and level justified by numbers from representative files, with decompression memory that every reader can afford.

## Workflow

1. **Name the bottleneck.** Written once and read many times favours high effort at write. A live stream favours a codec faster than the link. If the pipe moves 100 MB/s and the codec 60 MB/s, compression makes the job slower.
2. **Collect samples that match production**: real sizes, real mixture, at least 100 MB in total or a few thousand records. Synthetic or repeated data flatters every codec.
3. **Benchmark a range in memory**, which removes the disk from the measurement:

   ```bash
   zstd -b1 -e19 -i5 "$SAMPLE"
   xz -k -T1 -6 -c "$SAMPLE" | wc -c
   ```

4. **Look for the knee.** Zstandard levels above about 12 often add minutes for a few percent. Choose the highest level before the slope changes, for your data.
5. **Try structure before effort.** Sorting rows, storing columns together, delta-encoding timestamps or dropping redundant fields usually beats any change of level. For tabular data a columnar format such as Parquet is the larger win.
6. **Use a dictionary for small independent records** under a few kilobytes: `zstd --train samples/* -o records.dict`. Every reader then needs that exact file forever, so version it and store it with backups.
7. **Turn on long matching for large repetitive input** such as VM images or concatenated versions: `zstd --long=27`. Anything above 27 needs the same flag, or a raised memory limit, on *decompression*.

## Decisions

| Situation | Start with |
|---|---|
| General files, services, backups | zstd level 3 |
| CPU nearly saturated, latency matters | lz4, or `zstd --fast` |
| Static web assets compressed at build | brotli 11, with gzip kept for old clients |
| Published once, downloaded for years | `zstd -19 --long` or xz, after checking reader memory |
| Unknown or ancient consumers | gzip level 6 |
| JPEG, MP4, ZIP, encrypted data | Store as is; recompressing costs CPU for nothing |

## Pitfalls

- **Compressing after encryption** achieves nothing. Compress first, except where an attacker controls part of the plaintext and can observe the length: that combination leaks secrets (CRIME and BREACH).
- **`gzip FILE` and `xz FILE` delete the input** when they finish; `zstd` keeps it by default. Use `-k` until a test has passed.
- **High `xz` presets need tens of megabytes per decompression stream**, which fails on small containers and devices.
- **Benchmarks through a pipe to a file** measure the disk. So does the first run with a cold cache.
- **Untrusted compressed input** can expand a thousandfold. Cap the output size while decompressing, not after.
- **Byte-identical output is not promised** across library versions or thread modes. Hash the uncompressed content if you compare builds.

## Verify

- Round-trip each candidate: `zstd -t OUT.zst` and then `zstd -dc OUT.zst | cmp - ORIGINAL`. Only then remove the source.
- Decompress on the smallest real consumer with its actual memory limit.
- Compare end-to-end job time and bytes stored before and after, in addition to the codec's own speed.
- Record codec, level, version and dictionary ID with the data, so that someone can still read it in five years.

## References

- [zstd command line documentation](https://github.com/facebook/zstd/blob/dev/programs/README.md)
- [RFC 8878: Zstandard format](https://www.rfc-editor.org/rfc/rfc8878)
- [XZ Utils](https://tukaani.org/xz/)
