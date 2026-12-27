---
name: choose-browser-storage
description: Select between cookies, localStorage, sessionStorage, IndexedDB, Cache Storage and OPFS, and handle quota, eviction, schema upgrades and tab races. Use when QuotaExceededError appears, saved data disappears after a week in Safari, the app freezes on JSON.parse of a large blob, two tabs overwrite each other, or an IndexedDB upgrade hangs as blocked.
license: MIT
metadata:
  subcategory: data
  technologies: indexeddb, web-storage, opfs, javascript
  stage: design
  level: mid
  environment: browser
  tools: devtools application panel, playwright
  outputs: storage decision, wrapper module, eviction and upgrade tests
  related: build-offline-pwa-with-service-workers, implement-browser-auth-token-flows, use-sqlite-in-production, choose-react-state-management
  version: '1.0'
  provenance: original
---

# Choose browser storage

End state: each piece of persisted data has a store suited to its size and access pattern, a defined behaviour when it is missing, and an upgrade path.

## Decisions

| Data | Store | Limits that matter |
|---|---|---|
| Session identifier, value needed for the first server render | Cookie, `HttpOnly` if a credential | About 4 KB, sent on every request |
| Small preferences read before paint | `localStorage` | 5 MiB, synchronous, strings only |
| State of one tab, such as a wizard step | `sessionStorage` | Copied when a tab is duplicated |
| Records, queues, blobs, anything queried | IndexedDB, through a small wrapper such as `idb` | Asynchronous, transactional |
| HTTP responses for offline use | Cache Storage | Keyed by request |
| Large files or a WASM database | OPFS | Synchronous handles only in workers |

Total quota differs: Chromium allows an origin up to 60% of disk, Safari about the same in browser apps since version 17, Firefox the smaller of 10% of disk or 10 GiB. The device may have far less free space than that.

## Workflow

1. **Assume storage may be empty** at every start. If losing it would hurt, the server needs a copy.
2. **Request durability after engagement**: `await navigator.storage.persist()`, and show usage from `navigator.storage.estimate()` in settings.
3. **Version the schema** and upgrade in `onupgradeneeded` step by step from any old version. Handle `versionchange` in open tabs by closing the connection.
4. **Wrap writes in error handling** and define what to drop first when space runs out.
5. **Coordinate tabs** with `navigator.locks` for read-modify-write and `BroadcastChannel` for notification.
6. **Clear per-user data on logout**, all stores. `Clear-Site-Data: "storage"` from the logout response is the thorough route.

## Pitfalls

- **Safari deletes script-written storage after seven days of browser use without interaction** with the site, including IndexedDB. Home-screen apps count separately, and cookies set by the server are exempt.
- **`localStorage` blocks the main thread**, and the first access may load the whole origin's data from disk. A 3 MB JSON blob read at startup shows up as input delay.
- **IndexedDB transactions commit as soon as they are idle.** An `await fetch()` in the middle causes `TransactionInactiveError`. Fetch first, then open the transaction.
- **An upgrade stays `blocked`** until every other tab closes its older connection; without a `versionchange` handler the new tab simply hangs.
- **The `storage` event does not fire in the tab that wrote.**
- **Access can throw rather than return null**, for example in sandboxed iframes or with site data blocked. Even reading `window.localStorage` needs `try`.
- **Embedded in another site, storage is partitioned**, so a widget does not see data saved on your own domain.
- **`JSON.stringify` drops `undefined`, turns `Date` into a string and fails on `BigInt`.** IndexedDB's structured clone keeps them.

## Verify

- In DevTools, Application, Storage, simulate a small custom quota and use the app until it is reached. The user sees an actionable message and nothing is half-written.
- Delete all site data while the app is open, then continue working and reload.
- Open the old build in tab 1 and the new build in tab 2. The upgrade completes and tab 1 asks for a reload.
- Increment a counter from two tabs 1,000 times each; the total is 2,000.
- Test in real Safari on iOS, private mode included.

## References

- [Storage quotas and eviction criteria](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria)
- [Using IndexedDB](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API/Using_IndexedDB)
- [Origin private file system](https://developer.mozilla.org/en-US/docs/Web/API/File_System_API/Origin_private_file_system)
- [WebKit: updates to storage policy](https://webkit.org/blog/14403/updates-to-storage-policy/)
