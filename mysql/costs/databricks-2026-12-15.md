# Databricks cost check · 15 December 2026

**Checked at 20:43 CET (19:43 UTC).** The selected Databricks meters showed **$2.730766 at USD list prices**, covering setup and part of a failed Azure job. The most recent matching usage period ended at 16:00 UTC. The first 10,000 orders committed at 16:06:54 UTC. All four subsequent hourly loads were still outside the posted billing window.

The AWS and Azure workspaces were queried independently. This snapshot covers the dedicated resources listed below. It excludes unrelated compute and the two separate SQL warehouses used to check the billing tables. Both audit warehouses were stopped after the checks. The [simulation](README.md) remains separate.

## Published usage at the time of the check

Usage dates 14–15 December, UTC. We retained signed corrections in `system.billing.usage` and matched `system.billing.list_prices` on cloud, SKU, unit, USD and effective time. Calculations use unrounded quantities. The [meter extract](posted-usage-2026-12-15.csv) contains no account, resource, run or user identifiers.

| Meter | Phase | DBUs | USD/DBU | List USD |
| --- | --- | ---: | ---: | ---: |
| AWS SQL for Fivetran hourly | Setup on both dates | 1.914797 | 0.70 | 1.340358 |
| AWS SQL for Fivetran daily | Setup | 0.899270 | 0.70 | 0.629489 |
| AWS SQL for Fivetran fast polling | Setup | 0.921514 | 0.70 | 0.645060 |
| AWS serverless JDBC hourly | One manual baseline | 0.109777 | 0.35 | 0.038422 |
| AWS serverless JDBC daily | One manual baseline | 0.104866 | 0.35 | 0.036703 |
| AWS serverless JDBC fast polling | One manual baseline | 0.107030 | 0.35 | 0.037460 |
| AWS Lakeflow query pipeline | Earlier updates and overhead | 4.536135 | Free SKU | Excluded |
| Azure classic JDBC hourly | Failed baseline through 16:00 UTC only | 0.010913 | 0.30 | 0.003274 |
| **Priced rows** | **Partial** | | | **2.730766** |

The SQL subtotal is **$2.614907** and the AWS Jobs subtotal is **$0.112585**. The first Azure baseline started at 15:52:59 UTC and failed at 16:08:14. The meter cuts off within that run. Its $0.003274 covers only the posted Databricks platform portion. Azure VM and disk charges require the cloud bill.

The Lakeflow meter was `LAKEFLOW_CONNECT_FREE_USAGE` with no matching USD list price. Its 4.536135 DBUs cover the selected pipeline across both dates. Keep the free usage separate from unpriced paid activity. Applying the paid $0.35 rate or counting the earlier setup reading again would overstate the subtotal.

