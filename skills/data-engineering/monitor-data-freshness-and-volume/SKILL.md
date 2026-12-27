---
name: monitor-data-freshness-and-volume
description: Detect late, missing, partial and duplicated data loads with freshness targets, seasonal volume checks and alerts that name an owner. Use when stakeholders notice stale dashboards first, when a job is green but loaded nothing, when table modified times mislead, or when dbt source freshness is noisy. Not for row-level rules; see validate-data-quality-with-expectations.
license: MIT
metadata:
  subcategory: governance
  technologies: sql, dbt, airflow
  stage: operate
  level: mid
  environment: data warehouse
  tools: sql client, dbt
  outputs: freshness targets, volume check, alert routing
  related: validate-data-quality-with-expectations, define-slis-and-slos, eliminate-alert-fatigue, track-data-lineage, author-reliable-airflow-dags
  version: '1.0'
  provenance: original
---

# Monitor data freshness and volume

End state: for each table people depend on, the team learns about late or incomplete data before the consumer does, and receives one alert per cause.

## Workflow

1. **Set targets from use, not from the schedule.** "The 09:00 meeting needs yesterday complete by 08:30" is a target. "The job runs at 02:00" is not. Cover the 10-20 published tables first.
2. **Measure three times separately:**
   - *Event age*: `now() - max(event_time)`. Shows source problems.
   - *Load age*: `now() - max(loaded_at)`. Shows pipeline problems.
   - *Completeness*: rows for a period compared with the expected number. Shows partial loads.
3. **Check the data itself, from outside the pipeline.** A monitor that runs as the last task of the job is silent when the job never starts.
4. **Configure dbt sources**, for example:

   ```yaml
   sources:
     - name: shop
       config:
         loaded_at_field: _loaded_at
         freshness:
           warn_after: {count: 6, period: hour}
           error_after: {count: 12, period: hour}
           filter: "_loaded_at >= current_date - 2"
       tables:
         - name: orders
         - name: country_codes
           config:
             freshness: null
   ```

   Run `dbt source freshness` as its own scheduled job. In dbt v2, `dbt freshness` covers models as well.
5. **Compare volume with the same weekday:**

   ```sql
   WITH daily AS (
     SELECT load_date, count(*) AS n
     FROM orders WHERE load_date >= current_date - 57
     GROUP BY load_date
   )
   SELECT t.load_date, t.n,
          percentile_cont(0.5) WITHIN GROUP (ORDER BY h.n) AS typical
   FROM daily t JOIN daily h
     ON h.load_date < t.load_date
    AND extract(dow FROM h.load_date) = extract(dow FROM t.load_date)
   WHERE t.load_date = current_date - 1
   GROUP BY t.load_date, t.n
   HAVING t.n < 0.6 * percentile_cont(0.5) WITHIN GROUP (ORDER BY h.n)
       OR t.n > 1.8 * percentile_cont(0.5) WITHIN GROUP (ORDER BY h.n);
   ```

   The median ignores past incidents, which would distort a mean. Tune the limits on history before switching on alerts.
6. **Send alerts to the owner of the earliest late table**, and suppress those of its descendants.

## Pitfalls

- **Zero rows yesterday returns no row at all** in the query above, so nothing fires. Join from a calendar, or treat an empty result for a required date as failure.
- **"Last modified" metadata is not freshness.** Snowflake's `LAST_ALTERED` changes on DDL and background maintenance. An Iceberg table gets new snapshots from compaction. An empty load may also update it.
- **`max(event_time)` can be in the future** because of one bad clock, which makes the table look fresh for months. Ignore values beyond now.
- **One fast partition hides stopped ones.** A global maximum is fresh while one region has stopped. Check per source or tenant where that matters.
- **Quiet sources look broken.** Use business calendars, or emit a heartbeat row, to separate "no sales on Sunday" from "no data".
- **Late data changes completeness.** Judge a day after the delay at which 99% of rows normally arrive.

## Verify

- Pause one source in staging. The alert arrives within the target and names the right table and owner.
- Load half a day. The volume alert fires although freshness is good.
- Replay 60 past days through the rules, and count true and false alerts. Adjust until false ones are rare enough that people respond.
- Track how incidents were found. The share reported by consumers should fall.

## References

- [dbt source freshness](https://docs.getdbt.com/docs/deploy/source-freshness)
- [dbt freshness configuration](https://docs.getdbt.com/reference/resource-configs/freshness)
- [Snowflake TABLES view, LAST_ALTERED notes](https://docs.snowflake.com/en/sql-reference/info-schema/tables)
- [Google SRE workbook: data processing pipelines](https://sre.google/workbook/data-processing/)
