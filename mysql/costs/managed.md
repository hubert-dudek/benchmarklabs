# Managed MySQL ingestion costs

**16 December 2026 · USD** · [Billing evidence](databricks-2026-12-16.md) · [Matched estimates](calibrated-2026-12-16.csv) · [Original simulation](scenarios.csv) · [Price screenshots](README.md#price-screenshots)

The [writer](../function/workload.js) appends 10,000 orders an hour to Azure MySQL in East US. Lakeflow Connect and Fivetran deliver to Databricks on AWS in Oregon. Openflow delivers to Snowflake Standard in Azure East US. Each row represents an independent deployment. Cross-cloud transfer can affect the real bill.

All four options provide the ingestion logic. You configure access, tables and schedules. The [Openflow MySQL setup](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/mysql/setup) also requires uploading a MariaDB driver. Calling the entire comparison “driverless” would hide that step.

## Hourly delivery across the same 22 hours

The Lakeflow query pipeline used **3.66218092 free DBUs** in 22 matched hours. The Fivetran destination used **8.86440333 SQL DBUs**, or **$6.205083** at list. The pilot used a five-minute SQL idle timeout. One additional hour included platform metadata activity, so both sides exclude it here. [Billing evidence and run counts](databricks-2026-12-16.md) cover the full sample, setup, mixed activity and the remaining billing gap.

Only Lakeflow query and Fivetran have matched hourly evidence. The CDC row uses the scheduled model for comparison. The estimates below assume 720,000 new IDs in 72 hours or 7.2 million in 30 days. Each row represents a separate deployment. Lakeflow’s paid case applies a hypothetical $0.35/DBU to measured free usage. Fivetran combines the [service quote](fivetran.md) for each volume with measured warehouse compute per run. These figures exclude trial credits and any invoice adjustments.

| Hourly scenario | Service, 72 h | Compute, 72 h | Total, 72 h | Per million IDs | Service, 30 days | Compute, 30 days | Total, 30 days | Monthly with commitment |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Lakeflow query, paid sensitivity | — | $4.19 | $4.19 | $5.83 | — | $41.95 | **$41.95** | — |
| Lakeflow CDC, scheduled model only | — | $60.48 | $60.48 | $84.00 | — | $604.80 | **$604.80** | — |
| Fivetran Standard | $361.39 | $20.31 | $381.70 | $530.14 | $1,195.59 | $203.08 | **$1,398.67** | $1,338.89 |
| Fivetran Enterprise | $481.39 | $20.31 | $501.70 | $696.80 | $1,594.13 | $203.08 | **$1,797.21** | $1,717.50 |

Lakeflow’s full 23-run sample used **3.82344985 free DBUs**, or **$0** on that SKU. At the same assumed paid rate, all 23 runs project to **$41.89** for 30 days. The [matched and full estimates](calibrated-2026-12-16.csv) are alternatives. Commitment assumes a 5% service discount over 12 equal months. It leaves destination compute unchanged.

**The CDC row is a gross estimate.** At 12 assumed DBUs/hour and 12 minutes per scheduled update, 720 updates use 1,728 DBUs. The $604.80 assumes the entire amount is paid. With 57.6 eligible DBUs available daily, the additional connector cost would be $0. [Alternative assumptions and shared usage](databricks.md#scheduled-mysql-cdc) show how the bill changes.

The [continuous CDC pilot](cdc-2026-12-16.md) delivered two new 10,000-row batches. Its final 260,000 unique IDs include 240,000 from before the window. The scheduled stop occurred at 18:00:48.802 UTC on 16 December. Billing for that window is pending.

The posted records end at 15:00 UTC on 16 December, two hours before the cutoff. [Daily and fast activity](databricks-2026-12-16.md#activity-awaiting-billing) still lacks priced timed samples. Scheduled CDC and Openflow remain modeled.

## Original hourly and daily simulation

The [baseline model](cost_model.py) below uses assumed compute for every path. It keeps one SQL idle minute for the lower-cost scenario. See [five-minute baseline](scenarios-5min.csv) for the pilot setting. Compare these scenarios independently of the meter-based estimates above.

Over 72 hours the writer adds 720,000 unique IDs. Over 30 days it adds 7.2 million. Both scenarios assume one billing month apiece. All prices below precede free usage and discounts. Service and compute cover 72 hours. The last dollar column reprices the full month.

| Method | Delivery | Service | Compute | 72 hours | Per million | 30 days | Free tier |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Lakeflow query | Hourly | — | $6.30 | $6.30 | $8.75 | $63.00 | Shared 100 DBUs/workspace/day ($35 at $0.35/DBU) |
| Lakeflow query | Daily | — | $0.53 | $0.53 | $0.73 | $5.25 | Shared 100 DBUs/workspace/day ($35 at $0.35/DBU) |
| Lakeflow CDC | Hourly | — | $60.48 | $60.48 | $84.00 | $604.80 | Shared 100 DBUs/workspace/day ($35 at $0.35/DBU) |
| Lakeflow CDC | Daily | — | $2.52 | $2.52 | $3.50 | $25.20 | Shared 100 DBUs/workspace/day ($35 at $0.35/DBU) |
| Snowflake Openflow | Hourly | $31.68 | $4.80 | $36.48 | $50.67 | $364.80 | None assumed |
| Snowflake Openflow | Daily | $31.68 | $0.40 | $32.08 | $44.56 | $320.80 | None assumed |
| Fivetran Standard | Hourly | $361.39 | $5.38 | $366.77 | $509.40 | $1,249.35 | Over limit |
| Fivetran Standard | Daily | $361.39 | $0.42 | $361.81 | $502.51 | $1,199.79 | Over limit |
| Fivetran Enterprise | Hourly | $481.39 | $5.38 | $486.77 | $676.06 | $1,647.89 | Over limit |
| Fivetran Enterprise | Daily | $481.39 | $0.42 | $481.81 | $669.18 | $1,598.33 | Over limit |

**Service** covers the two Openflow pools or one Fivetran connection. **Compute** covers Lakeflow serverless processing or the destination warehouse. A dash means no separate service fee. Divide the unrounded short total by 0.72 for cost per million. For example, three daily Lakeflow runs cost $0.525 before rounding, or $0.73 per million.

- **Lakeflow query.** The pipeline reads IDs above the previous cursor. This works because the writer commits in ID order. It misses corrections and deletes on old IDs. At [Oregon rates](https://www.databricks.com/product/pricing/lakeflow-connect), 24 × 0.25 DBU uses 6 DBUs per day, versus 0.50 DBU for one daily run. The [workspace allowance](https://www.databricks.com/product/pricing/lakeflow-connect) is 100 free DBUs per workspace per day ($35 at $0.35/DBU), [shared across eligible sources](https://www.databricks.com/product/data-engineering/lakeflow-connect). It covers usage and has no cash value. Either schedule can therefore cost **$0 for connector processing** if the allowance remains available.
- **Lakeflow CDC.** [Scheduled MySQL extraction](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/mysql-integrated-pipeline) takes at least 10 minutes. Assume 2 more minutes to apply changes, with 12 DBUs/hour throughout. At $0.35/DBU that costs **$0.84 per update**. Each extra minute adds $0.07. Hourly delivery uses 57.6 DBUs per day and daily delivery uses 2.4. Both draw on the same workspace allowance as Lakeflow query. Both the extra time and the assumed rate remain unverified. Time application separately for the larger daily batch.
- **Openflow.** Two Small nodes × 720 hours × 0.11 credits/hour × $2 = **$316.80** for continuous capture and control. The Gen1 XS warehouse adds $48 for 720 two-minute merges or $4 for 30 four-minute merges. [Pool and warehouse calculations](snowflake.md#why-openflow-costs-stay-high-with-daily-merges) explain why reducing merge frequency saves $44. [Source checks](snowflake.md#openflow-cdc-prerequisites) verified `binlog_row_metadata=FULL` and `require_secure_transport=ON`. Use the Gen1 MySQL connector on a Gen2 runtime to preserve binlog TLS. Openflow has yet to ingest a batch. Use the [Openflow metering queries](openflow-metering.sql) to separate pool credits, warehouse usage and trial coverage.
- **Fivetran.** The [Free plan](https://www.fivetran.com/pricing/free-plan) can suit smaller datasets with up to 500,000 monthly active rows (MAR) across the account. Both scenarios exceed that cap. The [paid quotes](fivetran.md) price the full incremental volume. At 7.2 million MAR, Standard costs $1,195.59 before SQL. A 5% annual commitment reduces the monthly equivalent by $59.78 at constant volume. SQL stays separate.
- **Destination SQL.** Databricks controls the [warehouse timeout](https://docs.databricks.com/aws/en/compute/sql-warehouse/create). The one-minute model uses the serverless warehouse API. The pilot used five minutes. At $2.80/hour, 720 hourly wakes × (36 + 60) seconds cost $53.76 versus $188.16 at five idle minutes. The 36-second sync is a proxy for SQL work. The daily model assumes two minutes of work plus one idle minute.

## Two hours of frequent ingestion

The table below uses the original assumptions. [Actual continuous CDC delivery](cdc-2026-12-16.md) took 29.771 and 30.203 seconds from each new batch’s source write timestamp to its Delta commit. Those two observations cannot establish a typical latency or the cost of the run. The [first hour observed](databricks-2026-12-16.md#activity-awaiting-billing) had 53 successful Lakeflow query runs and seven skipped starts. The Fivetran target had a 240,000-row catch-up MERGE and a 10,000-row INSERT. Only the new batch belongs in a latency comparison.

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

## Evidence and scope

The [earlier sync checkpoint](managed-2026-12-16.md) covers 19 consecutive hourly Fivetran deliveries and a 33-second median sync. The first 10,000 orders reached both Databricks targets. Fivetran finished about 222 seconds after the source commit. Lakeflow query ran for 72.547 seconds and finished 240.312 seconds after commit.

The [latest billing check](databricks-2026-12-16.md) replaces elapsed-time estimates for posted hours. It includes earlier CDC activity and the source writer. The [11 CDC meter records](cdc-2026-12-16.md#which-usage-belongs-to-this-run) end four hours before the continuous test began. The [15 December check](databricks-2026-12-15.md) covers setup already included in the later snapshot.

[Reproduce the billing estimates](databricks-2026-12-16.md#reproduce-the-numbers) or run `python cost_model.py` for the original scheduled table. Use `--idle-minutes 5` for the original pilot timeout. [Databricks](databricks.md), [Snowflake](snowflake.md) and [Fivetran](fivetran.md) explain the assumptions. The comparison excludes source and writer costs, storage, transfer, setup, retries, trial credits and additional meters such as streaming and telemetry.
