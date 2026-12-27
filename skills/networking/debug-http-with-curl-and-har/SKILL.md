---
name: debug-http-with-curl-and-har
description: Reproduce and dissect a failing or slow HTTP request with curl timing, address pinning and browser HAR exports. Use when it works in the browser but not in code or curl, when a request is slow and you need to know which phase, when one backend behind a load balancer misbehaves, or when a customer sends a HAR file. Not for packet-level analysis; see analyze-packets-with-wireshark-and-tcpdump.
license: MIT
metadata:
  subcategory: http
  technologies: http, curl
  stage: debug
  level: junior
  environment: any
  tools: curl, jq, browser devtools
  outputs: minimal reproducing command, phase timing, responsible hop
  related: analyze-packets-with-wireshark-and-tcpdump, debug-tls-handshake-failures, debug-dns-resolution, diagnose-latency-spikes
  version: '1.0'
  provenance: original
---

# Debug HTTP with curl and HAR

End state: a one-line command reproduces the problem, and you know which header, hop or phase causes it.

## Workflow

1. **Capture the working request.** In the browser's Network panel choose "Copy as cURL". Run it unchanged first. If it fails outside the browser, suspect TLS or HTTP fingerprinting by a bot filter, an expired token, or an IP rule, not the headers you can see.
2. **Bisect the difference.** Remove headers one at a time until the result flips. Frequent culprits: `Origin`, `Referer`, `Accept-Encoding`, cookies, and `Content-Type` changed by curl itself.
3. **Time the phases.** Every value is *cumulative from the start*, so subtract neighbours:

   ```bash
   curl -sS -o /dev/null "$URL" -w 'dns      %{time_namelookup}
   tcp      %{time_connect}
   tls      %{time_appconnect}
   request  %{time_pretransfer}
   ttfb     %{time_starttransfer}
   total    %{time_total}
   code %{http_code} http/%{http_version} ip %{remote_ip} conns %{num_connects}\n'
   ```

   TTFB minus pretransfer is one round trip plus server time. Total minus TTFB is download.
4. **Pin the target** to compare backends without editing `/etc/hosts`:
   - `--resolve HOST:443:ADDR` keeps SNI, Host and certificate checking intact.
   - `--connect-to HOST:443:OTHER_HOST:443` does the same by name.
   - `-H 'Host: ...' https://ADDR/` is *not* equivalent. SNI is wrong, so you test the default virtual host.
5. **See the bytes** with `-v`, or `--trace-ascii - --trace-time`, when headers seem right but the body is wrong.
6. **Read a HAR with jq** when the failure exists only in someone else's browser:

   ```bash
   jq -r '.log.entries[] | [.time, .response.status, .timings.blocked, .timings.wait, .request.url] | @tsv' trace.har | sort -rn | head -20
   ```

   High `blocked` means queueing in the browser, such as the limit of six connections per host on HTTP/1.1. High `wait` means the server or the path to it.

## Pitfalls

- **`-X POST` with `-L`** forces POST on every redirect hop. Drop `-X` and let `-d` imply the method.
- **`-d @file` strips newlines.** Signed payloads and NDJSON then fail verification. Use `--data-binary @file`.
- **`-I` sends HEAD**, which many applications route differently. For the headers of a real GET, use `-sS -D - -o /dev/null`.
- **Exit code 0 on a 500.** Add `--fail-with-body` in scripts to get a non-zero exit and still see the message.
- **An `Expect: 100-continue` pause of one second** on larger HTTP/1.1 uploads comes from servers that ignore it. Test with `-H 'Expect:'`.
- **HAR files hold credentials.** Chrome 130 and later drops `Cookie`, `Set-Cookie` and `Authorization` by default, yet bodies and tokens in URLs remain. Rotate anything that reached a ticket, and ask for the sensitive variant only if authentication itself is the fault.
- **macOS curl uses a different trust path** from Homebrew's build. Run `type -a curl` and `curl -V` before comparing two machines.
- **Proxy variables apply silently.** `https_proxy` changes the route; `--noproxy '*'` disables it for one command.

## Verify

- The minimal command fails every time and succeeds with exactly one element changed.
- Ten runs against each pinned backend separate one bad instance from a general slowdown.
- The corrected client produces the same result as curl when both are pointed at a local request echo server.

## References

- [curl manual](https://curl.se/docs/manpage.html)
- [Everything curl: write-out](https://everything.curl.dev/usingcurl/verbose/writeout.html)
- [Chrome DevTools network reference](https://developer.chrome.com/docs/devtools/network/reference)
