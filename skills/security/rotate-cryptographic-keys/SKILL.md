---
name: rotate-cryptographic-keys
description: Rotate signing, encryption and HMAC keys without breaking verification, and handle a compromised key differently from a scheduled change. Use when JWTs fail with "no matching kid" after rotation, an auditor asks for a cryptoperiod, KMS automatic rotation is assumed to re-encrypt data, or a private key has leaked. Not for passwords and API credentials; see manage-cloud-secrets-and-rotation.
license: MIT
metadata:
  subcategory: crypto
  technologies: jwt, aws kms, openssl
  stage: operate
  level: senior
  environment: backend service, cloud
  tools: aws cli
  outputs: rotation runbook, key identifiers, re-encryption job, retirement evidence
  related: implement-envelope-encryption, manage-cloud-secrets-and-rotation, manage-certificate-lifecycle, choose-cryptographic-primitives, investigate-security-incidents
  version: '1.0'
  provenance: original
---

# Rotate cryptographic keys

End state: any key can be replaced during business hours with no failed requests, old keys are retired on evidence, and the emergency version has been rehearsed.

## Discover

- For each key: purpose, holders, where the identifier is carried, longest-lived artefact it protects, and cache lifetime of its consumers.
- Artefacts with no key identifier are the hard cases: legacy cookies, webhook signatures, blobs in object storage. Add an identifier or version before the first rotation.

## Workflow

**Signing keys (JWT, webhooks, artefacts)**

1. Publish the new public key beside the old one, with a distinct `kid`.
2. Wait longer than the slowest consumer's JWKS cache. Read their configuration; an hour or a day is common.
3. Start signing with the new key.
4. Wait for the longest token lifetime plus clock skew.
5. Remove the old public key once its verification count has reached zero.

**Encryption keys**

1. Deploy readers that can decrypt under both keys everywhere, then switch writers. The reverse order loses reads during a rolling deploy.
2. Re-encrypt old data in the background, or rewrap only the data keys if you use envelopes.
3. Retire after a scan shows no record with the old version, including backups you intend to restore.

**Shared HMAC keys**: the verifier accepts both, then the sender switches, then the verifier drops the old one.

## Decisions

- **Scheduled**: overlap generously; a slow, boring change is the goal.
- **Compromised signing key**: skip the overlap. Remove the public key now, accept that all sessions end, and look for forged artefacts. Waiting out the token lifetime leaves the attacker valid.
- **Compromised data key**: rotation of the wrapping key achieves nothing. The data itself must be re-encrypted under new data keys, and what was exposed stays exposed.
- **How often**: NIST SP 800-57 gives recommended cryptoperiods by key type, typically one to two years of originator use. Rotate sooner if volume approaches the algorithm's limit.

## Pitfalls

- **KMS automatic rotation does not touch your data.** AWS keeps all previous material and decrypts with whichever was used, so old ciphertext remains under old material. It satisfies a control; it does not limit past exposure.
- **Automatic rotation covers only symmetric keys with KMS-generated material.** Asymmetric, HMAC and custom-key-store keys need a new key plus an alias change. The default period is 365 days, and on-demand rotation is limited to 25 times per key.
- **An alias switch does not migrate anything for asymmetric keys.** Verifiers holding the old public key reject new signatures at once.
- **Publishing and signing in the same deploy** causes the classic ten-minute outage: verifiers still hold a cached key set.
- **Verifiers that refetch JWKS on every unknown `kid`** can be pushed into hammering the issuer with junk tokens. Rate-limit the refetch.
- **Deleting rather than disabling.** Disable first; a forgotten monthly job then produces an error you can still undo.

## Verify

- Emit a counter labelled by key identifier for sign, verify, encrypt and decrypt. Retirement needs that counter at zero over the longest artefact lifetime.
- Run synthetic logins throughout the rotation in staging, with one consumer whose cache is deliberately warm; no failures.
- Rehearse the compromise path yearly and record time from decision to last acceptance of the old key.

## Rollback

Until the old key is disabled, rollback is a configuration change back to it for signing or writing. Keep readers on both keys for at least one full release afterwards.

## References

- [NIST SP 800-57 Part 1 Rev. 5](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [AWS KMS key rotation](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html)
- [RFC 7517 JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517)
- [OWASP key management cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html)