The [usage feed](https://docs.databricks.com/aws/en/admin/system-tables/billing) can lag by 12 hours or longer. The effective cost table was unavailable in both workspaces. These values do not establish an invoice, cash payment or remaining lab budget. Add discounts, credits and separately billed resources only after reconciliation.

## What ran after the cutoff?

The [job timelines](https://docs.databricks.com/aws/en/admin/system-tables/jobs) already showed four successful AWS hourly runs for each path. The table gives whole seconds, truncated per run. It measures execution time, which is insufficient to derive serverless DBUs or VM invoices.

| Start hour UTC | AWS JDBC serverless | AWS Lakeflow query | Azure JDBC classic |
| --- | ---: | ---: | --- |
| 16:10 | 347 s | 72 s | 398 s, separate diagnostic succeeded |
| 17:10 | 332 s | 62 s | 932 s, scheduled run succeeded |
| 18:10 | 339 s | 72 s | 858 s, scheduled run succeeded |
| 19:10 | 357 s | 72 s | 991 s, scheduled run timed out |

The successful Azure scheduled attempts averaged about 14 minutes 55 seconds each, more than double the seven-minute assumption. Startup, retries and worker lifetimes matter. The diagnostic used a different configuration and stays separate. Azure node and instance event tables had not finished provisioning. Retain the failed baseline and timeout as costs when billing arrives. Success in a scheduler does not by itself establish the number of rows delivered.

## An independent check on the Fivetran SQL estimate

[Warehouse configuration history](https://docs.databricks.com/aws/en/admin/system-tables/warehouses) showed one cluster per dedicated Serverless 2X-Small warehouse and a **five-minute** auto-stop. The one-minute comparison in the [model](scenarios.csv) is an optimization scenario. The [five-minute simulation](scenarios-5min.csv) reflects the pilot setting.

Each pair below comes from [warehouse events](https://docs.databricks.com/aws/en/admin/system-tables/warehouse-events) on the hourly destination. For a single cluster at 4 DBU/hour and $0.70/DBU, multiply seconds from scale-up to scale-down by $2.80/3,600. These estimates include idle and shutdown time. No additional five minutes are added.

| Scale up UTC | Scale down UTC | Seconds | Estimated USD |
| --- | --- | ---: | ---: |
| 16:10:08.009 | 16:16:26.926 | 378.917 | 0.294713 |
| 17:10:09.807 | 17:16:08.810 | 359.003 | 0.279225 |
| 18:10:08.143 | 18:16:07.066 | 358.923 | 0.279162 |
| 19:10:07.686 | 19:16:06.629 | 358.943 | 0.279178 |
| **Four sessions** | | **1,455.786** | **1.132278** |

**Why the estimate is useful.** A separate setup window lasted 348.961 seconds. The same calculation gives $0.271414, close to the posted $0.271581 for that hour. The slight difference is a reason to use the posted DBUs once available. The four timed sessions averaged 364 seconds, compared with the model's 336 seconds. At the observed mean, 720 identical starts would cost about $203.81 instead of $188.16. Four observations are too few to replace the monthly model.

Do not add this proxy to later metered rows for the same windows. This prices the destination SQL warehouse alone. Fivetran connector fees depend on monthly active rows, plan and trial eligibility.

## Refresh the check

1. Run the [billing query](databricks.md#reproduce-the-estimates-and-reconcile-the-bill) for each dedicated resource. Keep UTC boundaries fixed and include the final shutdown. Check which records span the start of the timed interval. Aggregate all signed adjustments before comparing snapshots.
2. Keep the manual baselines, the diagnostic and the timed schedules separate. For task history match the parent `job_run_id`. Check the pipeline ID as well as its scheduling job. Separate update activity from maintenance and avoid counting a usage record twice.
3. For the dedicated single-cluster SQL destination, compare the posted usage with the query below. Discard open intervals and investigate gaps or multi-cluster events before pricing. Bind an earlier start so a session spanning the boundary can be identified.
4. Use the invoice for Azure VMs and storage. Track the generator, source, monitoring, data transfer, Fivetran and any other non-Databricks charges separately. Report effective spend only when those sources are available.

```sql
SET TIME ZONE 'UTC';

WITH transitions AS (
  SELECT event_time AS started, event_type, cluster_count,
         lead(event_time) OVER (ORDER BY event_time) AS ended,
         lead(event_type) OVER (ORDER BY event_time) AS next_event
  FROM system.compute.warehouse_events
  WHERE workspace_id = :workspace_id AND warehouse_id = :warehouse_id
    AND event_time >= CAST(:from_utc AS TIMESTAMP)
    AND event_time < CAST(:through_utc AS TIMESTAMP)
    AND event_type IN ('SCALED_UP', 'SCALED_DOWN')
)
SELECT started, ended,
       timestampdiff(MILLISECOND, started, ended) / 1000.0 AS seconds,
       timestampdiff(MILLISECOND, started, ended) * 2.80 / 3600000 AS estimated_usd
FROM transitions
WHERE event_type = 'SCALED_UP' AND next_event = 'SCALED_DOWN'
  AND cluster_count = 1
ORDER BY started;
```
