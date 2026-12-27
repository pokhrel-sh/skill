---
name: enable-http2-and-http3
description: Turn on HTTP/2 and HTTP/3 at the edge, advertise h3 safely, and confirm real clients negotiate it. Use when browsers stay on http/1.1 or h2 despite configuration, when Alt-Svc is set but h3 is never used, when 421 Misdirected Request appears, or when planning a rollout across a CDN, load balancer or nginx. Not for custom protocols on QUIC; see build-services-on-quic.
license: MIT
metadata:
  subcategory: http
  technologies: http2, http3, quic, nginx
  stage: release
  level: mid
  environment: web edge
  tools: curl, browser devtools, nginx
  outputs: edge configuration, staged Alt-Svc rollout, protocol share metrics
  related: build-services-on-quic, configure-nginx-reverse-proxy, configure-cloudflare-cdn-and-waf, configure-cloud-load-balancers, debug-http-with-curl-and-har
  version: '1.0'
  provenance: original
---

# Enable HTTP/2 and HTTP/3

End state: each hop speaks the protocol you intended, HTTP/3 can be withdrawn within minutes, and field data shows whether it helped.

## Discover

- List the hops: client to CDN, CDN to load balancer, load balancer to proxy, proxy to application. HTTP/3 matters mainly on the first, where loss and network changes occur. HTTP/1.1 with keep-alive is usually adequate inside a data centre, except for gRPC, which needs HTTP/2 end to end.
- Check whether the load balancer forwards UDP 443 at all. An HTTP load balancer that does not support HTTP/3 makes origin configuration irrelevant.

## Workflow

1. **HTTP/2 first.** It is negotiated by ALPN during TLS. Confirm with `curl -sI -o /dev/null -w '%{http_version}\n' https://HOST/`.
2. **Undo HTTP/1.1 workarounds**: domain sharding forces extra connections and defeats multiplexing.
3. **Open UDP 443** in host firewalls, security groups and DDoS filters, for both address families.
4. **Enable HTTP/3 beside TCP.** For nginx 1.25.1 or later, built with `--with-http_v3_module`:

   ```text
   listen 443 ssl;
   listen 443 quic reuseport;
   http2 on;
   add_header Alt-Svc 'h3=":443"; ma=300' always;
   ```

   `reuseport` belongs on one `server` block per address and port, not on each.
5. **Start with a short `ma`.** Clients remember Alt-Svc for that many seconds; without `ma` the default is 24 hours. Raise it after a week of clean data.
6. **Consider an HTTPS DNS record** (`alpn="h3,h2"`), which lets supporting browsers use h3 on the first visit instead of the second.
7. **Watch** protocol share, handshake failures and p75 page timings, segmented by protocol and network type.

## Pitfalls

- **The first visit is h2 by design.** Alt-Svc takes effect on later connections. Reload before concluding that it failed, and note that a devtools session with the cache disabled may still reuse the h2 connection.
- **Browsers refuse QUIC with locally trusted or self-signed certificates** in cases where they allow a click-through on TCP. Test with a publicly trusted certificate or with curl.
- **`curl --http3` can report h2** because it falls back. Use `--http3-only` to force a real answer. The curl shipped with macOS lacks HTTP/3; look for `HTTP3` under Features in `curl -V`.
- **`add_header` inheritance.** In nginx, any `add_header` inside a `location` discards those of the `server`, so Alt-Svc vanishes from exactly those paths.
- **421 or the wrong site.** Browsers coalesce HTTP/2 connections across hostnames that share an IP and a certificate. If those names route to different backends, separate the certificates, or return 421 so the client retries on a fresh connection.
- **Rapid reset (CVE-2023-44487).** An unpatched HTTP/2 server lets one client queue unlimited cancelled requests. Confirm the server version before exposing it.
- **Lossy mobile links can be slower on h2 than on h1.1**, as one lost packet stalls all streams on the single TCP connection. This is the case h3 repairs.

## Verify

- `curl --http3-only -sI https://HOST/` succeeds from outside your network over IPv4 and IPv6 (`-4`, `-6`).
- Access logs that include the protocol variable (`$server_protocol` in nginx) show h3 from real users.
- Block UDP 443 on a test client. Pages still load over h2 without a noticeable pause.

## Rollback

Send `Alt-Svc: clear` and keep the QUIC listener running for at least the largest `ma` you ever advertised. Closing UDP first leaves returning clients trying a dead endpoint before they fall back.

## References

- [RFC 9114: HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 7838: HTTP alternative services](https://www.rfc-editor.org/rfc/rfc7838.html)
- [nginx QUIC and HTTP/3 support](https://nginx.org/en/docs/quic.html)
- [curl and HTTP/3](https://everything.curl.dev/http/versions/http3.html)
