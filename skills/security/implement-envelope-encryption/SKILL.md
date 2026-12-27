---
name: implement-envelope-encryption
description: Encrypt application data with per-record or per-tenant data keys wrapped by a KMS key, with bound context, versioned ciphertext, caching and crypto-shredding. Use when encrypting columns or files in the app, KMS returns a ValidationException for more than 4096 bytes, KMS throttling or cost climbs, or tenants need separately deletable keys. Not for picking the cipher; see choose-cryptographic-primitives.
license: MIT
metadata:
  subcategory: crypto
  technologies: aws kms, aes-gcm, python
  stage: implement
  level: senior
  environment: backend service, cloud
  tools: aws cli
  outputs: encryption module, ciphertext format, key policy, failure tests
  related: choose-cryptographic-primitives, rotate-cryptographic-keys, pseudonymize-and-tokenize-data, encrypt-and-audit-database-access, manage-cloud-secrets-and-rotation
  version: '1.0'
  provenance: original
---

# Implement envelope encryption

End state: plaintext data keys exist only in process memory, a stolen database is useless without KMS permission, and a ciphertext copied to another row or tenant refuses to decrypt.

## Workflow

1. **Decide who must be stopped.** Disk theft is covered by storage encryption already. Application-layer encryption is for database administrators, SQL injection, leaked backups and replicas; it does not help once the application host is taken.
2. **Create one KMS key per environment and purpose.** Separate `GenerateDataKey` from `Decrypt` in the key policy, so write-only services cannot read.
3. **Set data-key scope** (see Decisions) and generate with an encryption context.
4. **Encrypt locally and bind identity** through associated data:

   ```python
   import os
   from cryptography.hazmat.primitives.ciphers.aead import AESGCM

   def seal(kms, key_id, tenant, table, row_id, column, plaintext: bytes) -> bytes:
       ctx = {"tenant": tenant, "purpose": "pii"}
       dk = kms.generate_data_key(KeyId=key_id, KeySpec="AES_256", EncryptionContext=ctx)
       wrapped, nonce = dk["CiphertextBlob"], os.urandom(12)
       aad = "\x1f".join(["v1", tenant, table, str(row_id), column]).encode()
       body = AESGCM(dk["Plaintext"]).encrypt(nonce, plaintext, aad)
       return b"\x01" + len(wrapped).to_bytes(2, "big") + wrapped + nonce + body
   ```

5. **Store version, wrapped key, nonce and ciphertext together.** The version byte is what lets you change format without a flag day.
6. **Cache unwrapped keys** with three limits: age, message count and bytes. The AWS Encryption SDK offers this along with key-committing suites; prefer it to the sketch above in new code.
7. **Handle search separately.** Keep a keyed HMAC of the normalised value in its own column with its own key for equality lookups.
8. **Backfill in batches**, verifying each by decrypting, and drop the plaintext column last. Old backups and WAL archives keep plaintext until they expire.

## Decisions

| Data-key scope | Suits | Cost |
|---|---|---|
| Per record | Large objects, low read rate | A KMS call per uncached read |
| Per tenant, cached | Many small fields | Watch the 2^32 random-nonce ceiling |
| Per tenant KMS key | Contractual key separation, customer-revocable access | Key fee and quota per tenant |

Crypto-shredding works only at the granularity of the key you can delete. If deletion of one person must be provable, that person needs their own data key, and wrapped copies in backups must become undecryptable too.

## Pitfalls

- **`Encrypt` accepts at most 4,096 bytes** with a symmetric KMS key. Splitting data into chunks is the wrong answer.
- **The encryption context is logged in plaintext in CloudTrail.** Use opaque IDs, never an email address.
- **Low-entropy values under a plain hash index** (SSN, phone) are recoverable by enumeration; the HMAC key is what prevents it, so guard it like the KEK.
- **Scheduling KMS key deletion** takes 7 to 30 days and is then irreversible. Disable first and wait through a full batch cycle.
- **Regional dependency.** A replica in another region cannot decrypt unless the key is multi-Region or data keys are wrapped twice.

## Verify

- Copy a ciphertext between rows, then between tenants: both fail authentication.
- Revoke `kms:Decrypt` in staging; reads fail within the cache lifetime and nowhere is plaintext substituted.
- Restore last month's backup in an isolated account and decrypt one record from it.
- Compare KMS request count per thousand reads before and after caching.

## References

- [AWS KMS data keys](https://docs.aws.amazon.com/kms/latest/developerguide/data-keys.html)
- [AWS KMS encryption context](https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html)
- [AWS Encryption SDK algorithm suites](https://docs.aws.amazon.com/encryption-sdk/latest/developer-guide/supported-algorithms.html)
