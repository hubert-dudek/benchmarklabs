# Databricks costs for MySQL ingestion

**16 December 2026 · USD simulations** · [Price screenshots](README.md) · [Cost model](cost_model.py) · [Pilot setup](../README.md)

[16 December Azure classic check](azure-classic-2026-12-16.md) · Scheduled run outcomes and partial Azure charges in EUR. [Managed pilot checkpoint](managed-2026-12-16.md) · Hourly sync times and source metrics.

[15 December billing check](databricks-2026-12-15.md) · Posted usage, Azure run outcomes and a comparison with warehouse events. The timed loads were still awaiting billing at the check.

A Fivetran sync that takes 36 seconds can keep a Databricks SQL warehouse running for more than five minutes. For 720 separate hourly syncs, reducing the assumed idle timeout from five minutes to one cuts modeled SQL spend by **$134.40 per month**. Fivetran charges separately for the data it moves.

## What each comparison includes

The [writer](../function/workload.js) inserts 10,000 fresh order IDs per hour. In 72 hours each option processes 720,000 IDs in 72 hourly or three daily runs. The 30-day model processes 7.2 million IDs in 720 hourly or 30 daily runs. Each row represents an independent deployment. The same number of unique inserts lets us compare cost, although a daily run delivers data later.

A **Databricks unit (DBU)** measures processing power consumed. The bill depends on how many units a workload uses and the rate for that cloud, region and SKU. The **service** column below contains the Databricks fee for classic clusters. The **compute** column contains either the VM cost for classic clusters or the bundled serverless charge. Serverless rates include the underlying compute. A dash means there is no separate amount to add.

| Method | Frequency | Service, 72 h | Compute, 72 h | Total, 72 h | Per million IDs | Total, 30 days |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lakeflow query | Hourly | — | $6.30 | $6.30 | $8.75 | $63.00 |
| Lakeflow query | Daily | — | $0.53 | $0.53 | $0.73 | $5.25 |
| Lakeflow CDC | Hourly | — | $60.48 | $60.48 | $84.00 | $604.80 |
| Lakeflow CDC | Daily | — | $2.52 | $2.52 | $3.50 | $25.20 |
| Spark JDBC serverless | Hourly | — | $25.20 | $25.20 | $35.00 | $252.00 |
| Spark JDBC serverless | Daily | — | $1.58 | $1.58 | $2.19 | $15.75 |
| Spark JDBC classic | Hourly | $3.78 | $3.02 | $6.80 | $9.45 | $68.04 |
| Spark JDBC classic | Daily | $0.23 | $0.18 | $0.41 | $0.56 | $4.05 |

These figures show **gross cost before allowances, credits or negotiated discounts**. Divide the unrounded 72-hour total by 0.72 for cost per million IDs. Round only for display. For example, classic daily costs $0.405 for three runs, so the 30-day estimate is $4.05. Costs exclude shared MySQL and writer infrastructure, storage, network traffic, setup and retries. Track these separately when reconciling actual spend.

## Which numbers come from price tables?

