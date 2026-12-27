---
name: build-offline-first-mobile-sync
description: Design a mobile app that reads and writes locally and syncs later, with an outbox, delta pulls, conflict rules and tombstones. Use when edits made offline are lost or duplicated, deleted items come back, two phones overwrite each other, sync restarts from zero, or logout discards unsent work. Not for character-level collaborative merging; see design-conflict-free-replicated-data.
license: MIT
metadata:
  subcategory: quality
  technologies: ios, android, sqlite, http
  stage: design
  level: senior
  environment: ios and android
  tools: sqlite, workmanager, network link conditioner
  outputs: local schema, sync protocol, conflict table, failure test suite
  related: design-conflict-free-replicated-data, implement-idempotency-keys, use-sqlite-in-production, make-mobile-networking-resilient, schedule-android-work-with-workmanager
  version: '1.0'
  provenance: original
---

# Build offline-first mobile sync

End state: the interface reads only the local database, every local change survives a crash, and repeating any sync step has no extra effect.

## Decisions

Agree a conflict rule per entity with the product owner before writing code:

| Data | Rule |
|---|---|
| Preferences, read markers | Last write wins, ordered by the server |
| Records with independent fields | Merge per field against the base version |
| Counters, stock, balances | Send the operation ("minus 2"), never the resulting value |
| Legal or medical text | Keep both and ask a person |
| Rich text edited together | A CRDT, outside this design |

## Workflow

1. **Local database as the single source.** Screens observe it. Network code writes to it and never returns data to a screen directly.
2. **Client-generated IDs.** Use UUIDv7 so an offline record can be referenced by its children before the server has seen it.
3. **Write the change and its outbox row in one transaction:**

   ```sql
   BEGIN;
   UPDATE visit SET note = :note, dirty = 1 WHERE id = :id;
   INSERT INTO outbox (op_id, entity_id, kind, payload, base_version, schema_version)
   VALUES (:op_id, :id, 'visit.update', :payload, :base_version, 3);
   COMMIT;
   ```

4. **Push in order per entity.** Send `op_id` as an idempotency key. The server stores it with the result and returns the same answer on a repeat.
5. **Pull with an opaque server cursor.** Return changes *and deletions* since the cursor. Apply a page and store its cursor in one transaction.
6. **Rebase.** When a pull touches a row with pending operations, update the base copy and re-apply the pending ones on top. Skipping this makes the user's edit flicker away and return.
7. **Classify failures.** Network and 5xx: retry with backoff. 409: run the conflict rule. Other 4xx: park the operation, show it to the user, and let unrelated entities continue.
8. **Trigger sync** on foreground, after a local write, on connectivity, and from a background job. Treat push as a hint only.

## Pitfalls

- **Device clocks are wrong**, sometimes by days. Never order changes or build the cursor from them. Keep the device time as information only.
- **A cursor based on `updated_at`** misses rows from transactions that commit late. Use a commit-ordered sequence, or re-read an overlap window.
- **Hard deletes return as zombies**, because an offline client still has the row. Keep tombstones longer than the longest supported offline period, and force a full resync beyond it.
- **One blocked operation stalls everything** if the outbox is a single global queue.
- **App updates with a non-empty outbox.** Payloads have an old shape, so version them and keep the server accepting old versions.
- **Logout** must either flush or warn about unsent work. Scope the database per account so the next user cannot push it.
- **Two sync runs at once** (foreground plus background job) reorder operations. Use one lock or unique work name.
- **Attachments inside the outbox** make it huge. Upload files separately, then reference them.

## Verify

- Kill the process after each step of push and pull in an automated test, restart, and compare final states.
- Drop the response of a successful push. The retry creates no duplicate.
- Property test: random operations on two clients and random connectivity end with identical databases.
- Set a phone's clock two days ahead and repeat the conflict tests.
- Monitor outbox age. The oldest unsent operation per user reveals stuck clients better than error rate.

## References

- [Android offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [SQLite transactions](https://www.sqlite.org/lang_transaction.html)
