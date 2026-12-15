# Azure MySQL to Databricks on AWS

This pilot measures cost and freshness for an append-only workload. It does not test updates or deletes.

See the [ingestion cost comparison](costs/README.md) for modeled hourly and daily costs, public price screenshots, billing queries and a reproducible Python calculator.

## Source

1. Use a dedicated MySQL 8 Flexible Server with TLS, row binlogs and retention exceeding the longest recovery interval. Apply schema.sql in a new empty database. Give the writer INSERT on orders and INSERT, SELECT, UPDATE on load_log. Use separate connector identities with the required replication grants. Restrict network access to the actual connector and writer egress addresses.
2. Deploy function/ as the root of a Node 22 Azure Functions v4 app with dependencies installed and AzureWebJobsStorage configured. Supply MYSQL_HOST (FQDN), MYSQL_DATABASE, MYSQL_USER, MYSQL_PASSWORD (use a protected app setting or Key Vault reference) and START_UTC (future whole hour such as 2030-01-01T00:00:00Z). Keep ROWS_PER_HOUR at 10000 for check.sql. Run node --test workload.test.js for offline checks.
3. Before arming the timer, finish empty initial syncs. Ingest only orders. Each hour commits 10,000 rows in one transaction. Duplicate ticks are ignored. Missing hours remain visible in load_log and invalidate a full run. Use a fresh database for each run. After 72 batches expect 720,000 unique IDs. The timer stops writing after 72 hours. It does not shut down infrastructure.

## Comparison

Use a distinct target for each method and schedule. Compare Lakeflow Connect integrated binlog CDC, query-based ingestion with id as cursor, and Fivetran binlog replication. Record actual compute, node types, worker counts, plan and SQL auto-stop. Schedule hourly and daily reads ten minutes after the last write of each interval. Label continuous pipelines and fixed interval polling separately. Keep up to one final catch-up interval and include its cost.

Use load_log.finished_utc as a pre-commit proxy. Record the first Delta version containing each complete batch and its commit time. Report lag separately from execution duration. Run check.sql after draining. Compare payload hashes against source if byte-level validation is required.

## Cost

Run cost.sql per dedicated resource after billing settles. Missing rows or prices are unknown. Reconcile with workspace billing, including any classic cluster usage without a pipeline ID. Add classic VM and disk costs separately. For Fivetran include destination warehouse cost plus the production quote for monthly active rows, separate from trial charges. At this rate a 30-day month has 7.2 million new keys. Report shared source and generator charges separately. Exclude network charges consistently. Do not extrapolate trial discounts.

Stop continuous pipelines, pause schedules and Fivetran connections, stop the warehouse and disable the timer after capture. Export evidence before removing dedicated infrastructure. Preserve the [reusable storage stack](../infra/aws/README.md) and any shared Unity Catalog objects. See [preflight results](preflight-results.md) for the setup observations and price assumptions.
