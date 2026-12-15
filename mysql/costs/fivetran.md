# Fivetran MySQL to Databricks cost model

**USD, 14 December 2026.** This reference uses public terms checked on that date and [preflight price observations](../preflight-results.md). All totals below are scenarios. There are no measured sync times, warehouse DBUs or invoice amounts here.

For one connection moving 7.2 million new keys in a 30-day month, the Standard estimate is **$1,195.59** at either hourly or daily frequency. If the warehouse idles for five minutes after every sync, monthly idle time alone costs **$168 for hourly syncs or $7 for daily syncs**. The $161 difference depends on how often the warehouse actually wakes up. One-minute polling also changes the minimum eligible plan.

## What counts

The source is one [Azure MySQL binary-log connection](https://fivetran.com/docs/connectors/databases/mysql/azure-setup-guide) on Fivetran SaaS. Only `orders` is selected. This uses the regular database connector and the Connections price curve. Exclude `load_log`, transformations, activations and other products.

- **Paid volume.** Fivetran counts a distinct active primary key once per table and connection per UTC calendar month. Under this append-only workload, 10,000 fresh IDs per hour give 240,000 per day, 720,000 in 72 hours and 7,200,000 in 30 days. This assumes every batch arrives incrementally in the same billing month. Split by sync month and reprice each month if a delayed sync crosses the boundary.
- **Initial sync and re-sync.** Complete an empty initial snapshot before generating rows. Historical snapshot rows are free. If a connection starts late, record its initial row count separately. Tracked incremental changes can count even during a backfill. Fivetran exempts qualifying re-syncs such as unchanged re-imported rows and historical values backfilled for a new column. Check the usage classification after a retry or re-sync. Reprocessing can still consume warehouse time.
- **Trial.** The 14-day account trial normally begins on completion of the first initial sync and exposes Business Critical features. Confirm each connection’s trial dates. Expect $0 Fivetran usage charges for eligible trial syncs. Record the observed bill separately from the paid equivalent. The Free plan’s 500,000 connector MAR per month is a plan limit. A paid estimate uses the full paid volume without subtracting 500,000.
- **Metadata.** The Fivetran Platform Connector usually appears automatically as `fivetran_metadata` and defaults to daily syncs. Its MAR is free and a connection with zero paid MAR has no base charge. Its SQL may wake the warehouse. Pause it for isolation or record the overhead separately. Flag shared billing intervals where attribution is uncertain.

Sources checked on 14 December 2026 include [MAR rules](https://fivetran.com/docs/core-concepts/usage-based-pricing), [UTC usage reporting](https://fivetran.com/docs/core-concepts/usage-based-pricing/tracking-and-optimizing-usage), [trial rules](https://fivetran.com/docs/getting-started/free-trials), [account trial features](https://fivetran.com/docs/getting-started/free-trials/account-trial) and [Platform Connector behavior](https://fivetran.com/docs/logs/fivetran-platform).

## Reproduce the Fivetran estimate

Use the [pricing estimator](https://www.fivetran.com/pricing-estimator) with one MySQL connection, monthly pay as you go, no other usage and no annual discounts. Enter each count as total monthly active rows (MAR) and switch plans. If the public page redirects, use the estimator in the dashboard. The table uses [captured quotes](../preflight-results.md) for a hypothetical paid month after trial expiry.

| Incremental MAR in one month | Standard | Enterprise | Standard USD per million, blended | Enterprise USD per million, blended |
| ---: | ---: | ---: | ---: | ---: |
| 720,000 | $361.39 | $481.39 | $501.930556 | $668.597222 |
| 7,200,000 | $1,195.59 | $1,594.13 | $166.054167 | $221.406944 |

For a tier priced by base spend and incremental usage, let `m = paid MAR / 1,000,000`. Select the applicable plan and tier in the [Service Consumption Table](https://www.fivetran.com/legal/service-consumption-table). With threshold `t` in millions, base spend `B` at that threshold and incremental dollars `r` per million, use `B + (m - t) × r`. Zero paid MAR costs zero. The [2026 pricing update](https://fivetran.com/docs/core-concepts/usage-based-pricing/pricing-updates/2026-pricing-updates) describes a $5 base charge on standard connections with 1 to 1 million paid MAR. Use the estimator totals as quoted, with no second $5 charge.

The live legal table did not expose its tier coefficients in the retrieved text, so these quotes lack an independent rate-table check. The blended rates above are the captured quote divided by `m`, rounded to six decimals. For example, `7.2 × 166.054167` rounds to $1,195.59. Use the estimator for a different volume. Multiplying the three-day quote by ten would overstate the monthly price because the rate falls with volume.

**Plan matters.** [Standard](https://www.fivetran.com/pricing) covers fixed hourly and daily syncs. [One-minute syncs and native cron scheduling](https://fivetran.com/docs/core-concepts/syncoverview) require Enterprise or Business Critical. Fixed hourly syncs can have a destination-specific offset. Use the Enterprise column when cron is required to reproduce an exact minute of the hour or a specific date. A trial configuration may also use paid deployment or region choices beyond Standard.

## Destination warehouse

Use one dedicated Databricks SQL Serverless 2X-Small warehouse per alternative, capped at one cluster. The [preflight](../preflight-results.md) assumes 4 DBU per running hour and records an AWS Oregon Premium list price of $0.70 per DBU. The [billing category](https://www.databricks.com/product/pricing/databricks-lakehouse) is Serverless SQL Compute. Check the exact SKU and effective price for each usage record. The [five-minute auto-stop](https://docs.databricks.com/aws/en/compute/sql-warehouse/create) is a setting in this model.

- One running hour costs `4 × $0.70 = $2.80`.
- One full five-minute idle interval costs `$2.80 × 5 / 60 = $0.233333…`. Count one per isolated warehouse session. Some polls may issue no SQL and nearby queries may share a session.
- The following subtotals add only the modeled idle intervals to the paid connector quote. They exclude active warehouse work, startup, retries, extra catch-up sessions and storage.

| Workload | Schedule | Assumed separate sessions | Idle DBUs | Idle USD | Standard subtotal | Enterprise subtotal |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 72 hours | Daily | 3 | 1 | $0.70 | $362.09 | $482.09 |
| 72 hours | Hourly | 72 | 24 | $16.80 | $378.19 | $498.19 |
| 30 days | Daily | 30 | 10 | $7.00 | $1,202.59 | $1,601.13 |
| 30 days | Hourly | 720 | 240 | $168.00 | $1,363.59 | $1,762.13 |

### One-minute polling for two hours

A two-hour sample offers 120 scheduled starts. Busy cron ticks are skipped. Two complete hourly batches would give 20,000 distinct incremental keys if both land inside the sample. Verify the actual batches, especially the first and last. For a paid estimate of the short test, enter its verified incremental volume in the Enterprise estimator assuming no other activity that month.

If the warehouse runs for both hours, it uses 8 DBUs ($5.60). A single full idle interval afterward brings that scenario to about $5.83. Do not assign a five-minute idle period to every minute. A separate 30-day scenario with one cluster running for all 720 hours uses 2,880 DBUs ($2,016). Adding the Enterprise quote gives **$3,610.13** before storage. Polling alone does not establish continuous warehouse uptime or one-minute delivery.

## Reconcile a real run

1. Save each connection’s free and paid MAR, initial snapshot count, completed batches, plan, sync history and trial dates. Account usage updates daily. Reconcile with Billing & Usage after it settles.
2. Run [cost.sql](../cost.sql) by dedicated warehouse for the UTC window from first benchmark wake-up through last shutdown, including catch-up. Inspect overlapping boundary records because the query counts entire billing rows. Isolate setup and validation queries. Retain signed corrections in [billing usage](https://docs.databricks.com/aws/en/admin/system-tables/billing) and join [effective USD list prices](https://docs.databricks.com/aws/en/admin/system-tables/pricing) by SKU, cloud, unit and time. Treat missing records or prices as unknown.
3. For the tested interval, report `actual Fivetran charge + actual warehouse charge`. If only list rates are available, label `Σ(billed DBUs × effective list rate)` as list cost. For the same workload outside trial, pair the single-connection paid quote with those measured warehouse costs. Billed DBUs already include idle time. Keep storage, shared source and generator costs separate. Exclude network charges consistently.
4. For a production decision, compare **one schedule at a time**. For the lab’s actual bill, count every connection and warehouse separately, including any setup overhead. Two test connections replicating the same keys each have their own usage curve. Combining their MAR into a single volume tier or adding all alternative schedules to one production forecast would distort the comparison.
