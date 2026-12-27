---
name: make-mobile-networking-resilient
description: Make iOS and Android API calls survive weak signal, network switches and captive portals using explicit timeouts, safe retries and caching. Use when requests hang for a minute, users pay twice after a retry, the app says offline on working Wi-Fi, uploads die in the background, or many clients refresh a token at once. Not for the full offline data model; see build-offline-first-mobile-sync.
license: MIT
metadata:
  subcategory: quality
  technologies: urlsession, okhttp, http, ios, android
  stage: implement
  level: mid
  environment: ios and android
  tools: network link conditioner, charles proxy, adb
  outputs: client configuration, retry policy, failure test matrix
  related: implement-retries-with-backoff-and-jitter, propagate-timeouts-and-deadlines, implement-idempotency-keys, build-offline-first-mobile-sync, implement-resumable-file-uploads
  version: '1.0'
  provenance: original
---

# Make mobile networking resilient

End state: every call ends within a known time, repeated sends are harmless, and the user can tell "still trying" from "failed".

## Discover

- Library defaults in use. OkHttp has 10-second connect, read and write timeouts and **no overall call timeout**, so a slow trickle can last indefinitely. `URLSession` uses 60 seconds between bytes and 7 days for the whole resource.
- Which writes can be repeated safely? Check that the server supports an idempotency key.
- Field error rates by network type and country, not office Wi-Fi.

## Workflow

1. **One shared client per process.** Creating a client per request loses connection reuse and repeats DNS and TLS on a slow link.
2. **Set an overall deadline** by type of call:

   ```kotlin
   val client = OkHttpClient.Builder()
       .connectTimeout(10, TimeUnit.SECONDS)
       .readTimeout(15, TimeUnit.SECONDS)
       .callTimeout(30, TimeUnit.SECONDS)
       .build()
   ```

   ```swift
   let config = URLSessionConfiguration.default
   config.timeoutIntervalForRequest = 15
   config.timeoutIntervalForResource = 30
   config.waitsForConnectivity = true
   ```

3. **Retry by meaning.** Reads: up to two or three times with jitter. Writes: only with an idempotency key created when the user taps and reused for every attempt, including after an app restart. Honour `Retry-After`.
4. **Use one layer for retries.** The HTTP library, the API wrapper and the screen each retrying three times produce 27 requests.
5. **Refresh tokens once.** Let concurrent 401 responses wait for a single refresh. Rotating refresh tokens otherwise sign the user out.
6. **Do not test connectivity before a call.** Make the call and react to the result. Use `NWPathMonitor` or `NetworkCallback` to trigger a retry and to pick quality on constrained or metered networks.
7. **Cancel with the screen** for reads. Let important writes outlive it in WorkManager or a background `URLSession`.
8. **Show stale data** with its age while refreshing.

## Pitfalls

- **Connected is not online.** On Android check `NET_CAPABILITY_VALIDATED`, not only `INTERNET`. Captive portals return an HTML login page with status 200, so verify the content type before parsing.
- **A timeout does not mean the server did nothing.** The order may exist. Query its state or resend with the same key.
- **`waitsForConnectivity` delays failure** up to the resource timeout. Handle `taskIsWaitingForConnectivity` to show a message.
- **Wi-Fi to cellular handover breaks TCP connections.** HTTP/3 can migrate; otherwise retry immediately once on a new connection.
- **Background `URLSession` limits**: uploads must come from a file, completion-handler tasks are unsupported, and the system decides when discretionary transfers run.
- **Targeting Android 17**, reaching devices on the local network needs the `ACCESS_LOCAL_NETWORK` runtime permission. Without it, LAN calls fail in ways that resemble bad Wi-Fi.
- **Pinned certificates** turn a routine server rotation into a total outage.

## Verify

- Use Network Link Conditioner or emulator throttling with high latency, 10% loss and full loss after connect. The last finds missing deadlines.
- Cut the connection after the server commits and before the response arrives. Exactly one order exists.
- Toggle airplane mode and switch between Wi-Fi and cellular mid-request.
- Expire the access token, open a screen with five calls, and count one refresh.
- Log attempts, final result and duration per call, and alert on the slowest percentile.

## References

- [URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration)
- [Reading network state on Android](https://developer.android.com/develop/connectivity/network-ops/reading-network-state)
- [HTTP semantics: idempotent methods](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2)
