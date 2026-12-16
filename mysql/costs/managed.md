# Managed MySQL ingestion costs

**16 December 2026 · Simulations in USD** · [Price screenshots](README.md#price-screenshots) · [Billing evidence](databricks-2026-12-15.md) · [Model inputs](cost_model.py) · [Scenario data](scenarios.csv)

The [writer](../function/workload.js) appends 10,000 orders an hour to Azure MySQL in East US. Lakeflow Connect and Fivetran deliver to Databricks on AWS in Oregon. Openflow delivers to Snowflake Standard in Azure East US. Each row represents an independent deployment. Cross-cloud transfer can affect the real bill.

All four options provide the ingestion logic. You configure access, tables and schedules. The [Openflow MySQL setup](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/mysql/setup) also requires uploading a MariaDB driver. Calling the entire comparison “driverless” would hide that step.

## Hourly or daily delivery

Over 72 hours the writer adds 720,000 unique IDs. Over 30 days it adds 7.2 million. Both scenarios assume one billing month apiece. All prices below precede free usage and discounts. Service and compute cover 72 hours. The last dollar column reprices the full month.

| Method | Delivery | Service | Compute | 72 hours | Per million | 30 days | Free tier |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Lakeflow query | Hourly | — | $6.30 | $6.30 | $8.75 | $63.00 | Shared 100 DBUs/day |
| Lakeflow query | Daily | — | $0.53 | $0.53 | $0.73 | $5.25 | Shared 100 DBUs/day |
| Lakeflow CDC | Hourly | — | $60.48 | $60.48 | $84.00 | $604.80 | Shared 100 DBUs/day |
| Lakeflow CDC | Daily | — | $2.52 | $2.52 | $3.50 | $25.20 | Shared 100 DBUs/day |
| Snowflake Openflow | Hourly | $31.68 | $4.80 | $36.48 | $50.67 | $364.80 | None assumed |
| Snowflake Openflow | Daily | $31.68 | $0.40 | $32.08 | $44.56 | $320.80 | None assumed |
| Fivetran Standard | Hourly | $361.39 | $5.38 | $366.77 | $509.40 | $1,249.35 | Over limit |
| Fivetran Standard | Daily | $361.39 | $0.42 | $361.81 | $502.51 | $1,199.79 | Over limit |
| Fivetran Enterprise | Hourly | $481.39 | $5.38 | $486.77 | $676.06 | $1,647.89 | Over limit |
| Fivetran Enterprise | Daily | $481.39 | $0.42 | $481.81 | $669.18 | $1,598.33 | Over limit |

**Service** covers the two Openflow pools or one Fivetran connection. **Compute** covers Lakeflow serverless processing or the destination warehouse. A dash means no separate service fee. Divide the unrounded short total by 0.72 for cost per million. For example, three daily Lakeflow runs cost $0.525 before rounding, or $0.73 per million.

- **Lakeflow query.** The pipeline reads IDs above the previous cursor. This works because the writer commits in ID order. It misses corrections and deletes on old IDs. At [Oregon rates](https://www.databricks.com/product/pricing/lakeflow-connect), 24 × 0.25 DBU uses 6 DBUs per day, versus 0.50 DBU for one daily run. The [workspace allowance](https://www.databricks.com/product/data-engineering/lakeflow-connect) is 100 DBUs a day shared across eligible sources. Either schedule can therefore cost **$0 for connector processing** if the allowance remains available.
- **Lakeflow CDC.** [Scheduled MySQL extraction](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/mysql-integrated-pipeline) takes at least 10 minutes. Assume 2 more minutes to apply changes, with 12 DBUs/hour throughout. At $0.35/DBU that costs **$0.84 per update**. Each extra minute adds $0.07. Hourly delivery uses 57.6 DBUs per day and daily delivery uses 2.4. Both draw on the same workspace allowance as Lakeflow query. These are estimates. Time application separately for the larger daily batch.
- **Openflow.** Two Small nodes × 720 hours × 0.11 credits/hour × $2 = **$316.80** for continuous capture and control. The Gen1 XS warehouse adds $48 for 720 two-minute merges or $4 for 30 four-minute merges. [Pool and warehouse calculations](snowflake.md#why-openflow-costs-stay-high-with-daily-merges) explain why reducing merge frequency saves $44. The [Snowflake setup notes](snowflake.md) record `MINIMAL` binlog row metadata. Verify `FULL` and the connector’s TLS requirements before testing. Use the [Openflow metering queries](openflow-metering.sql) to separate pool credits, warehouse usage and trial coverage.
- **Fivetran.** The [Free plan](https://www.fivetran.com/pricing/free-plan) can suit smaller datasets with up to 500,000 monthly active rows (MAR) across the account. Both scenarios exceed that cap. The [paid quotes](fivetran.md) price the full incremental volume. At 7.2 million MAR, Standard costs $1,195.59 before SQL. A 5% annual commitment reduces the monthly equivalent by $59.78 at constant volume. SQL stays separate.
- **Destination SQL.** Databricks controls the [warehouse timeout](https://docs.databricks.com/aws/en/compute/sql-warehouse/create). The one-minute model uses the serverless warehouse API. The pilot used five minutes. At $2.80/hour, 720 hourly wakes × (36 + 60) seconds cost $53.76 versus $188.16 at five idle minutes. The 36-second sync is a proxy for SQL work. The daily model assumes two minutes of work plus one idle minute.

## Two hours of frequent ingestion

Assume two new batches, 20,000 distinct IDs, no backlog and 120 possible one-minute ticks. These scenarios use different scheduling mechanisms. Validate commit-to-target latency before treating them as equivalent. Net prices assume sufficient unused Lakeflow allowance.

| Method | Activity | Calculation | List | Net |
| --- | --- | --- | ---: | ---: |
| Lakeflow query | 60 starts, 60 skipped | 60 × 0.25 DBU × $0.35 | $5.25 | $0.00 |
| Lakeflow CDC | Live CDC + controls | (24 + 0.30) DBU × $0.35 | $8.51 | $0.11 |
| Openflow | Two pools + XS for 2 h | (0.44 + 2) credits × $2 | $4.88 | $4.88 |
| Fivetran Ent. | 120 polls, 1 idle min | $18.23 + 121/60 h × $2.80 | $23.88 | $23.88 |

The [integrated CDC pipeline](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/mysql-integrated-pipeline) reads inserts, updates and deletes from the binary log. Scheduled operation is the default. This comparison uses continuous mode (Beta) at an assumed 12 DBUs/hour. [Start and stop jobs](../lakeflow/examples/continuous-cdc/README.md) add 0.30 DBU outside the assumed allowance. The query model allows 60 updates and skips 60 overlapping starts.

Openflow keeps both nodes and the merge warehouse active throughout the window. Fivetran Enterprise allows one-minute syncs. Its $18.23 quote assumes a separate month containing only those 20,000 chargeable IDs. SQL runs for two hours and idles once. For an existing connection, reprice the entire month with and without the extra rows.

## Can Lakeflow use VMs in our cloud account?

**Yes, for both MySQL options.** Classic compute keeps the connector managed. Databricks provisions pipeline compute in your cloud account. You choose instance types, sizing and policy, and provide connectivity from the workspace network to MySQL.

| Pipeline | How to select classic compute | Documentation |
| --- | --- | --- |
| Query-based ingestion | The UI creates a serverless pipeline. Deploy a bundle with `serverless: false` and a `clusters` block for classic compute. | [Azure](https://learn.microsoft.com/en-us/azure/databricks/ingestion/lakeflow-connect/query-based-pipeline) · [AWS](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/query-based-pipeline) |
| Integrated MySQL CDC | Set `serverless` to `false` in the pipeline definition. Extraction and application run in one pipeline without a separate gateway. Databricks recommends at least eight cores for extraction. | [Azure](https://learn.microsoft.com/en-us/azure/databricks/ingestion/lakeflow-connect/mysql-integrated-pipeline) · [AWS](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/mysql-integrated-pipeline) |

**Classic cost** = billable pipeline DBUs × applicable SKU rate + VM runtime + disks. Record actual node counts and uptime, including startup, and match the pipeline ID to [billing records](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/monitor-costs). A connector allowance cannot pay the cloud provider’s VM bill. The Lakeflow numbers above assume serverless. No classic Lakeflow pipeline bill was available. See [classic infrastructure responsibilities](https://learn.microsoft.com/en-us/azure/databricks/ldp/concepts/serverless-vs-classic-compute).

## What we measured

[16 December checkpoint](managed-2026-12-16.md) · 19 consecutive Fivetran loads, source activity and separate metadata syncs. The hourly connector reported 190,000 loaded rows and a 33-second median sync.

The first 10,000 orders reached both Databricks targets. Fivetran reported a 36-second sync, with about 222 seconds from source commit to completion. Lakeflow query ran for 72.547 seconds and finished 240.312 seconds after commit. There is no measured Openflow or integrated CDC result here.

At 20:43 CET, Databricks had posted **3.735581 DBUs × $0.70 = $2.614907** for three Fivetran destination warehouses during setup and **4.536135 free DBUs** for Lakeflow query. The [wider lab check](databricks-2026-12-15.md) includes additional experiments. Its last matching billing interval ended before the first batch. Four later SQL sessions imply about $1.13 from elapsed time. Replace that estimate when metering arrives to avoid counting the same sessions twice.

To reproduce the scheduled table, run `python cost_model.py` in this directory and select the Lakeflow query, Lakeflow CDC, Snowflake Openflow and Fivetran rows. Use `--idle-minutes 5` for the pilot timeout. The [Databricks](databricks.md), [Snowflake](snowflake.md) and [Fivetran](fivetran.md) notes cover the fast window and assumptions. The simulations exclude source and writer costs, storage, transfer, setup, retries, trial credits and additional metered services such as streaming and telemetry.
