---
name: use-trusted-execution-environments
description: Run sensitive code in confidential VMs or enclaves with remote attestation, sealed secrets and an explicit threat model. Use when deploying on AWS Nitro Enclaves, AMD SEV-SNP, Intel TDX or SGX, when a key must be released only to verified code, when attestation shows all-zero PCRs, or when a customer asks for protection from the cloud operator. Not for computing on ciphertext; see use-homomorphic-encryption.
license: MIT
metadata:
  subcategory: private-computation
  technologies: nitro enclaves, sev-snp, tdx, sgx
  stage: design
  level: staff
  environment: cloud or bare-metal server
  tools: nitro-cli, attestation verifier
  outputs: threat model, attestation policy, key release flow, update procedure
  related: use-homomorphic-encryption, implement-envelope-encryption, reach-slsa-build-levels, threat-model-with-stride, manage-cloud-secrets-and-rotation
  version: '1.0'
  provenance: original
---

# Use trusted execution environments

End state: a relying party releases a secret only after verifying a fresh, signed measurement of code it can rebuild itself, and the document states which attackers remain.

## Decisions

| Technology | Boundary | Choose when |
|---|---|---|
| Nitro Enclaves | Separate VM with no network, disk or shell; only vsock to the parent | On AWS, small service around a key |
| SEV-SNP, TDX | Whole VM | Existing software unmodified, large memory |
| SGX | Part of a process | Smallest trusted code, if you accept porting effort |
| GPU confidential mode | GPU plus a confidential VM | Private model inference |

A whole VM includes its kernel and packages in the measurement, so every patch changes it. Smaller boundaries are easier to audit.

## Workflow

1. **List attackers explicitly**: other tenants, your administrators, the cloud provider's software, someone with physical access. In 2025 researchers extracted keys from up-to-date SGX, TDX and SEV-SNP machines using inexpensive memory-bus interposers (TEE.fail). Physical attack is outside the vendors' stated scope, so hardware in an unknown location cannot be trusted on attestation alone.
2. **Make the build reproducible.** A measurement means something only if the relying party can derive it from source. Pin base images by digest and fix timestamps.
3. **Define the verifier's policy**: the certificate chain, expected measurements, minimum firmware (TCB) version, debug disabled, and a nonce.
4. **Bind the session to the attestation.** Generate a key pair inside, put a hash of the public key in the report's user-data field, and encrypt secrets to that key. Attestation without this binding can be relayed from a genuine machine to an impostor.
5. **Release keys through a policy engine.** With AWS KMS, use the condition keys for enclave attestation, so that `Decrypt` returns data encrypted to the enclave's own key.
6. **Treat everything from the host as hostile**: input sizes, time, file contents, and message order.
7. **Plan updates.** Accept old and new measurements for a limited overlap, then remove the old.

## Nitro specifics

- Enclaves started with `--debug-mode` or `--attach-console` produce attestation documents whose PCRs are all zero. A policy that accepts zeros accepts any debug enclave.
- PCR0 covers the image, PCR3 the parent's IAM role, PCR8 the signing certificate. A policy on PCR8 survives updates; one on PCR0 must change with each build.
- There is no clock you can trust from the parent and no persistent storage. Rollback protection needs an external counter.

## Pitfalls

- Memory is encrypted, not hidden: access patterns, timing and message sizes leak. Use constant-time code for keys.
- Sealed data ties to the machine or the measurement. An upgrade or a moved instance cannot read it, so keep the master copy under external key management.
- **Rollback:** the host may restart the enclave with old state. Encryption and integrity checks both pass.
- Logs and crash dumps are the usual exit for plaintext. Permit an allowlist of fields.
- An expired or revoked TCB status is common after new disclosures. Decide in advance whether to fail closed.

## Verify

- Change one byte of the code; key release is refused.
- Replay yesterday's attestation document; the nonce check rejects it.
- A person outside the build team reproduces the measurement from the tagged source.
- Start a debug enclave and confirm that KMS denies it.
- The parent, acting maliciously in a test, drops, repeats and truncates messages without obtaining plaintext or a crash dump.

## References

- [Nitro Enclaves attestation and PCRs](https://docs.aws.amazon.com/enclaves/latest/user/set-up-attestation.html)
- [Using attestation with AWS KMS](https://docs.aws.amazon.com/enclaves/latest/user/kms.html)
- [RATS architecture, RFC 9334](https://www.rfc-editor.org/rfc/rfc9334.html)
- [TEE.fail](https://tee.fail/)
