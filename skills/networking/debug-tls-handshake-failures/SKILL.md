---
name: debug-tls-handshake-failures
description: Decode TLS handshake errors by identifying which side objected and whether the cause is chain, name, protocol, key exchange or a middlebox. Use when seeing "certificate verify failed", "unable to get local issuer certificate", "wrong version number", "handshake failure", "unknown ca", "PKIX path building failed", or when browsers connect but curl or Java does not. Not for client certificates; see configure-mutual-tls.
license: MIT
metadata:
  subcategory: names-and-trust
  technologies: tls, openssl, x509
  stage: debug
  level: mid
  environment: any
  tools: openssl, curl, tshark
  outputs: failing handshake step, responsible side, corrected configuration
  related: configure-mutual-tls, manage-certificate-lifecycle, analyze-packets-with-wireshark-and-tcpdump, debug-http-with-curl-and-har
  version: '1.0'
  provenance: original
---

# Debug TLS handshake failures

End state: you can state which peer rejected the handshake, at which message, and why, and both a strict client and a browser now connect.

## Workflow

1. **Decide who complained.** "alert" in the message means the *other side* sent it; the reason is in the peer's logs. Without "alert", your own library rejected what it received.

   | Error | Real meaning |
   |---|---|
   | `unable to get local issuer certificate` | You lack an issuer: the server omitted an intermediate, or your trust store lacks the root |
   | `tlsv1 alert unknown ca` | The peer does not trust *your* certificate |
   | `wrong version number` | The reply was not TLS: plain HTTP port, a proxy error page, or STARTTLS needed |
   | `alert handshake failure` | No common cipher, group or signature algorithm, or the server wanted something it did not get |
   | `unrecognized name` | The server does not know the SNI hostname |
   | `unexpected eof while reading`, or a reset after ClientHello | Middlebox, or a load balancer without a healthy backend |

2. **Inspect the served chain**, not the file on disk:

   ```bash
   openssl s_client -connect "$HOST:443" -servername "$HOST" -showcerts -verify_hostname "$HOST" </dev/null
   ```

   Read the `Certificate chain` block. Each `i:` line must equal the next `s:` line. The root is unnecessary; every intermediate is required.
3. **Check the leaf**: `openssl x509 -noout -subject -issuer -dates -ext subjectAltName -in leaf.pem`. Names must be in the SAN; the common name is ignored by current clients.
4. **Test one variable at a time**: `-tls1_2` or `-tls1_3`, `-groups X25519`, `-sigalgs`, `-noservername`, `-starttls smtp`.
5. **Compare trust stores** when only one client fails. Java uses its own `cacerts`, Node bundles its roots, Python's `requests` uses certifi, and Go uses the system store. An internal CA must be added to each: `NODE_EXTRA_CA_CERTS`, `REQUESTS_CA_BUNDLE`, `SSL_CERT_FILE`, or `keytool -importcert`.
6. **Capture if there is still no reason.** Filter `tls.handshake or tls.alert_message`; in TLS 1.2 and earlier, alerts during the handshake are readable without keys.

## Pitfalls

- **Browsers hide a missing intermediate.** They cache or download it, whereas curl and Java fail. "Works in Chrome" is no evidence that the chain is complete.
- **`s_client` continues after a verification error** and exits 0. Read `Verify return code`, or add `-verify_return_error`.
- **macOS has two openssls.** `/usr/bin/openssl` is LibreSSL, with different options and trust paths from Homebrew's. Name the binary explicitly in instructions to others.
- **Post-quantum key shares enlarge the ClientHello** beyond one packet. OpenSSL 3.5 and later, and current browsers, offer X25519MLKEM768 by default. Old firewalls that expect the hello in a single segment drop it. If `-groups X25519` succeeds and the default hangs, fix the middlebox.
- **OpenSSL 3 rejects old peers by policy.** Default security level 2 since 3.2 refuses RSA keys below 2048 bits, giving `dh key too small` or `ee key too small`. Upgrade the peer; a lowered level should be scoped to that one connection.
- **Clock skew** produces "not yet valid" on new devices and resumed virtual machines.
- **Different certificates per address.** One node behind DNS or a load balancer missed the renewal. Test every IP with `-connect IP:443 -servername HOST`.
- **Switching off verification** (`-k`, `verify=False`) as a fix removes authentication completely. It is a diagnostic step only.

## Verify

- `curl -v https://$HOST/` succeeds from a minimal container that has only the standard CA bundle.
- The loop over every A and AAAA address returns the same serial number and a complete chain.
- The original failing client connects with verification on. Re-run after a process restart, as many runtimes load the trust store once.

## References

- [openssl s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/)
- [RFC 8446: TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [tldr.fail: large ClientHello problems](https://tldr.fail/)
