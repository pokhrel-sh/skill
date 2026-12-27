---
name: tier-cold-data-to-cheap-storage
description: Move rarely read data to infrequent-access or archive storage based on measured access, with break-even maths and a tested retrieval path. Use when storage cost grows while old data is hardly read, when an archive transition raised the bill, when reads fail with InvalidObjectState, or when choosing between Intelligent-Tiering, Standard-IA and Glacier classes.
license: MIT
metadata:
  subcategory: retention
  technologies: aws s3, glacier, gcs, azure blob, parquet
  stage: optimize
  level: mid
  environment: cloud
  tools: aws cli, athena, s3 storage lens
  outputs: access profile, break-even table, lifecycle rules, restore drill
  related: design-object-storage-keys-and-lifecycles, design-data-retention-and-archival, reduce-cloud-costs-systematically, move-large-datasets-between-stores, partition-large-postgresql-tables
  version: '1.0'
  provenance: original
---

# Tier cold data to cheap storage

End state: data sits in the cheapest class its real access pattern and recovery time allow, savings are positive after request and retrieval charges, and someone has restored from it.

## Workflow

1. **Measure reads by age, not by opinion.** Use server access logs or CloudTrail data events queried by object age, or S3 storage class analysis. For file servers, note that `relatime` updates access times at most about once a day and `noatime` never does.
2. **Take the size histogram.** Small objects decide the outcome:
   - Standard-IA and One Zone-IA bill at least 128 KB and 30 days for each object.
   - Glacier Flexible Retrieval and Deep Archive add about 40 KB of overhead per object, with minimums of 90 and 180 days.
   - Intelligent-Tiering does not monitor or move objects under 128 KB.
3. **Do the break-even sum** for each candidate prefix, using current prices:

   ```text
   monthly saving  = GB x (current rate - target rate)
   one-off cost    = objects / 1000 x transition price
   monthly reads   = GB read x retrieval price + requests
   months to break even = one-off cost / (monthly saving - monthly reads)
   ```

   Ten million 50 KB objects are only 500 GB. The transition requests alone can exceed years of savings.
4. **Match the class to the recovery time someone has agreed to.**

   | Need | Class |
   |---|---|
   | Pattern unknown, objects mostly above 128 KB | Intelligent-Tiering |
   | Read about once a month, immediate access | Standard-IA |
   | Read about once a quarter, immediate access | Glacier Instant Retrieval |
   | Wait 3 to 5 hours, or minutes for a fee | Glacier Flexible Retrieval |
   | Wait 12 hours, or 48 for bulk | Glacier Deep Archive |

5. **Pack small files first** into archives of 100 MB or more, with an index of member offsets stored in a hot class. Verify the packs against the originals before those expire.
6. **Export cold database partitions to Parquet** with row counts and checksums, query them in place, and drop the partition only after a verified read.
7. **Begin with one prefix**, watch a full billing cycle, then widen.

## Pitfalls

- **Default behaviour with small objects.** Since September 2024 lifecycle transitions skip objects below 128 KB unless a size filter says otherwise. Older configurations may still move them, and lose money.
- **Applications see `InvalidObjectState`** on archived objects instead of a slow read. Add a restore request, a pending state and a notification, or keep the class out of paths users can reach.
- **A restore creates a temporary copy** billed at Standard rates for the days you ask for. The object remains archived, and the clock runs even if nobody downloads it.
- **Early deletion is charged** for the remaining minimum period, so do not archive data that another rule expires next month.
- **Scanners and backup tools that read everything** turn a cheap class into the most expensive one. Find them in the logs before transitioning.
- **Metadata moved with the data.** If the index, thumbnails or schema are archived too, nobody can tell what to restore.

## Verify

- The bill for the pilot prefix, including transition, retrieval and request lines, falls after the first month's one-off cost.
- Restore a random 1% sample by the documented route, compare checksums, and record the actual time.
- Ask a data owner to retrieve a specific old record without help from the platform team.
- Inventory by storage class agrees with the rules, and no object below the size threshold sits in an infrequent-access class.

## References

- [S3 storage classes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html)
- [Lifecycle transition considerations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html)
- [Archive retrieval options](https://docs.aws.amazon.com/AmazonS3/latest/userguide/restoring-objects-retrieval-options.html)
