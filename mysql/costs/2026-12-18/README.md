# MySQL pilot results and teardown, 18 December 2026

**The 72-hour test finished.** Azure MySQL generated 72 batches of 10,000 orders. Lakeflow Query and Fivetran each delivered 720,000 unique orders to both the hourly and daily targets. All four copies matched the source row count, distinct keys, batch count and sum of amounts. Every target passed the payload length check. This test covered inserts only.

[Hourly usage](usage_hourly.csv) · [Costs by phase](cost_windows.csv) · [January rebuild](#rebuild-for-january-2027) · [Teardown checks](#teardown-checks)

## What the pilot cost

The main window runs from 15 December 16:00 UTC to 18 December 16:00 UTC, end excluded. The comparison uses effective Oregon rates of $0.35 per DBU for serverless jobs and $0.70 for serverless SQL. All Lakeflow Connect usage fell on the free SKU. Its gross column values the same quantities at the jobs rate. The monthly column scales recurring runs to 720 hourly or 30 daily starts. It excludes initial snapshots and maintenance outside those hours.

| Schedule and observed sample | DBUs | Gross USD | USD after allowance | Modeled compute per 30 days, gross USD |
|---|---:|---:|---:|---:|
| Query, 72 hourly | 11.47669 | 4.01684 | 0 | 40.17 |
| Query, 3 daily | 0.51083 | 0.17879 | 0 | 1.79 |
| Integrated CDC, 2 hourly increments | 4.90286 | 1.71600 | 0 | 617.76 |
| Integrated CDC, 1 daily increment | 2.58365 | 0.90428 | 0 | 27.13 |
| Fivetran destination SQL, hourly | 30.07624 | 21.05337 | 21.05337 | 210.53 |
| Fivetran destination SQL, daily | 2.50430 | 1.75301 | 1.75301 | 17.53 |

**Why hourly CDC was expensive.** Both hourly batches reached Delta within 90 seconds. The managed extractor recorded `minimumRunDurationSeconds = 1200` and ran for 1,200 seconds on each increment. That minimum adds up to eight hours of extraction per day at hourly cadence. The daily increment incurred it once for 240,000 new orders. Independent 300,000-row snapshots brought the hourly and daily totals to 320,000 and 540,000 respectively after their increments. Neither was a full 72-hour CDC run. The two-hour test separately reached 260,000 orders across Query, continuous CDC and Fivetran, including 240,000 already present.

**Fivetran.** Destination history shows 72 hourly and three daily order writes. No INSERT or MERGE failed. The five-minute idle threshold applied to each dedicated warehouse. Daily SQL includes $0.90764 during loads and $0.84537 during separate midnight hours. The monthly projections include that activity. The prior [one-minute model](../fivetran.md) is a different scenario. Before deletion the trial showed 720,000 free monthly active rows on each full connection and 260,000 on the fast test. All six connection records including metadata showed zero paid rows. Month-to-date connection spend was $0.00. A production subscription would be additional.

**Source.** Azure Cost Management showed $0.00858 on the dedicated source group through a partial 18 December, all on the writer's storage. MySQL ran on free meters. The Function showed zero posted cost. The first batch needed recovery. A separate source guard checked later batches.

### Reconcile the extracts

The two CSVs cover the same managed workloads, control jobs and SQL destinations. Use either file for totals. Summing both would count the same usage twice. Each includes setup, monitoring and activity outside the main window since 14 December. The 283 hourly rows total 100.28588 DBUs, $48.60 gross and $27.14 at list after allowances. Other workspace workloads, validation queries, network, storage, vendor fees and Snowflake are outside this subtotal.

1. Match the private pilot resource list to signed rows in `system.billing.usage`. Retain pipeline-only rows alongside update-linked usage. Join the SKU and cloud to `system.billing.list_prices` at the usage time. Use [the billing query](../../cost.sql) as a starting point.
2. Check update hours against `system.lakeflow.pipeline_update_timeline`, job runs and extraction events. Use `system.query.history` to distinguish order writes from metadata and empty periods. An hour can include idle billing.
3. Group by UTC hour, workload and SKU, then by phase. First and last hours in the phase file are inclusive hour starts. Hours may be disjoint. Metering reached 16:00 UTC on 18 December. Four later hourly Query starts and four source guard runs were visible in job history with costs pending. They added no source batches.

### Snowflake Openflow against the original estimate

For the 11 closed hours from 00:00 to 11:00 UTC on 17 December, the [original continuous capture model](../snowflake.md) implies $5.5733 at $2 per credit. The captured account meters show 2.08052781 pool credits and 0.20397248 warehouse credits. This is $4.5690 on the same components, 18.0% below the model. The 22 task records added 0.00465319 credits. Including them gives **$4.5783 gross, 17.9% below the estimate**. Count the shared management pool once. Setup and the separate recovery hour are excluded.

The test used scheduled capture windows. The hourly runtime continued reading during a failed resume state, so the 11 hours mix scheduled and continuously active periods. A retry restored the active state and a later check confirmed suspension. The sample does not establish a stable monthly rate, a daily delivery cost or the final amount paid. [Metering SQL](../openflow-metering.sql) separates warehouse, pool and account coverage. Check serverless task history independently.

## Teardown checks

All checks below occurred on 18 December 2026 UTC. Accounts, existing workspaces, unrelated workloads and reusable storage infrastructure were preserved.

| System | Verified result |
|---|---|
| Azure source, 19:44 | The dedicated resource group no longer existed. The MySQL server and its firewall rules, Function App, consumption plan and storage account were gone. Subscription inventory found zero other matching names. |
| Azure Databricks, 19:45 | Removed the dedicated secret scope and setup notebook. No active runs or pilot jobs or pipelines remained. All listed clusters were terminated and the SQL warehouse was stopped. Existing networking stayed in place. |
| Databricks on AWS, 19:48 | Deleted 8 jobs, 7 pipelines, 3 warehouses, 2 catalogs, 2 MySQL connections, 1 secret scope and 5 deployed notebook copies. Revoked 2 OAuth secrets and retained the identity. Repeat inventory returned zero for each pilot category and active runs. |
| Fivetran, 19:55 | Paused and deleted 3 MySQL and 3 Platform metadata connections. The connections page was empty. Removed 2 of 3 destination profiles. The service requires one to retain the account. The remaining fast-test profile had no connections or transformations, no backing warehouse and no valid destination secret. |
| AWS storage, 19:50 | A paginated read after both catalog drops still found 5,375 objects totaling 2,753,574,889 bytes in the dedicated prefix. No direct purge. The reusable [storage stack](../../../infra/aws/README.md) remains. Access to Cost Explorer was denied. |
| Snowflake | Termination was scheduled for 18:00. Live task history, deployment termination, remaining pools and final credits still need verification in the account. |

**December 19 charges remain possible.** [Unity Catalog retention](https://docs.databricks.com/aws/en/data-governance/unity-catalog/object-storage-lifecycle) can leave billable files after deletion. Compare usage timestamps with posting dates. Check the storage prefix again after retention, reconcile late usage, and verify that Openflow has no running management pool. A stopped runtime alone is insufficient.

## Rebuild for January 2027

1. Reuse the accounts and approved storage foundation. Use a new run prefix, empty catalogs, isolated warehouses and fresh credentials. Recreate the [source and timer](../../README.md#source) and pin a future UTC start. Verify the writer and grant access to the load log for independent validation.
2. Recreate three Databricks SQL Serverless 2X-Small warehouses in Oregon, each with a five-minute idle limit for comparability. Grant the destination identity only the required catalog, schema and SQL permissions. Configure new OAuth credentials. Replace the stale HTTP path and credentials on the retained empty Fivetran profile before reuse.
3. Configure three Databricks destinations using direct connections on port 443, US processing on AWS in us-east-1, UTC, managed tables and volumes, and normal vacuum behavior. Use separate schemas and a fresh MySQL reader with TLS on port 3306. The prior MySQL version was 8.4.11, with BINLOG replication enabled and the GTID cursor disabled. Give each reader a unique replication ID. Select only the orders table.
4. Schedule hourly loads at minute 10 UTC. Run daily at 15:10 UTC after each block of 24 writes. Schedule the two-hour test every minute from 16:00 through 17:59 UTC on the selected test day. Replace every December date restriction. The hourly connection allowed new data and the other two blocked it. Keep the table set fixed. Inspect automatic metadata syncs and verify trial or plan terms before starting.
5. [Recreate Lakeflow](../../lakeflow/README.md) with separate snapshots and increments. Databricks was asked to reduce the hourly minimum to 60 seconds. Confirm the effective value in the event log before starting the new comparison. Record extraction duration, first complete Delta commit, DBUs and workspace allowance. Keep the daily control and December baseline.
6. For Openflow, compare separate healthy, retry and recovery windows. Verify both command history and runtime state. Record control and runtime usage separately. Confirm automatic termination independently before leaving the test unattended.
