# MySQL pilot preflight · 14 December 2026

No timed benchmark has been recorded yet. These are setup observations and estimates. The workload is 10,000 new primary keys per hour, with no updates or deletes.

| Check | Observation |
| --- | --- |
| Azure MySQL Flexible Server | 8.4.11, binary log enabled, ROW format, FULL row images, 604,800 seconds of retention, GTID off, TLS required |
| Starting counts | 0 orders and 0 control batches. The two reader accounts reported the same binary log file and position. |
| Fivetran | Azure MySQL source and Databricks destination passed setup. Only orders selected. Hourly schedule at minute 10 UTC, paused. |
| Lakeflow Connect CDC | Pipeline creation rejected with ARCLIGHT_NOT_SUPPORTED on Unity Catalog Default Storage. Requires a supported storage location. |
| Lakeflow Connect query-based | Pipeline created on the same catalog. Table discovery and the first successful run still need verification. Use id as the incremental cursor. |
| Destination SQL warehouse | Serverless 2X-Small, one cluster, five-minute auto-stop. Oregon list price from system.billing.list_prices was $0.70 per DBU. |

## Paid pricing model

Fivetran's [estimator](https://fivetran.com/pricing-estimator) returned these USD figures for one MySQL connection. These estimates describe paid usage after the trial. An empty initial snapshot isolates incremental activity. The three-day count below assumes that all 720,000 new keys fall in one billing month and that there is no other activity on the connection.

| Unique keys in a billing month | Standard | Enterprise |
| ---: | ---: | ---: |
| 720,000 | $361.39 | $481.39 |
| 7,200,000 (30 days) | $1,195.59 | $1,594.13 |

At 4 DBUs per hour the warehouse costs $2.80 per running hour at list price. Five idle minutes cost about $0.2333. If every sync is separated by a full idle timeout, this component alone adds $7 for 30 nightly runs or $168 for 720 hourly runs. The corresponding Standard subtotals are $1,202.59 and $1,363.59 before active compute or storage. An always-running single cluster would cost $2,016 over 720 hours. Do not add idle time again to billed DBUs. A one-minute polling interval is not a streaming guarantee.

Use the same month and workload for each alternative. Price independently configured connections separately. Record the actual trial charge and the paid estimate in separate columns. Use [cost.sql](cost.sql) with isolated measurement windows that exclude setup queries. Capture the last warehouse shutdown. Check list prices against any contract rates before reporting cash expenditure.

[Trial timing](https://fivetran.com/docs/getting-started/free-trials/account-trial) · [Usage pricing](https://fivetran.com/docs/core-concepts/usage-based-pricing) · [Lakeflow query-based ingestion](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/query-based-overview)
