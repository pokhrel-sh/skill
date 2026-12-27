---
name: author-reliable-airflow-dags
description: Write and fix Apache Airflow 3 DAGs with correct intervals, retries, timeouts, sensors and failure visibility. Use when tasks load zero rows after an Airflow 2 to 3 upgrade, when a failed DAG shows green, when sensors block all slots, when DAG parsing is slow, or when tasks hang for hours. Not for historical reruns; see backfill-data-pipelines.
license: MIT
metadata:
  subcategory: pipelines
  technologies: airflow, python
  stage: implement
  level: mid
  environment: airflow
  tools: airflow cli
  outputs: DAG file, parse test, timeout and retry policy, deadline alert
  related: design-idempotent-batch-pipelines, backfill-data-pipelines, orchestrate-assets-with-dagster, schedule-distributed-cron-jobs, monitor-data-freshness-and-volume
  version: '1.0'
  provenance: original
---

# Author reliable Airflow DAGs

End state: each run processes a stated interval, fails loudly, cannot hang forever, and can be cleared and rerun. Behaviour below was checked against Airflow 3.4. Run `airflow version` first, since several defaults changed between 2 and 3.

## Workflow

1. **Choose the timetable explicitly.** In Airflow 3, `schedule="@daily"` or a cron string uses `CronTriggerTimetable`, where `data_interval_start` equals `data_interval_end`. A query over `[data_interval_start, data_interval_end)` then returns nothing and succeeds. If tasks read a window, say so:

   ```python
   from datetime import timedelta
   import pendulum
   from airflow.sdk import dag, task
   from airflow.timetables.interval import CronDataIntervalTimetable

   @dag(
       schedule=CronDataIntervalTimetable("0 2 * * *", timezone="UTC"),
       start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
       catchup=False,
       max_active_runs=1,
       dagrun_timeout=timedelta(hours=4),
       default_args={
           "retries": 3,
           "retry_delay": timedelta(minutes=5),
           "retry_exponential_backoff": True,
           "execution_timeout": timedelta(hours=1),
       },
   )
   def load_orders():
       @task
       def extract(data_interval_start=None, data_interval_end=None):
           return f"raw/orders/{data_interval_start:%Y-%m-%d}/"

       extract()

   load_orders()
   ```

2. **Set `retries` and `execution_timeout`.** Out of the box a task has no retries and no time limit.
3. **Keep module level cheap.** The DAG processor reparses files continuously, so database calls, `Variable.get()` and heavy imports at the top of the file run all day. Put them inside tasks or use Jinja templates.
4. **Wait without holding a slot.** Use deferrable operators, or `mode="reschedule"` for sensors with long waits. The default `poke` mode occupies a worker slot the entire time.
5. **Protect shared systems with pools**, not with `max_active_tasks`, which only limits one DAG.
6. **Pass references, not data.** XCom values are stored in the metadata database. Write to object storage and return the path.
7. **Alert on lateness.** SLAs were removed in Airflow 3. Use `DeadlineAlert`, for example relative to `DeadlineReference.DAGRUN_LOGICAL_DATE`, so a run that never starts is also reported.

## Pitfalls

- **A cleanup task can turn a failed run green.** Run state comes from the leaf tasks. If the last task has `trigger_rule="all_done"` and succeeds, the run succeeds although an upstream task failed. Mark it as a teardown, or add a final `one_failed` watcher task that raises.
- **`create_cron_data_intervals=True` restores Airflow 2 intervals for the whole deployment**, but set it before upgrading. Switching after Airflow 3 runs exist skips one scheduled run.
- **`xcom_pull(key="x")` without `task_ids` now reads only the current task** and returns `None` instead of searching the run.
- **Do not derive the processed date from `data_interval_start` on manual runs.** Use `logical_date`, which itself may be `None` for runs triggered without one.
- **`catchup` is off by default in 3.** A DAG paused for a week resumes at the latest tick and the gap stays empty unless you backfill it.

## Verify

- `airflow dags list-import-errors` is empty, and CI loads the DAG folder and asserts the same.
- `time python dags/load_orders.py` on a worker image is dominated by importing Airflow itself. Compare it with an empty DAG file, and move whatever explains the difference into tasks.
- `airflow dags test load_orders 2026-01-02` processes the expected window. Log the bounds and the row count, and fail on zero rows when zero is impossible.
- Force a middle task to fail and confirm the *run*, not only the task, is red.

## References

- [Upgrading to Airflow 3](https://airflow.apache.org/docs/apache-airflow/stable/installation/upgrading_to_airflow3.html)
- [Airflow best practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)
- [Deadline alerts](https://airflow.apache.org/docs/apache-airflow/stable/howto/deadline-alerts.html)
- [DAG runs and catchup](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html)
