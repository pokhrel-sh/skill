---
name: prevent-ssrf
description: Stop server-side request forgery in features that fetch user-supplied URLs, with address checks on the actual connection, redirect control and an egress proxy. Use when building webhooks, link previews, image import, PDF or screenshot rendering, when a URL parameter reaches an HTTP client, or a report shows access to 169.254.169.254 or internal hosts. Not for filesystem paths; see prevent-path-traversal.
license: MIT
metadata:
  subcategory: web
  technologies: http, python, aws
  stage: implement
  level: senior
  environment: backend service, cloud
  tools: curl, egress proxy
  outputs: guarded fetch client, egress policy, bypass tests
  related: deliver-outgoing-webhooks-reliably, design-security-boundaries-and-sandboxing, prevent-path-traversal, audit-cloud-security-posture, write-security-regression-tests
  version: '1.0'
  provenance: original
---

# Prevent SSRF

End state: a user-controlled URL can make your servers talk only to public addresses on permitted ports, whatever DNS or redirects say, and the network refuses anything the code misses.

## Discover

- Find indirect fetchers: headless browsers, HTML-to-PDF tools, SVG and XML parsers with external entities, OpenGraph preview libraries, "import from URL", OIDC discovery URLs, git clone, and webhook test buttons.
- Learn what the process can reach: metadata service, admin ports on localhost, cluster API, databases, and services that trust the VPC.

## Workflow

1. **Prefer no free-form URL.** If the partner set is known, accept an identifier and look up the host.
2. **Parse once with the library the client uses**, allow `https` (and `http` only if needed) and ports 443 and 80, and reject embedded credentials.
3. **Resolve, check every address, then connect to the address you checked**, keeping the hostname for `Host` and TLS verification. Checking and then letting the client resolve again is open to DNS rebinding.

   ```python
   import ipaddress

   NAT64 = ipaddress.ip_network("64:ff9b::/96")

   def is_public(text: str) -> bool:
       ip = ipaddress.ip_address(text)
       if ip.version == 6:
           if ip.ipv4_mapped:
               ip = ip.ipv4_mapped
           elif ip in NAT64:
               ip = ipaddress.ip_address(int(ip) & 0xFFFFFFFF)
       return ip.is_global and not ip.is_multicast
   ```

4. **Turn off automatic redirects.** Follow manually with a small limit and rerun steps 2 and 3 on each hop.
5. **Cap time, bytes and decompressed size**, and return a uniform error so response differences do not map the internal network.
6. **Enforce at the network.** Send these fetches through an egress proxy, or from a subnet or namespace whose policy denies private ranges and `169.254.0.0/16`.
7. **Require IMDSv2** on EC2 (`HttpTokens=required`), with hop limit 1 where containers have no need for instance credentials.

## Decisions

- Headless browser involved: application checks cannot see its subrequests, so the proxy or network policy is mandatory, not a second layer.
- One HTTP library without a connect hook: prefer the proxy to monkey-patching the resolver.
- Webhook targets inside a customer's private network: offer an agent or private link rather than an exemption.

## Pitfalls

- **`not ip.is_private` is the wrong test in Python.** It is true for carrier-grade NAT space (100.64.0.0/10). `is_global` handles that but still returns true for multicast and for NAT64 forms of internal IPv4 addresses, hence the function above.
- **Blocklisting strings** such as `127.0.0.1` misses decimal, octal and short forms, `[::]`, and any public hostname with a private A record.
- **IMDSv2 does not fix SSRF.** It blocks attackers who control only the URL; one who controls method and headers can still request a token. It also does nothing for other internal services.
- **Connection pools keyed by hostname** may reuse a socket opened before your check.
- **AAAA records.** Checking only the first A record leaves the client free to pick the IPv6 one.

## Verify

- Unit-test the address function with loopback, link-local, `::ffff:169.254.169.254`, `64:ff9b::a9fe:a9fe`, 100.64.0.1 and a normal public address.
- Point a test domain at a public address that redirects to loopback, and another whose record alternates between public and private with TTL 0; both must fail.
- From the running workload, `curl` the metadata address directly to prove the network layer blocks it without the code.

## References

- [OWASP SSRF prevention cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
- [EC2 instance metadata options](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [IANA IPv4 special-purpose addresses](https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml)
