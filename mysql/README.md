# Managed ingestion from Azure MySQL

This pilot measures cost and freshness for an append-only workload. Lakeflow Connect and Fivetran load Databricks on AWS in Oregon. Snowflake Openflow targets Azure East US. The workload does not test updates or deletes.

The [16 December billing check](costs/databricks-2026-12-16.md) compares 22 matched hours. Lakeflow query used 3.66218092 free DBUs and the Fivetran destination used $6.205083 of SQL at list. The [managed ingestion comparison](costs/README.md) separates measured compute, paid service estimates and modeled CDC and Openflow costs. Later daily and fast usage is pending.

## Source

1. Use a dedicated MySQL 8 Flexible Server with TLS, row binlogs and retention exceeding the longest recovery interval. Apply schema.sql in a new empty database. Give the writer INSERT on orders and INSERT, SELECT, UPDATE on load_log. Use separate connector identities with the required replication grants. Restrict network access to the actual connector and writer egress addresses.
2. Deploy function/ as the root of a Node 22 Azure Functions v4 app with dependencies installed and AzureWebJobsStorage configured. Supply MYSQL_HOST (FQDN), MYSQL_DATABASE, MYSQL_USER, MYSQL_PASSWORD (use a protected app setting or Key Vault reference) and START_UTC (future whole hour such as 2030-01-01T00:00:00Z). Keep ROWS_PER_HOUR at 10000 for check.sql. Run node --test workload.test.js for offline checks.
3. Before arming the timer, finish empty initial syncs. Ingest only orders. Each hour commits 10,000 rows in one transaction. Duplicate ticks are ignored. Missing hours remain visible in load_log and invalidate a full run. Use a fresh database for each run. After 72 batches expect 720,000 unique IDs. The timer stops writing after 72 hours. It does not shut down infrastructure.

## Comparison

Use a separate target for each method and schedule. Compare [Lakeflow Connect](lakeflow/README.md) query-based ingestion with `id` as the cursor, integrated MySQL CDC, [Fivetran](costs/fivetran.md) binlog replication and [Snowflake Openflow](costs/snowflake.md). Record the connector version, compute settings, plan and warehouse idle timeout. Schedule hourly and daily reads ten minutes after the last write of each interval. For Openflow, the cadence controls merges while capture continues. Report continuous capture, fixed-interval polling and any final catch-up separately.

Use `load_log.finished_utc` as a pre-commit proxy. Record the first Delta version or Snowflake query result containing each complete batch and its timestamp. Report lag separately from execution duration. Run [check.sql](check.sql) on Databricks after draining. For the one-batch Openflow test, use [openflow-check.sql](costs/openflow-check.sql) on the source and destination. Compare payload hashes if byte-level validation is required.

## Cost

Use [cost.sql](cost.sql) with the private resource mapping for the AWS snapshot. Adjust the dates and phase boundaries for another window. Use [openflow-metering.sql](costs/openflow-metering.sql) after Snowflake billing settles. Missing rows or prices are unknown. For Lakeflow on classic compute, add VM and disk costs to the pipeline DBUs. For Fivetran, include destination warehouse cost plus the production quote for monthly active rows, separate from trial charges. At this rate a 30-day month has 7.2 million new keys. Report shared source and generator charges separately. Exclude network charges consistently. Do not extrapolate trial discounts.

Export evidence before removing dedicated infrastructure. After capture, stop continuous pipelines, pause schedules and Fivetran connections, suspend dedicated warehouses and disable the timer. Verify termination of any dedicated Openflow deployment after the final drain. Preserve the [reusable storage stack](../infra/aws/README.md) and any shared Unity Catalog objects. See [preflight results](preflight-results.md) for the setup observations and price assumptions.
