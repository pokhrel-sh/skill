---
name: build-document-based-app-persistence
description: Save user documents atomically with autosave, crash recovery, external-change detection and a file format that can evolve. Use when files end up empty or half-written after a crash, saves drop permissions or tags, two windows overwrite each other, cloud-synced documents fork into conflicts, or an old version corrupts a newer file.
license: MIT
metadata:
  subcategory: quality
  technologies: appkit, win32, qt, electron, sqlite
  stage: implement
  level: senior
  environment: windows, macos, linux
  tools: none
  outputs: save pipeline, recovery store, format versioning policy, fault tests
  related: write-crash-consistent-files, design-binary-serialization-formats, use-sqlite-in-production, build-appkit-swiftui-mac-applications, recover-corrupted-application-state
  version: '1.0'
  provenance: original
---

# Build document-based app persistence

End state: at every instant the disk holds either the previous complete document or the new one, unsaved work survives a crash, and no other writer's changes are silently overwritten.

## Decisions

| Format | Choose when | Watch for |
|---|---|---|
| Single text or JSON file | Small documents, users want diffs | Whole-file rewrite on each save |
| ZIP container with parts | Embedded media, interoperability | Must rewrite the archive; store media uncompressed |
| SQLite database | Large documents, partial updates, undo history | WAL side files are left behind when a user copies the document |
| Folder or macOS package | Many large assets, version control | Other systems and mail clients see a plain folder |

For SQLite documents use a rollback journal (`journal_mode=DELETE`), or checkpoint and switch back before close. A user who copies only the main file of a WAL database gets a document without the latest edits.

## Workflow

1. **Save through a sibling temporary file.** Write it in the same directory (rename is atomic only within a file system), flush to stable storage, then replace.
   - Windows: `ReplaceFileW`, which carries over the original's ACLs, attributes and creation time.
   - macOS: `NSDocument`, or `FileManager.replaceItemAt`, which preserves metadata. A bare `rename` loses extended attributes and Finder tags.
   - Linux: `fsync` file, `rename`, `fsync` directory, after copying mode and ownership.
2. **Resolve symlinks first**, then replace the target. Otherwise the save turns the user's link into a regular file.
3. **Separate autosave from save.** Write recovery data to an application directory every few seconds of activity and never over the user's file, unless you adopt the macOS autosave-in-place model with its version history.
4. **Name recovery files by document identity and process.** At launch look for entries whose owner is dead, and offer them beside the saved version with both timestamps. Delete one only after a successful save or an explicit discard.
5. **Detect external change before writing.** Store size, modification time and a content hash at load. When metadata differs, compare the hash, since sync clients touch files without changing them. On a true difference offer Reload, Save As or a merge.
6. **Version the format with two numbers**: the writer's version and the minimum reader version. Refuse with an upgrade message if the reader is too old. Preserve unknown fields on round trip so that an older app does not strip a colleague's data.
7. **Migrate on save rather than on open**, and keep the untouched original as a backup the first time.

## Pitfalls

- **Your own watcher reacting to your own save** causes a reload loop or a false conflict prompt. Compare the event with the hash you just wrote.
- **`fsync` on macOS does not flush the drive cache.** Use `F_FULLFSYNC` for explicit saves; it is slow, so not for each autosave.
- **Autosaving into a synced folder** uploads every few seconds and maximises conflicts. Keep recovery data local.
- **Antivirus or indexers holding the file on Windows** make replacement fail with a sharing violation. Retry for a second or two before showing an error, and keep the temporary file if it still fails.
- **Reporting "Saved" when the write was only queued.** Clear the modified marker in the completion callback.
- **Hard links and replace-by-rename**: other links continue to hold the old content. Write in place only if you detect a link count above one, after taking a backup.

## Verify

- Kill the process at random points during 1,000 saves. Every resulting file opens and equals the old or the new version.
- Fill the volume so that saving fails. The original is intact and the user sees the reason.
- Edit the same document from a second program and save in yours: the conflict prompt appears.
- Save over a file with custom permissions and tags and compare metadata before and after.
- Open a file from version N+1 in version N, save it, and confirm in N+1 that nothing is missing.

## References

- [ReplaceFileW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-replacefilew)
- [NSDocument](https://developer.apple.com/documentation/appkit/nsdocument)
- [SQLite as an application file format](https://www.sqlite.org/appfileformat.html)
- [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html)
