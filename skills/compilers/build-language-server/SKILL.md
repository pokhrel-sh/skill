---
name: build-language-server
description: Implement a Language Server Protocol server with correct positions, document sync, cancellation and incremental analysis. Use when completions or squiggles land a few characters off, when the server falls behind while typing, when the editor reports the server crashed on start, or when one parser should power VS Code, Neovim and others. Not for grammars used only for highlighting; see write-tree-sitter-grammars.
license: MIT
metadata:
  subcategory: tooling
  technologies: lsp, json-rpc, typescript, rust
  stage: implement
  level: senior
  environment: any
  tools: editor lsp log
  outputs: language server, protocol tests, latency measurements
  related: implement-parser-error-recovery, write-tree-sitter-grammars, design-ast-and-visitors, write-static-analysis-rules
  version: '1.0'
  provenance: original
---

# Build a language server

End state: a server that answers from a consistent snapshot, stays responsive during typing, and maps positions exactly for any Unicode text.

## Workflow

1. **Fix positions first.** Offsets count UTF-16 code units unless both sides agree otherwise. Since 3.17 the client may offer `general.positionEncodings`; return `positionEncoding` in your capabilities to choose `utf-8`, and keep the UTF-16 path, since every client must support it and some support nothing else.
2. **Implement the lifecycle exactly**: `initialize`, `initialized`, `shutdown`, `exit`. The exit code is 0 only when `shutdown` came first, and 1 otherwise.
3. **Keep documents in memory from `didOpen` on.** The editor's buffer is the truth until `didClose`; reading the file from disk gives stale results.
4. **Apply incremental changes in array order.** Each range in `contentChanges` refers to the state after the previous change, not to the original document.
5. **Analyse immutable snapshots.** The main loop applies edits and hands workers a versioned snapshot. When an edit arrives, cancel the work on older ones.
6. **Make the parser produce a tree for broken code.** While someone types, the file is invalid most of the time, and completion is requested precisely then.
7. **Ship features in this order**: diagnostics, go to definition, hover, completion, references, rename. Rename depends on the correctness of all the others.

## Rules that are easy to miss

- `Content-Length` counts bytes, not characters.
- With stdio transport, a stray `print` to stdout corrupts the stream. Send logs to stderr or `window/logMessage`.
- A cancelled request still needs a response: error `RequestCancelled` (-32800), or a partial result.
- If the answer became invalid because of an edit, reply `ContentModified` (-32801), which clients normally keep silent.
- Diagnostics are replaced per file as a whole. Publish an empty array to clear them, including for deleted files.
- Do not register a capability you half support. Clients route requests by it, and users see a broken feature instead of a fallback.

## Pitfalls

- **Debouncing everything.** Delay only diagnostics (100 to 300 ms is a usual starting point). Completion must answer at once from the last good snapshot.
- **Re-analysing the workspace per keystroke.** Split analysis so that an edit inside a function body cannot invalidate exported signatures. That one boundary removes most of the work.
- **Paths as strings.** URIs arrive percent-encoded, with editor-specific drive letter case on Windows. Normalise once at the edge.
- **Watching files yourself.** Ask the client through `workspace/didChangeWatchedFiles`; it already respects its own exclusions.

## Verify

- Protocol tests drive the server over real stdio with a scripted client, including text such as `a𐐀b`, where the last letter is at character 3 in UTF-16.
- Replay a recorded typing session and report p50 and p95 for completion, plus the lag between the last edit and its diagnostics.
- Property test: after random incremental edits, the server's text equals the client's.
- Leave it open for an hour on a large workspace and check that memory levels off.
- Try two editors. VS Code tolerates mistakes that Neovim exposes, and the reverse.

## References

- [Language Server Protocol 3.17 specification](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/)
- [VS Code language server extension guide](https://code.visualstudio.com/api/language-extensions/language-server-extension-guide)
- [rust-analyzer architecture](https://rust-analyzer.github.io/book/contributing/architecture.html)