| Workload | Published rate or pilot evidence | Inputs to replace with observed usage |
| --- | --- | --- |
| [Lakeflow Connect](https://www.databricks.com/product/pricing/lakeflow-connect) on AWS | The Oregon price card shows $0.35 per DBU for managed connectors after the workspace allowance, including underlying compute. | [Query-based ingestion](../lakeflow/README.md) assumes 0.25 DBU per hourly update or 0.50 DBU per daily update. Verify the paid SKU and include any maintenance. |
| [Lakeflow Jobs](https://www.databricks.com/product/pricing/lakeflow-jobs) on AWS | Serverless jobs use $0.35/DBU in this model. The [JDBC bundle](../jdbc/databricks.yml) uses standard performance mode. | Assume 1 DBU per hourly job or 1.5 DBUs per daily job. Startup and query duration alone cannot determine serverless usage. |
| [Azure Databricks Premium Jobs Compute](https://azure.microsoft.com/en-us/pricing/details/databricks/) | $0.30/DBU plus VMs. The [classic configuration](../jdbc/BUNDLE.md) uses one driver and two workers, all on demand, with the standard runtime. | Each D2ads v6 node is modeled at 0.50 DBU/h plus $0.12/h for the VM, for 7 minutes hourly or 10 minutes daily. The fast test uses E2ads v6 at an assumed 0.50 DBU/h plus $0.16/h per VM. |
| [Databricks SQL Serverless](https://www.databricks.com/product/pricing/databricks-lakehouse) for Fivetran | The [AWS Oregon preflight](../preflight-results.md) records $0.70/DBU. One 2X-Small cluster at 4 DBUs/h costs $2.80 per running hour. | Price the warehouse's actual start-to-stop intervals, including idle time. Add the [Fivetran service fee](fivetran.md) once. A Fivetran commitment discount applies only to its service fee. |

Azure East US identifies the **MySQL source**. Verify the Azure Databricks workspace's own region before quoting a VM price. The node DBU rates, VM rates and billed minutes above are illustrative. For each node type, cross-check the [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) with the actual region, Linux on-demand consumption and exact SKU (`Standard_D2ads_v6` or `Standard_E2ads_v6`). Exclude Spot, Windows and low-priority variants. Reconcile provisioned time and ancillary disk costs with the Azure bill.

The hourly classic calculation uses 72 × 3 × 7/60 = 25.2 node-hours. The service fee is 25.2 × 0.50 × $0.30 = $3.78. The VMs add 25.2 × $0.12 = $3.024. A different startup time changes both amounts.

### Scheduled MySQL CDC

[Integrated CDC](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/mysql-integrated-pipeline) reads the binary log, then applies the changes. Scheduled extraction runs for at least 10 minutes. We assume extraction finishes at the minimum and allow another 2 minutes for application. Both phases use an illustrative 12 DBUs/hour. There are no separate start and stop jobs in this scenario.

- **One update** uses 12 × 12/60 = 2.4 DBUs and costs $0.84 at $0.35/DBU.
- **Hourly** costs 720 × $0.84 = $604.80 in 30 days.
- **Daily** costs 30 × $0.84 = $25.20. The daily batch has 24 times as many new IDs. At the assumed rate each extra minute per daily update adds $2.10 over the month.

Compare the two schedules using actual pipeline DBUs, elapsed extraction and application time, and the last visible source commit. The two-hour continuous example below uses a different schedule and includes controller jobs.

### Apply the Lakeflow allowance once

[Managed connectors](https://www.databricks.com/product/pricing/lakeflow-connect) receive 100 free DBUs per workspace each day. The hourly query scenario uses 6 DBUs per full day. The daily query uses 0.50. Scheduled CDC uses 57.6 DBUs per day for hourly delivery or 2.4 for daily delivery. If the allowance remains available, **eligible ingestion compute can cost $0** for each scenario. Other connectors in the workspace share the allowance. Inspect the free and paid usage lines for each day, including [pipeline maintenance](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/monitor-costs). Keep JDBC jobs, controller jobs and destination SQL outside this allowance.

## How often does the SQL warehouse start?

The preflight used a five-minute idle timeout. Databricks documents a [five-minute UI minimum and a one-minute API minimum](https://docs.databricks.com/aws/en/compute/sql-warehouse/create) for serverless SQL. The model defaults to `auto_stop_mins=1` for a lower-cost scenario. This setting is a simulation input. The warehouse configuration was not changed for this calculation.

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

The source still commits hourly, so 120 scheduled polls give at most two new batches when both commits arrive on time. Check any earlier backlog separately. These examples apply to the fast window alone.

| Path | Assumed activity | Gross USD |
| --- | --- | ---: |
| Lakeflow query | 60 starts × 0.25 DBU × $0.35, with 60 skipped while busy | $5.25 |
| JDBC serverless | One warm job, 123/60 h × 12 DBU/h × $0.35 | $8.61 |
| JDBC classic | 3 E2ads v6 nodes × 134/60 h × ($0.16 + 0.50 × $0.30) | $2.08 |
| Lakeflow integrated CDC | (2 h × 12 DBU/h + 0.30 DBU for controllers) × $0.35 | $8.51 |

The [JDBC jobs](../jdbc/README.md) reuse one session and skip missed ticks. The [continuous CDC example](../lakeflow/examples/continuous-cdc/README.md) uses separate controller jobs. If the workspace allowance covers the 24 eligible CDC DBUs, the modeled controller charge is $0.105 before rounding. This pilot compares continuous CDC only in the fast window. [Integrated MySQL CDC](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/mysql-integrated-pipeline) also supports scheduled updates. Continuous mode is in Beta.

## Reproduce the estimates and reconcile the bill

From this directory, run the following commands offline. The script prints the hourly and daily scenarios. The two-hour examples above use their own assumptions.

```sh
python cost_model.py
python cost_model.py --idle-minutes 5
python -m unittest -v test_cost_model
```

1. Record each workspace, job, run, pipeline or warehouse ID privately. Capture the region, tier, instance type, performance mode, UTC boundaries, retries, actual rows and final shutdown. Check counts with [check.sql](../check.sql).
2. Use [cost.sql](../cost.sql) for a dedicated AWS warehouse or pipeline. For job compute, use the query below. Run once per dedicated resource. Supply `AWS` or `AZURE` for `cloud`, and `job`, `pipeline` or `warehouse` for `resource_kind`. Supply IDs as strings. Use the actual controller job IDs for CDC overhead.
3. Match [billable usage](https://docs.databricks.com/aws/en/admin/system-tables/billing) to the [effective list price](https://docs.databricks.com/aws/en/admin/system-tables/pricing) at the time of use. Keep all signed corrections and aggregate by unit and SKU. The query prices DBUs only. A free-tier SKU, an absent row and a missing price have different meanings.

```sql
SET TIME ZONE 'UTC';

WITH usage_rows AS (
  SELECT u.record_id, u.usage_date, u.cloud, u.sku_name, u.usage_unit,
         u.usage_metadata.job_run_id AS job_run_id, u.usage_quantity,
         u.usage_start_time, u.usage_end_time
  FROM system.billing.usage AS u
  WHERE u.workspace_id = :workspace_id AND u.cloud = :cloud
    AND u.usage_unit = 'DBU'
    AND u.usage_start_time < CAST(:end_utc AS TIMESTAMP)
    AND u.usage_end_time > CAST(:start_utc AS TIMESTAMP)
    AND CASE :resource_kind
          WHEN 'job' THEN u.usage_metadata.job_id
          WHEN 'pipeline' THEN u.usage_metadata.dlt_pipeline_id
          WHEN 'warehouse' THEN u.usage_metadata.warehouse_id
        END = :resource_id
), priced AS (
  SELECT u.*, p.pricing.effective_list.default AS usd_per_dbu
  FROM usage_rows AS u
  LEFT JOIN system.billing.list_prices AS p
    ON u.cloud = p.cloud AND u.sku_name = p.sku_name
   AND u.usage_unit = p.usage_unit AND p.currency_code = 'USD'
   AND u.usage_start_time >= p.price_start_time
   AND (p.price_end_time IS NULL OR u.usage_start_time < p.price_end_time)
)
SELECT usage_date, cloud, sku_name, job_run_id,
       MIN(usage_start_time) AS first_usage, MAX(usage_end_time) AS last_usage,
       SUM(usage_quantity) AS dbu,
       COUNT_IF(usd_per_dbu IS NULL) AS missing_prices,
       CASE WHEN COUNT_IF(usd_per_dbu IS NULL) = 0
            THEN SUM(usage_quantity * usd_per_dbu) END AS effective_list_usd
FROM priced
GROUP BY usage_date, cloud, sku_name, job_run_id
ORDER BY usage_date, sku_name, job_run_id;
```

The overlap filter includes entire boundary records. Inspect them before allocating shared hours. Match by `record_id` if two resource filters overlap, so the same usage is charged once. Review any non-DBU meters separately. Avoid adding raw milliseconds to their DBU equivalents. If a price is missing or billing has yet to arrive, mark the result pending. Add Azure infrastructure once and reconcile actual discounts, credits and cash with the invoice. Preserve raw exports privately and publish only redacted totals.
