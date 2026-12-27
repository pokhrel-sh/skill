---
name: migrate-android-room-databases
description: Change a Room schema or move from Room 2 to Room 3 without losing user data. Use when an update crashes with "Room cannot verify the data integrity", "A migration from X to Y was required but not found", or "Migration didn't properly handle", or when someone proposes fallbackToDestructiveMigration. Not for server databases; see design-postgresql-online-schema-migrations.
license: MIT
metadata:
  subcategory: android
  technologies: kotlin, android, room, sqlite
  stage: migrate
  level: mid
  environment: android
  tools: room testing, adb, sqlite3
  outputs: exported schemas, migrations, migration tests
  related: persist-data-with-swiftdata-or-core-data, use-sqlite-in-production, build-offline-first-mobile-sync, share-logic-with-kotlin-multiplatform
  version: '1.0'
  provenance: original
---

# Migrate Android Room databases

End state: any shipped version upgrades to the latest one with data intact, proven by tests that run against exported schemas.

## Discover

- Are schema JSON files exported and committed for each released version? Without the old file you cannot test, or auto-migrate, from that version. If one is missing, check out the release tag, enable export and generate it.
- Which version numbers are in users' hands? Compare the database version in each release tag, not only the last.
- `grep -rn "fallbackToDestructiveMigration" .` and find out whether anyone chose it knowingly.

## Workflow

1. Enable export with the Gradle plugin, `room { schemaDirectory("$projectDir/schemas") }` in Room 2 or the `room3` block in Room 3, and commit the output.
2. Change the entity and increase `version` in the same commit. "Cannot verify the data integrity" means the identity hash changed without a version bump.
3. **Prefer `@AutoMigration`** for added tables and columns. Renames and deletions need an `AutoMigrationSpec` with `@RenameColumn` or `@DeleteColumn`; otherwise the build fails rather than guessing.
4. **Write SQL by hand** for type changes, splits and constraints. SQLite cannot alter most column properties, so rebuild: create the new table, copy, drop the old one, rename, then recreate indexes and triggers.

   ```sql
   CREATE TABLE note_new (id TEXT NOT NULL PRIMARY KEY, body TEXT NOT NULL DEFAULT '');
   INSERT INTO note_new (id, body) SELECT id, COALESCE(body, '') FROM note;
   DROP TABLE note;
   ALTER TABLE note_new RENAME TO note;
   CREATE INDEX index_note_body ON note (body);
   ```

5. Copy the `CREATE` statements from the exported JSON instead of typing them. Room compares types, nullability, defaults, index names and foreign keys exactly.
6. Match defaults: `ALTER TABLE ... ADD COLUMN x INTEGER NOT NULL DEFAULT 0` requires `@ColumnInfo(defaultValue = "0")` on the entity. A Kotlin default value does not count.

## Moving to Room 3

Room 3 is a new artifact and package, `androidx.room3`, so it can coexist with the Room 2 that WorkManager brings in. It requires KSP, generates Kotlin only, makes all operations suspending, and needs an explicit `SQLiteDriver`. `SupportSQLite` types and `Cursor` queries are gone unless you add the wrapper artifact. Move to the driver API on Room 2.7 or later first, then change packages in a separate commit with no schema change.

## Pitfalls

- **DAOs in migrations** compile against the newest schema and break when a later version changes it. Use raw SQL only.
- **Foreign keys and table rebuilds.** Dropping a parent table can cascade deletes when enforcement is on. Check `PRAGMA foreign_key_check` after the rebuild and compare child counts.
- **Long migrations block the first query**, which often sits on the launch path. Backfill large tables afterwards in WorkManager.
- **Destructive fallback also covers gaps you did not foresee**, including downgrades if configured. Restrict it to disposable caches in their own database file.
- **Copying the database without `-wal`** loses recent commits when you pull a file for debugging.

## Verify

- Use `MigrationTestHelper`: create the old version, insert rows with SQL (nulls, long text, orphans), run the migration, then assert content as well as schema.
- Add one test that goes from the oldest supported version to the latest through every migration.
- Install the previous store build, create data, then `adb install -r` the new one.
- Time the migration on a slow device with a database at the 99th percentile of real size.

## References

- [Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Room 3 release notes](https://developer.android.com/jetpack/androidx/releases/room3)
- [SQLite ALTER TABLE](https://www.sqlite.org/lang_altertable.html)
