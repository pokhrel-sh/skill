---
name: configure-mutual-tls
description: Set up client-certificate authentication end to end, covering the private CA, server enforcement, identity mapping, rotation and revocation. Use when services must authenticate by certificate, when a server answers "certificate required" or "No required SSL certificate was sent", when public CA certificates stop working for clients, or when identity headers cross a proxy. Not for one-way TLS faults; see debug-tls-handshake-failures.
license: MIT
metadata:
  subcategory: names-and-trust
  technologies: tls, x509, nginx, go
  stage: implement
  level: senior
  environment: any
  tools: openssl, curl, nginx
  outputs: private client CA, enforced server configuration, rotation and rejection tests
  related: debug-tls-handshake-failures, manage-certificate-lifecycle, design-zero-trust-service-access, rotate-cryptographic-keys, configure-nginx-reverse-proxy
  version: '1.0'
  provenance: original
---

# Configure mutual TLS

End state: the server rejects anyone without a certificate from your client CA, authorises by an exact identity in that certificate, and both CA and leaf can be replaced without downtime.

## Decisions

- **Issue client certificates from a private CA used for nothing else.** Public CAs are withdrawing the `clientAuth` usage from their certificates: Let's Encrypt has already stopped, and others are following under Chrome's root policy. A public CA was never a good trust anchor anyway, because it would vouch for strangers.
- **Identity field:** use a URI SAN such as a SPIFFE ID, or a DNS SAN. Matching on the subject string breaks when field order or encoding differs between tools.
- **Lifetime over revocation.** Leaves lasting hours to days, renewed automatically, remove the need for CRLs in most internal systems. For partners who renew by hand, issue for longer and keep an allowlist you can edit at once.

## Workflow

1. **Issue a leaf** with `extendedKeyUsage = clientAuth` and the identity SAN. The client generates its own key and sends you only a CSR.
2. **Enforce at the server.** For nginx:

   ```text
   ssl_client_certificate /etc/nginx/tls/client-ca.pem;
   ssl_verify_client on;
   ssl_verify_depth 2;
   ```

   Depth defaults to 1, which rejects clients whose certificate comes from an intermediate. In Go, set `ClientAuth: tls.RequireAndVerifyClientCert` *and* `ClientCAs`. A nil `ClientCAs` falls back to the system roots.
3. **Authorise separately.** A valid chain proves only that your CA signed it. Compare the SAN with an explicit list per route.
4. **Carry identity past a terminating proxy.** The proxy must overwrite the header on every request, so a client-supplied value never survives, and the backend must accept connections only from the proxy.
5. **Roll out in stages.** Use `ssl_verify_client optional`, log `$ssl_client_verify` and the subject, find callers that send nothing, then switch to `on`.
6. **Rotate the CA with overlap.** Add the new CA to every server's bundle, then issue leaves from it, and remove the old CA after the last old leaf expires. The reverse order locks clients out.

## Pitfalls

- **In TLS 1.3 the client sees success first.** Its handshake finishes before the server checks the certificate, so rejection appears on the first *read* as `alert certificate required` (116) or a reset. Client code that logs "connected" is misleading.
- **The client may silently send nothing.** If the server's advertised CA names do not match the certificate's issuer, many clients omit it. Look for "Acceptable client certificate CA names" in `openssl s_client` output.
- **`ssl_verify_client` per path is impossible** at handshake time. HTTP/2 and TLS 1.3 have no renegotiation, so use a separate hostname, or `optional` plus a check per location.
- **An L7 load balancer or CDN ends the client's TLS.** The origin sees the balancer's certificate. Choose TCP passthrough, or validate at the edge.
- **Certificates loaded once at startup** expire in memory although the file was renewed. Go's `GetClientCertificate` and `GetCertificate` callbacks reload them; nginx needs a reload signal.
- **Health checks and metrics scrapers** have no client certificate and will mark the service down. Give them a separate port or their own identity.
- **`ssl_client_certificate` publishes your CA list** to anyone who connects, which can expose partner names and bloats the handshake. CAs placed in `ssl_trusted_certificate` are trusted but not sent.

## Verify

Every rejection case needs a test, not only the success:

```bash
curl --cacert server-ca.pem --cert client.pem --key client.key "https://$HOST/"     # allowed
curl --cacert server-ca.pem "https://$HOST/"                                        # refused: none sent
curl --cacert server-ca.pem --cert other-ca.pem --key other.key "https://$HOST/"    # refused: wrong CA
curl --cacert server-ca.pem --cert client.pem --key client.key -H 'X-Client-Subject: CN=admin' "https://$HOST/whoami"
```

- An expired leaf, and a leaf carrying only `serverAuth`, are refused.
- A valid leaf with an unlisted identity gets 403, not access.
- The spoofed header in the last command has no effect.
- Rehearse the CA overlap in staging, with one client on each CA at the same time.

## References

- [nginx SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [Go crypto/tls Config](https://pkg.go.dev/crypto/tls#Config)
- [Let's Encrypt: ending TLS client authentication](https://letsencrypt.org/2025/05/14/ending-tls-client-authentication/)
- [SPIFFE concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)
