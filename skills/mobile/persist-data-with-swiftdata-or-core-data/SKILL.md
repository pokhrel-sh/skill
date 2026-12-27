---
name: persist-data-with-swiftdata-or-core-data
description: Choose between SwiftData and Core Data and set up models, background writes and versioned migrations that keep existing users' data. Use when an update crashes with "Cannot use staged migration with an unknown model version" or "The model used to open the store is incompatible", imports freeze the UI, or saves vanish. Not for conflict handling with a server; see build-offline-first-mobile-sync.
license: MIT
metadata:
  subcategory: ios
  technologies: swift, swiftdata, core data, cloudkit
  stage: implement
  level: senior
  environment: ios
  tools: xcode, sqlite3
  outputs: versioned schema, migration plan, migration test with old stores
  related: build-offline-first-mobile-sync, adopt-swift-strict-concurrency, use-sqlite-in-production, migrate-android-room-databases
  version: '1.0'
  provenance: original
---

# Persist data with SwiftData or Core Data

End state: the store opens on every shipped version's data, heavy writes stay off the main thread, and a failed open never deletes user data.

## Decisions

Choose SwiftData when the minimum is iOS 17 or later, the UI is SwiftUI and models are moderate. Keep or choose Core Data when you need any of these: `NSFetchedResultsController`, batch insert and update at scale, abstract mapping models, CloudKit sharing or public databases, or older systems. Both can open the same SQLite file if entity names and attributes match, so adoption can be gradual.

iOS 27 adds sectioned `@Query`, `ResultsObserver` for non-view code and `HistoryObserver` for remote changes. Check your deployment target before designing around them.

## Workflow

1. **Version the schema in the first release.** Define `VersionedSchema` types and a `SchemaMigrationPlan` even with one version. A store created from bare models has no known version, and the first staged migration then fails with the "unknown model version" error.
2. **Classify each change.** Adding an optional or defaulted attribute, or renaming with `@Attribute(originalName:)`, is lightweight. Splitting, merging, deduplicating before adding `.unique`, or changing a type needs `.custom` with `willMigrate` or `didMigrate`.
3. **Freeze old versions.** Copy the model types into the old schema's namespace. If `V1` refers to the live classes, both versions hash the same and no migration runs.
4. **Write in the background** with a `@ModelActor`, and create it off the main actor. An actor constructed from a view has been seen to keep its context work on the main thread, so confirm the thread in a Time Profiler trace.
5. **Pass `PersistentIdentifier` or `NSManagedObjectID` between contexts**, never model objects.
6. **Save explicitly** after imports and before suspension. SwiftData autosave covers the main context only, at times you do not control.
7. **Batch imports**: save and drop the context every few hundred rows to cap memory.

## Pitfalls

- **Catching a failed open by deleting the store** turns a fixable bug into permanent loss. Move the files aside, open an empty store, report the error and keep the original for recovery.
- **Copying only the `.sqlite` file.** Recent commits live in the `-wal` file beside it. Move all three files, or use `replacePersistentStore`.
- **CloudKit mirroring restricts models**: no unique constraints, every attribute optional or defaulted, every relationship optional. Deployed production CloudKit schemas only grow, so fields cannot be renamed or removed later.
- **App and extension on different versions.** A widget opening the store first may run the migration inside its small time and memory limits. Migrate in the app and let extensions tolerate failure.
- **Predicates over computed properties** compile and then fail at runtime; filter on stored attributes.

## Verify

- Keep a store file from every released version in the test bundle. For each, copy it, open it with the current plan, and assert row counts and one transformed value.
- Run with `-com.apple.CoreData.ConcurrencyDebug 1` to trap cross-queue access and `-com.apple.CoreData.SQLDebug 1` to see queries.
- Install the App Store build, add data, then update over it. A clean install proves nothing about migration.
- Kill the app halfway through a large migration and relaunch.

## Rollback

Downgrades cannot read a migrated store. Copy it before a custom migration, delete the copy after one stable release, and ship schema changes under a phased release so you can pause.

## References

- [SchemaMigrationPlan](https://developer.apple.com/documentation/swiftdata/schemamigrationplan)
- [SwiftData updates](https://developer.apple.com/documentation/updates/swiftdata)
- [Migrating your data model automatically](https://developer.apple.com/documentation/coredata/migrating-your-data-model-automatically)
