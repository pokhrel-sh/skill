---
name: choose-cryptographic-primitives
description: Select ciphers, hashes, password hashing, MACs, signatures and key exchange with safe parameters, and spot misuse in existing code. Use when code calls Cipher.getInstance("AES"), uses MD5, SHA-256 for passwords, a static IV or Math.random for tokens, when choosing between AES-GCM and ChaCha20, or when asked about post-quantum readiness. Not for key storage and wrapping; see implement-envelope-encryption.
license: MIT
metadata:
  subcategory: crypto
  technologies: libsodium, openssl, tink
  stage: design
  level: senior
  environment: any
  tools: none
  outputs: primitive selection record, parameter set, misuse findings
  related: implement-envelope-encryption, rotate-cryptographic-keys, harden-authentication-against-abuse, configure-mutual-tls
  version: '1.0'
  provenance: original
---

# Choose cryptographic primitives

End state: each use is mapped to one high-level construction with recorded parameters, its limits are known, and stored data names the algorithm so it can be changed later.

## Workflow

1. **State the property needed**: secrecy, integrity, authenticity to third parties, slow guessing, or unpredictability. "Encrypt it" often means integrity, and sometimes means access control.
2. **Prefer a protocol to a primitive.** TLS 1.3 for transport, age or a vetted format for files, a KMS or Tink/libsodium for application data.
3. **Select from the table**, using a library function that takes a key, message and associated data, not a block-mode builder.
4. **Record limits and parameters** next to the code, and store a version or algorithm byte with each ciphertext or hash.
5. **Check for a compliance constraint** first. FIPS 140 validation restricts you to approved algorithms in validated modules, which excludes XChaCha20-Poly1305 and Argon2.

## Decisions

| Need | Choose | Limit or parameter that matters |
|---|---|---|
| Encrypt data | AES-256-GCM | 96-bit nonce; with random nonces stop at 2^32 messages per key |
| Encrypt, many messages or uncoordinated writers | XChaCha20-Poly1305 or AES-GCM-SIV | 192-bit random nonce, or tolerance of accidental reuse |
| Store passwords | Argon2id | From 19 MiB, 2 iterations, 1 lane; tune up |
| Store passwords under FIPS | PBKDF2-HMAC-SHA256 | 600,000 iterations |
| Store random API tokens | SHA-256 | Only because the token has 128+ random bits |
| Verify between parties sharing a key | HMAC-SHA-256 | Constant-time comparison |
| Verify by the public | Ed25519, or ECDSA P-256 for compatibility | Never sign attacker-chosen ambiguous encodings |
| Derive keys from a strong secret | HKDF with a distinct `info` per purpose | Not for passwords |
| TLS key exchange | X25519MLKEM768 hybrid with X25519 fallback | Larger ClientHello can break old middleboxes |

Post-quantum priority: data recorded today and still sensitive in ten years needs hybrid key exchange first. Signatures can wait for the ecosystem, except for long-lived firmware roots.

## Pitfalls

- **Java's `Cipher.getInstance("AES")` means ECB with PKCS#5 padding** on the default provider. Equal blocks give equal ciphertext.
- **One repeated GCM nonce under the same key** reveals the XOR of both plaintexts and lets an attacker forge messages. Counters restored from a snapshot or a VM clone repeat them.
- **Node's `createDecipheriv` with GCM** needs `authTagLength: 16`; without it, truncated tags may be accepted, depending on version.
- **Bcrypt stops at 72 bytes** in most implementations and may stop at a NUL, so long passphrases share hashes. Pre-hashing needs an HMAC with a pepper and base64, not raw SHA-512.
- **GCM is not key-committing**: one ciphertext can decrypt validly under two keys. That matters when recipients choose among keys; use a committing suite there.
- **Streaming decryption that releases plaintext before checking the tag** discards the guarantee.
- **JWT libraries** that read `alg` from the token must be pinned to the expected algorithm.

## Verify

- Run Wycheproof or the library's published vectors through your wrapper, not only through the library.
- Flip one bit in nonce, ciphertext, tag and associated data; each must fail with the same generic error.
- Benchmark the password hash on production hardware at peak concurrency and record time and memory.
- Search the code for `MD5`, `SHA1`, `ECB`, `Math.random`, `rand()`, and constant byte arrays named `iv` or `salt`.

## References

- [OWASP password storage cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [NIST SP 800-38D: GCM](https://csrc.nist.gov/pubs/sp/800/38/d/final)
- [Tink: choose a primitive](https://developers.google.com/tink/choose-primitive)
- [FIPS 203: ML-KEM](https://csrc.nist.gov/pubs/fips/203/final)
