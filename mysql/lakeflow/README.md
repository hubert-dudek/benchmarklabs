# MySQL orders with Lakeflow Connect

Three serverless pipelines poll `benchmarklabs.orders` independently. Each writes an `orders` table in its own schema and keeps a separate cursor. The matching job and pipeline share the name `benchmarklabs-mysql-query-<cadence>-<suffix>`.

| Cadence | Destination schema | Scheduled starts in UTC | Job timeout |
| --- | --- | --- | --- |
| hourly | `lakeflow_query_hourly` | 10 minutes past every hour | 900 s |
| daily | `lakeflow_query_daily` | Wednesday through Friday at 15:10 | 900 s |
| fast2h | `lakeflow_query_fast2h` | Every minute from 16:00 through 17:59 on 16 December 2026 only | 300 s |

**All schedules start paused.** Hourly and daily repeat until paused. The fast window allows 120 scheduled starts. A running job blocks another run of that job and queueing is disabled, so some starts may be skipped. A run can finish after the window. Query-based ingestion has no continuous mode.

## Prerequisites

- Use Databricks CLI 1.27.0 or later with an authenticated workspace profile. This bundle uses the direct deployment engine.
- Provide an existing Unity Catalog MySQL connection with read access to [the orders table](../schema.sql). Serverless compute must be able to reach MySQL. Keep credentials in the connection.
- Use a destination catalog with supported managed storage. Unity Catalog Default Storage can produce `ARCLIGHT_NOT_SUPPORTED`. Provision the three destination schemas before deployment. The runtime identity needs `USE CONNECTION`, `USE CATALOG`, `USE SCHEMA` and `CREATE TABLE` for the relevant resources.
- Insert rows in increasing `id` order, including commit order. `APPEND_ONLY` reads IDs above the saved cursor. Late lower IDs, updates and deletes will be missed. The first run includes the existing rows. Measure it separately from incremental runs.

The CLI schema uses `connector_type: QUERY_BASED`. The connection supplies the MySQL type. Omit the `source_type` field that can appear in exported pipeline details.

## Configure and validate

Run these Bash commands from `mysql/lakeflow`. Set the profile and resource names locally.

```bash
export DATABRICKS_CONFIG_PROFILE='<profile>'
export BUNDLE_VAR_catalog='<destination-catalog>'
export BUNDLE_VAR_connection='<mysql-connection>'
databricks bundle validate -t benchmark --strict
```

The default `pilot` tag is `mysql_261214` and the name `suffix` is `20261214`. Override them with `BUNDLE_VAR_pilot` and `BUNDLE_VAR_suffix`. Changing them leaves the destination tables and schedule dates unchanged. Use a separate catalog for an independent replay.

## Bind existing resources before the first deployment

Skip this section for a fresh installation. If the resources already exist, bind each matching pipeline and job to avoid duplicates. Check the workspace, names, schemas and connection first. Export the six IDs locally using the variable names below. Bindings persist in bundle state for this target and deploying identity.

```bash
databricks bundle deployment bind pipeline_hourly "${HOURLY_PIPELINE_ID:?}" -t benchmark
databricks bundle deployment bind pipeline_daily  "${DAILY_PIPELINE_ID:?}"  -t benchmark
databricks bundle deployment bind pipeline_fast2h "${FAST2H_PIPELINE_ID:?}" -t benchmark
databricks bundle deployment bind job_hourly "${HOURLY_JOB_ID:?}" -t benchmark
databricks bundle deployment bind job_daily  "${DAILY_JOB_ID:?}"  -t benchmark
databricks bundle deployment bind job_fast2h "${FAST2H_JOB_ID:?}" -t benchmark
```

The next deployment applies the bundle configuration, including pause states, to bound resources. Review the plan for unexpected creation, replacement or deletion. To stop managing a bound resource while retaining it, use `databricks bundle deployment unbind KEY -t benchmark` before removing its configuration. Destroying a bundle can delete bound resources.

## Deploy and control runs

```bash
databricks bundle plan -t benchmark
# After reviewing the plan
databricks bundle deploy -t benchmark
# Optional manual run while schedules are paused
databricks bundle run job_hourly -t benchmark
```

Each cadence has independent `BUNDLE_VAR_<cadence>_cron` and `BUNDLE_VAR_<cadence>_pause` inputs. Use Quartz expressions. Replace the dated fast window before replaying it on another day. For example, to run the fast window on 23 December 2026, set both variables before planning and deploying again.

```bash
export BUNDLE_VAR_fast2h_cron='0 * 16-17 23 12 ? 2026'
export BUNDLE_VAR_fast2h_pause=UNPAUSED
```

Keep overrides consistent across deployments. Set the applicable pause variables to `PAUSED` and redeploy to stop future triggers. Check active runs separately. Compare the destination and MySQL counts by `batch_id` after the final refresh.

## Optional integrated CDC

[The CDC example](examples/integrated-cdc.yml) creates a separate manual pipeline with `SCD_TYPE_1`, no job and no continuous trigger. To opt in, set `BUNDLE_VAR_cdc_connection` to a replication-enabled MySQL connection, prepare schema `lakeflow_cdc_manual` with `CREATE VOLUME` permission for staging, and add this top-level entry to `databricks.yml` before validating.

```yaml
include:
  - examples/integrated-cdc.yml
```

Integrated CDC requires MySQL binary logging and an extraction stage of at least ten minutes per update. Budget a separate run and report its costs separately from the polling jobs.
