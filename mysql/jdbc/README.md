# MySQL to Delta with Spark JDBC

Run [ingest.py](ingest.py) as a Databricks notebook task. Both modes use one JDBC partition, the same source filter and an insert-only Delta merge. The [writer](../function/workload.js) must commit whole 10,000-row batches in increasing ID order, starting at 1. This test misses updates, deletes and late inserts below the watermark. It measures incremental polling.

Use the [Databricks bundle guide](BUNDLE.md) to manage three jobs per workspace, bind existing jobs and run one-off baselines. All schedules start paused.

## Set up the two readers

Use a read-only MySQL user `bench_jdbc` with SELECT on `benchmarklabs.orders`. Pin the same Connector/J version on both compute types. Verify network access, server CA trust and host identity. Keep job parameter editing, run overrides, notebook changes and secret access restricted to trusted operators. The classic host widget determines where the reader authenticates.

- **Serverless** uses a [Unity Catalog JDBC connection](https://docs.databricks.com/aws/en/connect/jdbc-connection) of type `JDBC`. In Catalog Explorer configure static credentials, a Java dependency such as `com.mysql:mysql-connector-j:9.5.0`, and `externalOptionsAllowList` of `query,dbtable`. Grant the run principal USE CONNECTION. Set the URL to the template below after substituting the source hostname. The MySQL connection for Lakeflow Connect is separate.
- **Classic** uses an ephemeral Azure job cluster with one driver and two fixed workers. Select the smallest compatible node types, record their SKUs and install the pinned driver as a task dependency. Store the reader password under key `mysql-reader` in scope `benchmarklabs-mysql`. The notebook builds the URL and retrieves the secret at run time.

```text
jdbc:mysql://<server>.mysql.database.azure.com:3306/benchmarklabs?sslMode=VERIFY_IDENTITY&connectionTimeZone=UTC&forceConnectionTimeZoneToSession=true&useCursorFetch=true&defaultFetchSize=1000
```

## Run one job per compute type and schedule

Precreate a dedicated schema per case and grant the job permission to use the catalog and schema, create the table and read and modify it. Use one writer per table, maximum concurrent runs of one and no automatic retries during measurement. Pin the source revision. Use simple identifiers containing letters, underscores and digits, beginning with a letter or underscore.

Example task parameters for two hourly baselines follow.

```json
{"variant":"serverless","target_catalog":"lab","target_schema":"jdbc_serverless_hourly","connection":"mysql_jdbc","phase":"baseline"}
```

```json
{"variant":"classic","target_catalog":"lab","target_schema":"jdbc_classic_hourly","host":"<server>.mysql.database.azure.com","phase":"baseline"}
```

1. Seed each empty target using `phase=baseline`. Check the returned batch IDs and last ID against the source before measuring. Report initial copy time and cost separately.
2. Change only `phase` to `measured` for subsequent runs. The optional `read_option` defaults to `query`. The alternative `dbtable` wraps the same filter as a subquery. Keep the choice fixed across cases.
3. For daily and two-hour polling tests, repeat with fresh schemas ending in `_daily` and `_fast2h`. Schedule individual daily runs and use the bounded polling mode below for the two-hour case. Record actual poll times, skipped runs and empty polls. An hourly source only provides a few freshness observations over two hours.
4. Tag jobs, serverless usage policies and classic clusters where supported with the case name. Keep a mapping of workspace, job and run IDs to cases. Reconcile job DBUs in `system.billing.usage` by workspace and job IDs, plus classic VM charges. Pipeline and warehouse filters alone omit job compute.

## Bound the fast polling case

For `jdbc_serverless_fast2h` and `jdbc_classic_fast2h`, run the baseline once as usual. Then launch one warm notebook task per schema with `phase=measured` and the same `window_start_utc` in the form `YYYY-MM-DDTHH:MM:00+00:00` or `YYYY-MM-DDTHH:MM:00Z`. Leave this widget empty for ordinary hourly and daily runs.

The notebook can wait up to 15 minutes before the start. It schedules up to 120 sequential polls on UTC minute marks, skipping missed marks after startup or slow reads. It never starts a poll at or after the two-hour deadline. An in-flight query can finish later. Set an independent job timeout for stuck queries. A late invocation after the window returns zero polls. A measured fast case with a missing or invalid start fails before reading.

The task prints each poll's JSON with its scheduled minute. Save the task output along with the compact exit summary of polls, skipped marks, empty polls, rows and aggregate read-and-merge time. Include warm idle time in billed compute.

## Read the evidence

Each single run returns JSON with UTC timestamps, old and new watermarks and per-batch counts, sums in cents and payload bytes. `jdbc_and_merge_seconds` covers reader setup through the merge. `to_merge_seconds` also includes initialization and the watermark lookup. Cleanup and validation are timed separately. Include scheduler delay, startup and teardown from job records when computing end-to-end time and cost.

The target's maximum ID is the cursor. A retry after commit reads only newer rows. If validation fails after commit, pause the job and inspect the Delta history and source before resuming. A retry cannot reconstruct a lost run report. Check the last batch against the source separately because a missing final batch can look like an empty poll.

Run `python -m unittest discover -s mysql/jdbc -v` from the repository root with Python 3.9+. The offline tests use SQLite and a simulated merge. Live compute, permissions, TLS and driver compatibility require a separate baseline on each platform.
