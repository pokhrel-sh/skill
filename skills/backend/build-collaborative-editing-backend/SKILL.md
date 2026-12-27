---
name: build-collaborative-editing-backend
description: Build the server for multi-user document editing with Yjs or operational transformation, covering persistence, compaction, access control, awareness and document schema changes. Use when merged documents duplicate their content, room memory only grows, read-only users can write, or edits vanish after a server restart. Not for the CRDT theory itself; see design-conflict-free-replicated-data.
license: MIT
metadata:
  subcategory: realtime
  technologies: yjs, websocket, postgresql, nodejs
  stage: implement
  level: senior
  environment: backend service
  tools: sql client, websocket client
  outputs: sync server, update log with snapshots, convergence tests
  related: design-conflict-free-replicated-data, scale-websocket-servers, build-offline-first-mobile-sync, model-rbac-and-abac-authorization
  version: '1.0'
  provenance: original
---

# Build a collaborative editing backend

End state: all replicas converge after any mix of offline edits and server crashes, acknowledged edits survive a restart, and the server decides who may write.

## Decisions

| | CRDT (Yjs, Automerge) | Operational transformation |
|---|---|---|
| Choose when | Offline editing, or no wish to maintain transform functions | A central server is always present and history must be linear |
| Server role | Relay, store, authorise | Orders every operation and transforms it |
| Main cost | Metadata and tombstones; content opaque to SQL | Correct transforms for each operation pair |

If people rarely edit the same field at once, field-level last-writer-wins plus presence is far cheaper than either.

## Workflow

1. **Assign each document to one live room process**, through consistent routing or a lease. Two processes still converge, but double the memory and complicate persistence.
2. **Append first, then broadcast.** Store each binary update in `doc_updates(doc_id, seq, data)` before relaying it. Relaying first shows other people edits that a crash can erase.
3. **Sync by state vector.** The client sends `Y.encodeStateVector(doc)` and the server returns only the difference. The exchange runs both ways, so offline edits reach the server too.
4. **Compact on a threshold** such as 500 updates: load them into a `Y.Doc`, write `Y.encodeStateAsUpdate(doc)` as a snapshot, and delete the covered rows in the same transaction. `Y.mergeUpdates` is cheaper but does not garbage-collect deleted content.
5. **Authorise per message.** Check read access on join. For viewers, drop incoming updates on the server; an editor set to read-only in the browser is not a control. Close the room connection when access is revoked.
6. **Keep awareness ephemeral.** Cursors and names go through the awareness protocol, never into the document, where they would persist forever.
7. **Project to JSON or text** after edits settle, for search, previews and exports. Never load the projection back as the source of truth.

## Pitfalls

- **Content appears twice.** Each client, or the server after a cache miss, initialised the document from the same HTML or JSON. Those inserts are distinct operations, so the merge keeps both. Seed once on the server and distribute the resulting update.
- **Restoring an old version by applying its snapshot** does nothing, because the current state already contains it. Produce a new edit that changes the content back.
- **Editor schema changes delete content.** The ProseMirror binding removes nodes its local schema cannot represent, so an outdated tab can erase a new block type for everyone. Send a schema version at join and refuse older clients.
- **Reusing a persisted `clientID`** in two live sessions creates conflicting operation ids and corrupts the document.
- **Mixing `encodeStateAsUpdate` and the V2 encoding** in one log. They are not interchangeable; tag rows with the format.
- **A valid update can be semantically invalid**, such as an empty title. The CRDT guarantees agreement, not business rules. Repair with a follow-up server edit.

## Verify

- Three headless clients make random edits with random disconnects for 10,000 operations. Final encoded content is equal, and equals a document rebuilt from the database alone.
- Kill the room process right after a client receives its acknowledgement. The edit is there after reload.
- A viewer sends a hand-made update over the socket. Neither storage nor peers change.
- Track snapshot bytes against visible text size for your busiest documents over a week. A ratio that keeps rising means compaction is not collecting.

## References

- [Yjs document updates](https://docs.yjs.dev/api/document-updates)
- [Yjs awareness and presence](https://docs.yjs.dev/getting-started/adding-awareness)
- [y-protocols: sync and awareness](https://github.com/yjs/y-protocols)
