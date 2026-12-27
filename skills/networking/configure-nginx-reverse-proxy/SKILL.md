---
name: configure-nginx-reverse-proxy
description: Configure nginx in front of an application with correct headers, upstream reuse, timeouts, buffering and safe reloads. Use when setting up nginx as a proxy, or seeing 502, 504, 499 or 413, "upstream sent too big header", "prematurely closed connection", broken WebSockets, wrong client IPs, redirect loops, or stale upstream addresses. Not for Kubernetes routing; see design-kubernetes-ingress-and-gateway-api.
license: MIT
metadata:
  subcategory: http
  technologies: nginx, http
  stage: implement
  level: mid
  environment: linux
  tools: nginx, curl
  outputs: tested nginx configuration, status-code runbook
  related: tune-http-client-connection-pools, enable-http2-and-http3, configure-mutual-tls, debug-http-with-curl-and-har, design-kubernetes-ingress-and-gateway-api
  version: '1.0'
  provenance: original
---

# Configure an nginx reverse proxy

End state: the application sees the true client and scheme, upstream connections are reused, each timeout is deliberate, and unknown hostnames get nothing.

## Workflow

1. **See what is really loaded**: `nginx -T` prints the merged configuration, including files you forgot. `nginx -v` matters because defaults changed (step 3).
2. **Start from this shape** and adjust:

   ```text
   map $http_upgrade $connection_upgrade { default upgrade; '' ''; }

   upstream app {
     zone app 64k;
     server 127.0.0.1:8080;
     keepalive 32;
   }

   server {
     listen 443 ssl default_server;
     ssl_reject_handshake on;
   }

   server {
     listen 443 ssl;
     server_name app.example.com;
     ssl_certificate     /etc/nginx/tls/fullchain.pem;
     ssl_certificate_key /etc/nginx/tls/key.pem;

     location / {
       proxy_pass http://app;
       proxy_http_version 1.1;
       proxy_set_header Host              $host;
       proxy_set_header X-Forwarded-For   $remote_addr;
       proxy_set_header X-Forwarded-Proto $scheme;
       proxy_set_header Upgrade           $http_upgrade;
       proxy_set_header Connection        $connection_upgrade;
     }
   }
   ```

3. **Know your version's keep-alive default.** Before 1.29.7, nginx spoke HTTP/1.0 upstream and closed after each request unless you set `proxy_http_version 1.1`, cleared `Connection`, and declared `keepalive`. Newer versions do it by default. The `''` branch of the map keeps older ones correct.
4. **Set timeouts by route.** `proxy_read_timeout` (60 s) limits the gap *between two reads*, not the whole response. Raise it for WebSocket and streaming locations only, or send heartbeats.
5. **Trust forwarded addresses only from your own load balancer** with `set_real_ip_from` and `real_ip_header`. The first proxy should overwrite `X-Forwarded-For` as above; appending with `$proxy_add_x_forwarded_for` preserves whatever the client forged.
6. **Apply**: `nginx -t && nginx -s reload`. Restart only to change the binary.

## Decisions

| Log evidence | Cause | Change |
|---|---|---|
| 502, "connect() failed (111)" | Application down or on another address | Fix the application or its bind address |
| 502, "prematurely closed connection" | Application crashed, or closed an idle connection first | Make its keep-alive longer than nginx's 60 s |
| 502, "upstream sent too big header" | Large cookies or tokens | `proxy_buffer_size 16k`, and `proxy_buffers` to match |
| 504 | No bytes for `proxy_read_timeout` | Fix the slow handler before raising it |
| 499 | The client left first | Compare the client's or load balancer's timeout with yours |
| 413 | `client_max_body_size` is 1 MB | Raise it for the upload route |

## Pitfalls

- **Hostname upstreams resolve once, at startup.** After a cloud load balancer changes address, nginx keeps using the old one. Use `server NAME resolve;` with a `zone` and a `resolver` (open source since 1.27.3).
- **A trailing slash on `proxy_pass` rewrites the path.** Within `location /api/`, `http://app/` strips the prefix and `http://app` keeps it.
- **Retries multiply load.** `proxy_next_upstream` retries on error and timeout across servers. Non-idempotent methods are excluded unless you add `non_idempotent`; leave that out.
- **Server-sent events arrive in bursts** because of response buffering. Send `X-Accel-Buffering: no` from the application for that response rather than turning buffering off everywhere.
- **Old workers linger after reload** while WebSockets stay open, holding memory. Set `worker_shutdown_timeout`.
- **One failure takes a server out for 10 s** with default `max_fails=1`. With a single server in the group, the setting is ignored.

## Verify

- `curl -k --resolve wrong.example.com:443:SERVER_IP https://wrong.example.com/` fails the handshake.
- Send a forged `X-Forwarded-For`; the application logs your real address.
- `curl -i -N --http1.1 -H 'Connection: Upgrade' -H 'Upgrade: websocket' -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: dGVzdGtleTEyMzQ1Njc4OQ==' https://app.example.com/ws` returns 101.
- Reload during a load test yields no failed requests.
- Log `$upstream_connect_time`, `$upstream_header_time` and `$upstream_addr`; connect time is mostly 0.000 once reuse works.

## References

- [nginx proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [nginx upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)
