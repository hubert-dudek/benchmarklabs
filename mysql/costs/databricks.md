# Databricks costs for MySQL ingestion

**16 December 2026 · USD** · [Billing evidence](databricks-2026-12-16.md) · [Measured compute](measured-2026-12-16.csv) · [Hourly projections](calibrated-2026-12-16.csv) · [Price screenshots](README.md#price-screenshots)

[Managed pilot checkpoint](managed-2026-12-16.md) · Hourly sync times and source metrics.

[15 December billing check](databricks-2026-12-15.md) · Posted usage, Lakeflow query runs and a comparison with warehouse events. The timed loads were still awaiting billing at the check.

## Hourly usage through 16 December 15:00 UTC

The [posted meters](usage-2026-12-16.csv) cover 23 hourly intervals from 15 December 16:00 UTC. The 16 December 00:00–01:00 interval contained additional metadata syncs on SQL. Remove it from both sides to compare **22 matched hours**. The second Lakeflow row below shows how much that exclusion changes the result.

| Compute | Successful runs or verified target writes | DBUs | List amount for sample | Projected gross compute, 72 h | Projected gross compute, 30 days |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lakeflow query, matched | 22 | 3.66218092 | $0 free | $4.19 | $41.95 |
| Lakeflow query, all hours | 23 | 3.82344985 | $0 free | $4.19 | $41.89 |
| Fivetran destination SQL, matched | 22 | 8.86440333 | $6.205083 | $20.31 | $203.08 |

The free Lakeflow SKU has no paid rate in the extract. Its gross scenarios apply $0.35 per DBU. Destination SQL uses the joined $0.70 per DBU, including idle time. Add a single [service quote](fivetran.md) to compare Fivetran at an equivalent volume. With Standard at 7.2 million MAR, $1,195.59 plus SQL gives **$1,398.67** per month or **$1,338.89** with a modeled 5% service commitment.

The [latest check](databricks-2026-12-16.md) includes setup, integrated CDC pilot activity, an earlier TLS test and the writer separately. Usage from 15:00–17:00 UTC is pending. No daily or fast compute was extrapolated from operational logs.

## Original simulation

A Fivetran sync that takes 36 seconds can keep a Databricks SQL warehouse running for more than five minutes. For 720 separate hourly syncs, reducing the assumed idle timeout from five minutes to one cuts modeled SQL spend by **$134.40 per month**. Fivetran charges separately for the data it moves.

## What each comparison includes

The [writer](../function/workload.js) inserts 10,000 fresh order IDs per hour. In 72 hours each option processes 720,000 IDs in 72 hourly or three daily runs. The 30-day model processes 7.2 million IDs in 720 hourly or 30 daily runs. Each row represents an independent deployment. The same number of unique inserts lets us compare cost, although a daily run delivers data later.

A **Databricks unit (DBU)** measures processing power consumed. The bill depends on how many units a workload uses and the rate for that cloud, region and SKU. The **compute** column includes the serverless infrastructure for these managed pipelines. The **service** column shows a dash because the model assumes no separate connector fee.

| Method | Frequency | Service, 72 h | Compute, 72 h | Total, 72 h | Per million IDs | Total, 30 days |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lakeflow query | Hourly | — | $6.30 | $6.30 | $8.75 | $63.00 |
| Lakeflow query | Daily | — | $0.53 | $0.53 | $0.73 | $5.25 |
| Lakeflow CDC | Hourly | — | $60.48 | $60.48 | $84.00 | $604.80 |
| Lakeflow CDC | Daily | — | $2.52 | $2.52 | $3.50 | $25.20 |

These figures show **gross cost before allowances, credits or negotiated discounts**. Divide the unrounded 72-hour total by 0.72 for cost per million IDs. Round only for display. For example, three daily Lakeflow query runs cost $0.525 before rounding. Thirty runs cost $5.25. Costs exclude shared MySQL and writer infrastructure, storage, network traffic, setup and retries. Track these separately when reconciling actual spend.

## Which numbers come from price tables?

| Workload | Published rate or pilot evidence | Inputs to replace with observed usage |
| --- | --- | --- |
| [Lakeflow Connect](https://www.databricks.com/product/pricing/lakeflow-connect) on AWS | The Oregon price card shows $0.35 per DBU for managed connectors after the workspace allowance, including underlying compute. | [Query-based ingestion](../lakeflow/README.md) assumes 0.25 DBU per hourly update or 0.50 DBU per daily update. Verify the paid SKU and include any maintenance. |
| [Lakeflow Jobs](https://www.databricks.com/product/pricing/lakeflow-jobs) on AWS | Serverless controller jobs use $0.35/DBU in this model. | The [continuous CDC example](../lakeflow/examples/continuous-cdc/README.md) assumes 0.30 DBU in total for its controllers. Account for pipeline usage separately. |
| [Databricks SQL Serverless](https://www.databricks.com/product/pricing/databricks-lakehouse) for Fivetran | The [AWS Oregon preflight](../preflight-results.md) records $0.70/DBU. One 2X-Small cluster at 4 DBUs/h costs $2.80 per running hour. | Price the warehouse's actual start-to-stop intervals, including idle time. Add the [Fivetran service fee](fivetran.md) once. A Fivetran commitment discount applies only to its service fee. |

### Scheduled MySQL CDC

[Integrated CDC](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/mysql-integrated-pipeline) reads the binary log, then applies the changes. Scheduled extraction runs for at least 10 minutes. We assume extraction finishes at the minimum and allow another 2 minutes for application. Both phases use an illustrative 12 DBUs/hour. There are no separate start and stop jobs in this scenario.

- **One update** uses 12 × 12/60 = 2.4 DBUs and costs $0.84 at $0.35/DBU.
- **Hourly** costs 720 × $0.84 = $604.80 in 30 days.
- **Daily** costs 30 × $0.84 = $25.20. The daily batch has 24 times as many new IDs. At the assumed rate each extra minute per daily update adds $2.10 over the month.

Compare the two schedules using actual pipeline DBUs, elapsed extraction and application time, and the last visible source commit. The two-hour continuous example below uses a different schedule and includes controller jobs.

### Apply the Lakeflow allowance once

[Managed connectors](https://www.databricks.com/product/pricing/lakeflow-connect) receive 100 free DBUs per workspace each day. The original hourly query scenario uses 6 DBUs per full day. The matched sample projects to about 4 DBUs/day. The daily query uses 0.50. Scheduled CDC uses 57.6 DBUs per day for hourly delivery or 2.4 for daily delivery. If the allowance remains available, **eligible ingestion compute can cost $0** for each scenario. Other connectors in the workspace share the allowance. Inspect the free and paid usage lines for each day, including [pipeline maintenance](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/monitor-costs). Keep controller jobs and destination SQL outside this allowance.

## How often does the SQL warehouse start?

The preflight used a five-minute idle timeout. Databricks documents a [five-minute UI minimum and a one-minute API minimum](https://docs.databricks.com/aws/en/compute/sql-warehouse/create) for serverless SQL. The model defaults to `auto_stop_mins=1` for a lower-cost scenario. This setting is a simulation input. The warehouse configuration was not changed for this calculation.

The 22 measured warehouse intervals averaged 362.425 seconds including idle. The table below preserves the earlier timing assumptions.

Assume that each sync wakes a stopped, single-cluster warehouse. The first hourly sync lasted 36 seconds in Fivetran history. Use that time as a proxy for active SQL time. Daily syncs assume two minutes of work. For independent sessions, calculate `number of starts × (active seconds + idle seconds) × $2.80 / 3,600`.

| Cadence | Idle timeout | Billed time per start | SQL, 72 h | Idle cost, 30 days | SQL, 30 days |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hourly | 1 min | 96 s | $5.38 | $33.60 | $53.76 |
| Hourly | 5 min | 336 s | $18.82 | $168.00 | $188.16 |
| Daily | 1 min | 180 s | $0.42 | $1.40 | $4.20 |
| Daily | 5 min | 420 s | $0.98 | $7.00 | $9.80 |

Four fewer idle minutes save $0.1867 per start, or $134.40 for 720 starts and $5.60 for 30. With a one-minute timeout, moving from hourly to daily delivery saves another **$49.56 per month** on destination SQL for the same monthly row count. The connector fee stays constant if the same IDs arrive on the same connection in the same billing month.

Multiple queries can share a running warehouse. If polls overlap or keep the warehouse awake, count each continuous running interval once. A warehouse running for two hours plus one last idle minute costs $5.65. Five final idle minutes bring that to $5.83. Do not add modeled idle minutes to metered DBUs.

## Two hours of frequent ingestion

The source still commits hourly, so 120 scheduled polls give at most two new batches when both commits arrive on time. Check any earlier backlog separately. These examples apply to the fast window alone. In the [first observed hour](databricks-2026-12-16.md#activity-awaiting-billing) there were 53 successful query runs and seven skipped starts. The Fivetran target also received 240,000 catch-up rows ahead of 10,000 incremental rows.

| Path | Assumed activity | Gross USD |
| --- | --- | ---: |
| Lakeflow query | 60 starts × 0.25 DBU × $0.35, with 60 skipped while busy | $5.25 |
| Lakeflow integrated CDC | (2 h × 12 DBU/h + 0.30 DBU for controllers) × $0.35 | $8.51 |

The [continuous CDC example](../lakeflow/examples/continuous-cdc/README.md) uses separate controller jobs. If the workspace allowance covers the 24 eligible CDC DBUs, the modeled controller charge is $0.105 before rounding. This pilot compares continuous CDC only in the fast window. [Integrated MySQL CDC](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/mysql-integrated-pipeline) also supports scheduled updates. Continuous mode is in Beta.

## Reproduce the estimates and reconcile the bill

Follow the [snapshot instructions](databricks-2026-12-16.md#reproduce-the-numbers) to reproduce the matched figures. For the original hourly and daily scenarios, run these commands offline. The two-hour examples above use their own assumptions.

```sh
python cost_model.py
python cost_model.py --idle-minutes 5
python -m unittest -v test_cost_model
```

1. Record each workspace, job, run, pipeline or warehouse ID privately. Capture the region, tier, instance type, performance mode, UTC boundaries, retries, actual rows and final shutdown. Check counts with [check.sql](../check.sql).
2. Use [cost.sql](../cost.sql) to map the AWS resources in a single pass. Supply string parameters for the workspace, pipelines, warehouses and jobs. Each usage record goes to the first mapped resource in that order. The dated snapshot uses fixed UTC phase boundaries. Update them before analyzing a later period.
3. Match [billable usage](https://docs.databricks.com/aws/en/admin/system-tables/billing) to the [effective list price](https://docs.databricks.com/aws/en/admin/system-tables/pricing) at the time of use. Keep all signed corrections and aggregate by unit and SKU. The query prices DBUs only. A free-tier SKU, an absent row and a missing price have different meanings.

The overlap filter keeps whole boundary records in a separate partial group. Keep mixed activity separate. A missing or ambiguous price match gets a blank rate. Review any non-DBU meters separately. Avoid adding raw milliseconds to their DBU equivalents. If a price is missing or billing has yet to arrive, mark the result pending. For [managed connectors running on classic compute](managed.md#can-lakeflow-use-vms-in-our-cloud-account), add infrastructure costs once and reconcile actual discounts, credits and cash with the invoice. Preserve raw exports privately and publish only redacted totals.
