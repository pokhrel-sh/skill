---
name: model-polymorphic-associations
description: Link one table to several parent types with real foreign keys, and replace type-plus-id columns created by Rails, Laravel or Django generic relations. Use when comments, attachments or permissions belong to many entities, when orphaned commentable_id rows appear, or when a join on a type string cannot be constrained.
license: MIT
metadata:
  subcategory: modeling
  technologies: postgresql, mysql, sql
  stage: design
  level: mid
  environment: any
  tools: sql client
  outputs: association schema, integrity constraints, migration from type-id pairs
  related: normalize-relational-schemas, design-postgresql-online-schema-migrations, make-illegal-states-unrepresentable, optimize-django-orm-queries
  version: '1.0'
  provenance: original
---

# Model polymorphic associations

End state: deleting a parent can never leave an orphan, and each child provably has exactly one parent.

## Decisions

| Situation | Design |
|---|---|
| Two to about six parent types, slow to change | **Exclusive arc**: one nullable foreign key per type plus a CHECK |
| Many types sharing behaviour ("anything commentable") | **Supertype table**: each parent shares its ID with a `commentables` row, and children reference only that |
| Children of different types have different columns or volumes | **Separate tables** (`post_comments`, `photo_comments`), unioned on the rare cross-type page |
| Targets live in another service or database | Type-plus-id, accepted knowingly, with an orphan sweep |

The framework default, `commentable_type` plus `commentable_id`, is the last row's design applied to the first row's problem.

## Workflow

1. **Measure the damage first.** For each type value, run an anti-join to count orphans, and list type strings that match no live model. Renamed classes leave those behind.
2. **Exclusive arc in PostgreSQL:**

   ```sql
   ALTER TABLE comments
     ADD COLUMN post_id  bigint REFERENCES posts(id)  ON DELETE CASCADE,
     ADD COLUMN photo_id bigint REFERENCES photos(id) ON DELETE CASCADE,
     ADD CONSTRAINT one_parent CHECK (num_nonnulls(post_id, photo_id) = 1) NOT VALID;
   CREATE INDEX CONCURRENTLY ON comments (post_id)  WHERE post_id  IS NOT NULL;
   CREATE INDEX CONCURRENTLY ON comments (photo_id) WHERE photo_id IS NOT NULL;
   ```

   `NOT VALID` lets old rows wait for the backfill but checks new writes at once, so deploy code that fills the new columns before adding the constraint.
3. **Supertype table**: pin the subtype so that a photo cannot claim a post's row. Give the supertype `UNIQUE (id, kind)`. Each parent carries a constant `kind` column with a CHECK, and references `(id, kind)`.
4. **Backfill** per type in batches, quarantine orphans in a side table, then run `VALIDATE CONSTRAINT`.
5. **Switch reads**, keep writing the old pair for one release, then drop it.

## Pitfalls

- **MySQL rejects this arc with cascades.** Since 8.0.16, a column used by a foreign key's `ON DELETE CASCADE` or `SET NULL` action cannot also appear in a CHECK constraint (error 3823). Use `RESTRICT` with explicit deletes, or choose the supertype design.
- **`ON DELETE SET NULL` contradicts "exactly one parent"**: the parent delete itself fails on the CHECK.
- **Deleting a parent leaves its supertype row behind**, because the foreign key points from subtype to supertype. Delete through the supertype and cascade down, and forbid direct deletes with permissions or a trigger.
- **A composite index on `(type, id)` hides skew.** If 95 percent of rows are one type, the planner may misestimate the rare ones; per-type columns give it separate statistics.
- **Class names stored as data** turn a code refactor into a data migration. Where type strings must remain, map them to stable short codes.
- **Uniqueness needs one index per arm.** `UNIQUE (user_id, post_id, photo_id)` never fires, because one of the columns is always NULL.

## Verify

- Insert a child with zero parents and another with two. Both are refused by the database.
- Delete a parent of every type while another session is inserting a child for it. The insert either commits before the cascade or fails with a foreign key violation.
- Rerun the orphan anti-join after cutover, and once more a week later. The count stays zero.
- Compare plans for "latest 20 comments for this post" with the previous version.

## References

- [PostgreSQL num_nonnulls](https://www.postgresql.org/docs/current/functions-comparison.html)
- [MySQL CHECK constraint restrictions](https://dev.mysql.com/doc/refman/8.4/en/create-table-check-constraints.html)
- [Rails polymorphic associations](https://guides.rubyonrails.org/association_basics.html#polymorphic-associations)
