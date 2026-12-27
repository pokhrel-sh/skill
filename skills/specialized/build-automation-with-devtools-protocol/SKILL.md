---
name: build-automation-with-devtools-protocol
description: Drive Chromium directly through the Chrome DevTools Protocol for capture, tracing, network interception and tooling that higher-level libraries do not expose. Use when the debugging port is ignored after a Chrome update, iframes or workers are invisible, requests hang after enabling Fetch, or a tool needs raw CDP events. Not for end-to-end tests; see write-stable-playwright-tests.
license: MIT
metadata:
  subcategory: browsers
  technologies: chrome devtools protocol, chromium, websocket
  stage: implement
  level: senior
  environment: chromium browser
  tools: chrome, websocket client
  outputs: cdp client, session management, automation tool
  related: write-stable-playwright-tests, build-web-crawler, build-browser-extensions, find-browser-memory-leaks, design-security-boundaries-and-sandboxing
  version: '1.0'
  provenance: original
---

# Build automation with the DevTools Protocol

End state: a client that attaches to every relevant target, never stalls the page, and is pinned to a browser version whose protocol it was tested against.

## Choose the level

- Puppeteer or Playwright first, with their CDP session for the odd missing command.
- WebDriver BiDi if Firefox matters or a standard is needed.
- Raw CDP for a custom client, a profiler, or minimal dependencies.

## Workflow

1. **Launch with your own profile.** Since Chrome 136, `--remote-debugging-port` and `--remote-debugging-pipe` are ignored for the default data directory. Supply `--user-data-dir` with a separate path. Use port 0, then read the chosen port from the `DevToolsActivePort` file in that directory.

   ```bash
   chrome --headless=new --remote-debugging-port=0 --user-data-dir="$PROFILE_DIR" about:blank
   ```

2. **Prefer the pipe for child processes.** The port has no authentication: any local process that connects controls the browser and its cookies. Never bind it to a public interface.
3. **Use flat sessions.** Connect to the browser endpoint, then call `Target.attachToTarget` with `flatten: true` and put the returned `sessionId` in each message. Correlate replies by `id`; events have none.
4. **Attach to children automatically:**

   ```text
   Target.setAutoAttach {autoAttach: true, waitForDebuggerOnStart: true, flatten: true}
   on Target.attachedToTarget:
     enable domains on the new session
     Target.setAutoAttach again on that session
     Runtime.runIfWaitingForDebugger
   ```

   Cross-site iframes and workers are separate targets. Forgetting the last call leaves them paused forever.
5. **Enable domains before navigating**, or early events are lost. Enable just what you use, since `Network` and `Debugger` generate heavy traffic.
6. **Wait for conditions**: match the `loaderId` returned by `Page.navigate` with `Page.lifecycleEvent` after `Page.setLifecycleEventsEnabled`. A bare load event may belong to the earlier document.
7. **Isolate jobs** with `Target.createBrowserContext`, and dispose of it afterwards. That is far cheaper than a new browser process.

## Pitfalls

- **Every `Fetch.requestPaused` needs exactly one answer**: continue, fulfil or fail. A missed one hangs the page with no error. Requests may pause twice, at request and response stage.
- `Network.getResponseBody` works only after `loadingFinished`, and bodies are evicted from a limited buffer or upon navigation. Capture early or through `Fetch`.
- `Runtime.evaluate` returns a remote handle unless `returnByValue` is set. Handles keep page memory alive; use an object group and release it.
- Exceptions from evaluated code arrive in `exceptionDetails` of a successful reply, not as a protocol error.
- `Input.dispatchMouseEvent` needs move, press and release with `clickCount: 1`. A press alone does nothing on most sites.
- Methods marked experimental change without notice. `Network.emulateNetworkConditions` is now deprecated, for example. Fetch `/json/protocol` from the running browser and compare it with your expected schema.
- Backgrounded tabs throttle timers, so concurrent headed captures slow each other.

## Verify

- A test page with a cross-site iframe, a dedicated worker and a service worker: requests from all of them appear in the log.
- Kill the tab and the browser in the middle of a command. Pending calls reject and no process or profile directory remains.
- Run 500 jobs with a stable count of targets and stable memory.
- CI runs against the pinned version and, separately and without blocking, against Chrome's next release.

## References

- [DevTools Protocol reference](https://chromedevtools.github.io/devtools-protocol/)
- [Chrome 136 remote debugging changes](https://developer.chrome.com/blog/remote-debugging-port)
- [WebDriver BiDi](https://www.w3.org/TR/webdriver-bidi/)
