---
name: stream-server-rendered-html
description: Send the page shell immediately and stream slower regions as they resolve, with correct status codes, bot handling and no buffering in between. Use when TTFB waits on the slowest query, when streaming works locally but arrives in one piece in production, when a 404 page returns 200, or when wiring renderToPipeableStream by hand.
license: MIT
metadata:
  subcategory: rendering
  technologies: react, nodejs, nginx, nextjs
  stage: implement
  level: senior
  environment: node.js server
  tools: curl, node, chrome devtools
  outputs: streaming renderer, proxy configuration, timing check
  related: choose-web-rendering-strategy, handle-react-suspense-and-error-boundaries, improve-largest-contentful-paint, debug-hydration-mismatches, deploy-content-security-policy
  version: '1.0'
  provenance: original
---

# Stream server-rendered HTML

End state: the shell, including the LCP element, leaves the server before slow data is ready, and a client outside your network observes separate chunks.

## Workflow

1. **Decide the shell.** Everything outside Suspense boundaries must be ready before the first byte. Put navigation, heading and LCP content there, and keep recommendations and personal data inside boundaries.
2. **Resolve what sets the status first.** Authentication, redirects and "does this record exist" must finish before the shell is flushed, because headers are gone afterwards.
3. **Wire the renderer** (React on Node):

   ```js
   const { pipe, abort } = renderToPipeableStream(<App url={req.url} />, {
     nonce,
     bootstrapModules: ['/assets/client.js'],
     onShellReady() {
       if (isBot) return;
       res.statusCode = notFound ? 404 : 200;
       res.setHeader('Content-Type', 'text/html; charset=utf-8');
       pipe(res);
     },
     onAllReady() { if (isBot) { res.statusCode = notFound ? 404 : 200; res.setHeader('Content-Type', 'text/html; charset=utf-8'); pipe(res); } },
     onShellError() { res.statusCode = 500; res.end('<h1>Something went wrong</h1>'); },
     onError(err) { report(err); },
   });
   const timer = setTimeout(() => abort(new Error('SSR timeout')), 10_000);
   res.on('close', () => { clearTimeout(timer); abort(); });
   ```

4. **Remove buffering along the path**, checking from the app outwards:
   - Compression middleware holds small chunks. Flush after writes, or compress at a proxy that flushes.
   - nginx buffers proxied responses by default. Send `X-Accel-Buffering: no`, or set `proxy_buffering off` for HTML.
   - Some CDNs and serverless adapters collect the entire body; confirm streaming support for your plan and runtime.
5. **Give each fallback the final dimensions**, or streaming converts latency into layout shift.

## Pitfalls

- **WebKit holds output until 1,024 bytes arrive.** A tiny test page seems not to stream in Safari though the real one does.
- **`curl` prints late unless `-N` is given**, and still line-buffers at the terminal, which leads people to blame the server.
- **An error inside a boundary after the shell** is sent as the fallback plus a client retry. The response is still 200, so alerts based on status miss it; count `onError` instead.
- **React injects inline scripts to move streamed content.** A strict CSP without the `nonce` option leaves skeletons on screen permanently.
- **Aborting on client disconnect** matters: otherwise abandoned renders keep querying.
- **Link-preview bots** read only early HTML, so title and Open Graph tags belong in the shell or behind the bot path.
- **`renderToString` cannot stream**; it emits fallbacks at once and leaves the data to the browser.

## Verify

- Time chunks from outside the network. More than one timestamp must appear, spread over the slow query's duration:

  ```bash
  curl -sN -H 'Accept-Encoding: identity' "$URL" | while IFS= read -r line; do printf '%s %s\n' "$(date +%s)" "${line:0:80}"; done
  ```

- Repeat with `Accept-Encoding: br, gzip` in a browser waterfall; the document bar shows a long download phase with content painting early.
- Request a missing record and check for a 404 status, not only the 404 text.
- Block JavaScript: fallbacks remain, which shows what a non-executing crawler receives.
- Click a link in the shell while a region is still pending. It navigates.

## References

- [renderToPipeableStream](https://react.dev/reference/react-dom/server/renderToPipeableStream)
- [Next.js streaming guide](https://nextjs.org/docs/app/guides/streaming)
- [nginx proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)
