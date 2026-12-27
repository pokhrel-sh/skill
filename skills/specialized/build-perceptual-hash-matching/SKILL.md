---
name: build-perceptual-hash-matching
description: Match altered copies of images or video with perceptual hashes such as PDQ, tuned Hamming thresholds and fast near-neighbour lookup. Use when cryptographic hashes miss resized or recompressed copies, unrelated images collide, a hash lookup scans the entire list, or a known-content blocklist is required. Not for deciding policy on matches; see build-content-moderation-pipeline.
license: MIT
metadata:
  subcategory: trust
  technologies: pdq, phash, python, faiss
  stage: implement
  level: senior
  environment: backend service
  tools: pdq, faiss
  outputs: hash service, index, threshold report, match review flow
  related: build-content-moderation-pipeline, detect-spam-and-abuse, operate-vector-databases, optimize-web-images-and-fonts
  version: '1.0'
  provenance: original
---

# Build perceptual hash matching

End state: re-encoded and resized copies are found in milliseconds at a measured false-match rate, and a match alone never triggers an irreversible action.

## Decisions

| Problem | Technique |
|---|---|
| Byte-identical files | SHA-256; always check this first |
| Recompressed, resized, slightly recoloured image | PDQ, a 256-bit DCT hash |
| Heavy crop, collage, screenshot with borders | Learned copy-detection embedding, or hashes of regions |
| Video | Hash frames at a fixed rate and require an aligned run of matches |
| Same subject, different photo | Not hashing; use semantic embeddings |

## Workflow

1. **Normalise before hashing**: apply EXIF orientation, convert to sRGB, flatten transparency on a fixed background, trim uniform borders. Two services that decode differently disagree on hashes.
2. **Compute PDQ with its quality score** and drop hashes with quality 49 or less. Flat images such as solid colours, blank scans and simple gradients otherwise match one another.
3. **Begin with a distance of 31 or less out of 256**, the starting point the PDQ maintainers recommend, then tune on your own data.
4. **Index for the threshold.** By the pigeonhole principle, split 256 bits into 16 words of 16. A pair within distance 31 has at least one word differing by at most 1 bit. Probe 17 values in each of 16 tables, then verify candidates with a full XOR and popcount. FAISS provides this as `IndexBinaryMultiHash`.

   ```python
   def words(h: int) -> list[int]:
       return [(h >> (16 * i)) & 0xFFFF for i in range(16)]

   def probes(w: int) -> list[int]:
       return [w] + [w ^ (1 << b) for b in range(16)]

   def distance(a: int, b: int) -> int:
       return (a ^ b).bit_count()
   ```

5. **Hash the variants of the query**: PDQ can derive the eight rotations and mirror images cheaply. Hash variants on one side only; storing all eight multiplies false matches as well as storage.
6. **Store provenance** with each listed hash: source, category, date and reviewer. You will need to withdraw bad entries and reverse decisions that relied on them.
7. **Send matches to a policy decision**, with the distance attached.

## Pitfalls

- **Text-heavy images collide.** Screenshots, memes on the same template and documents share a coarse layout while saying different things. Require OCR agreement or review for them.
- Two implementations of one algorithm can differ by several bits. Compute list and query hashes with the same library version, and rehash the originals on upgrade.
- A 64-bit hash at distance 10 looks strict, but over 10 million entries it yields frequent chance matches. Expected false matches scale with list size, so revise the threshold as the list grows.
- Perceptual hashes are not secret or tamper-proof. Published work shows both evasion and deliberate collision, so do not automatically punish an account over one match.
- A hash may still be personal data, and thumbnails can be approximately reconstructed from some hash types. Restrict access to the list.
- Lists of child-abuse hashes come from vetted programmes with their own handling terms. Never assemble one yourself.

## Verify

- Generate transforms of 1,000 of your own images (quality 30, half size, 5 percent crop, watermark, mirrored) and plot recall against distance for each.
- Compare 1 million random unrelated pairs and report the distance distribution's lower tail.
- The indexed search returns exactly the brute-force result on a 100,000-hash sample.
- Withdraw a hash; later uploads pass, and earlier decisions based on it are listed for reversal.

## References

- [PDQ reference implementation and guidance](https://github.com/facebook/ThreatExchange/tree/main/pdq)
- [FAISS binary indexes](https://github.com/facebookresearch/faiss/wiki/Binary-indexes)
- [Norouzi et al., fast exact search in Hamming space](https://arxiv.org/abs/1307.2982)
