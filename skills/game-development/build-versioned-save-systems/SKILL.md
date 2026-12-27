---
name: build-versioned-save-systems
description: Build game saves that load across versions, survive crashes and power loss, and handle cloud conflicts. Use when a patch breaks old saves, players report corrupted or empty save files, Steam Cloud overwrites newer progress, renamed items disappear, or code uses BinaryFormatter or serialises engine objects directly. Not for general-purpose durable file formats; see write-crash-consistent-files.
license: MIT
metadata:
  subcategory: core-systems
  technologies: any
  stage: implement
  level: mid
  environment: any
  tools: none
  outputs: save schema, migration chain, golden save tests
  related: write-crash-consistent-files, implement-data-driven-game-content, build-inventory-and-item-systems, evolve-dataset-schemas, support-game-modding
  version: '1.0'
  provenance: original
---

# Build versioned save systems

End state: any save ever shipped loads in the current build, killing the process at any instant leaves a loadable file, and a cloud conflict asks the player instead of choosing silently.

## Workflow

1. **Separate the save model from runtime objects.** Define plain save records and map to and from them. Serialising components directly makes every refactor a breaking change.
2. **Reference content by stable string ID** (`item.sword_iron`), never by enum ordinal, array index, asset path or display name. Keep an alias table for renamed and deleted IDs.
3. **Write a header outside the payload**: magic bytes, schema version, game build, save time, play time, payload length and checksum. The load menu reads only this.
4. **Migrate in single steps on raw data**, before mapping to current types:

   ```python
   MIGRATIONS = {1: v1_to_v2, 2: v2_to_v3}

   def upgrade(doc):
       if doc["version"] > CURRENT:
           raise NewerSaveError(doc["version"])
       while doc["version"] < CURRENT:
           old = doc["version"]
           doc = MIGRATIONS[old](doc)
           assert doc["version"] == old + 1
       return doc
   ```

   Migrations work on dictionaries, not on current classes, so later refactors cannot change what an old one does. Never edit one that has shipped.
5. **Replace atomically**: write `slot1.tmp`, flush it to disk, rotate the current file to `slot1.bak`, then rename. On load, fall back to the backup when the checksum fails, and say so.
6. **Snapshot on the main thread, then encode and write on a worker.** Serialising live objects from a worker captures half-updated state.
7. **Keep the original** when migrating, because players roll back versions and betas.

## Decisions

- **Format**: JSON while in development; a compact binary or compressed JSON when files grow past a few megabytes. Avoid `BinaryFormatter`: it allows code execution from a crafted save, and from .NET 9 the built-in implementation throws on use.
- **What to store**: seed plus differences for generated worlds, and full state for physics-heavy ones.
- **When to save**: checkpoints or timed autosave into rotating slots. Block it during death, cutscenes and mid-air states, which create unwinnable saves.
- **Tamper protection**: a keyed hash deters casual edits only. Competitive or purchased items need server storage.

## Pitfalls

- **Zero-byte files after power loss.** Rename without a preceding flush can persist the new name before the data.
- **Overwriting the backup with a corrupt file.** Rotate only after the current file has passed validation.
- **Cloud sync compared by timestamp.** Device clocks are wrong. Store a device ID and a save counter; if neither side descends from the other, show both with play time and location.
- **Settings inside the save.** Resolution and key bindings then follow the player to another machine. Keep them separate and out of cloud sync where hardware-specific.
- **Web builds.** Browser storage is flushed asynchronously, so closing the tab straight after "Saved" can lose it. Show success only once the write has completed.
- **Floats in locale format.** `1,5` from a German system fails to parse elsewhere. Always use the invariant culture.
- **Missing content on load.** Replace an unknown item with a visible placeholder that preserves its ID, not by dropping it.

## Verify

- Keep one golden save from every released version, and load all of them in CI, asserting on specific values.
- Kill the process at random points during 500 saves; each restart loads the new or the previous state.
- Truncate, bit-flip and empty the file. The game offers the backup and never crashes.
- Save, load and save again: the two files are identical apart from the header.
- Load a late-game save and look at the world: doors, quest markers and inventory all match the screenshot taken when saving.

## References

- [How SQLite implements atomic commit](https://sqlite.org/atomiccommit.html)
- [BinaryFormatter security guide](https://learn.microsoft.com/en-us/dotnet/standard/serialization/binaryformatter-security-guide)
- [Steam Cloud](https://partner.steamgames.com/doc/features/cloud)
