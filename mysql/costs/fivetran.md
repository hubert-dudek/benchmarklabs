# Fivetran from Azure MySQL to Databricks

**15 December 2026 · USD · one connection.** Moving 10,000 new orders an hour for 30 days gives 7.2 million monthly active rows (MAR). The Standard estimator quotes **$1,195.59** for the connector whether it syncs hourly or daily. With one minute of idle time per warehouse session, the modeled total is **$1,249.35 hourly** or **$1,199.79 daily**. The $49.56 difference comes entirely from destination compute.

[Price screenshots and comparison](README.md) · [Calculation code](cost_model.py) · [14 December preflight](../preflight-results.md) · [Billing query](../cost.sql)

## What we observed

The [preflight](../preflight-results.md) used the regular [Azure MySQL binary-log connector](https://fivetran.com/docs/connectors/databases/mysql/azure-setup-guide) on Fivetran SaaS and one Databricks SQL Serverless 2X-Small warehouse in AWS Oregon. The initial source was empty. Only `orders` was selected. The hourly schedule was set to minute 10 UTC and the warehouse had a five-minute idle timeout.

On 15 December, the first successful sync took **36 seconds** in Fivetran history. It finished about **222 seconds after the source commit**, including the scheduling wait. We use 36 seconds as a proxy for hourly SQL work. The warehouse may have run for a different length of time. For daily syncs we assume two minutes of work. All dollar totals below are simulations. The trial bill and metered warehouse usage need separate verification.

## From orders to billable rows

- **One connection.** Each new key in [orders](../schema.sql) counts once per table and connection in a UTC calendar month. The generator inserts 240,000 distinct IDs per day. Changing sync frequency leaves the count unchanged if the same IDs arrive in the same month. Exclude `load_log`, transformations, activations and other products.
- **One billing period per scenario.** The 72-hour test assumes 720,000 incremental keys and no other activity that month. The 30-day projection assumes 7,200,000 keys. Price each month separately if a delayed sync crosses the UTC boundary. Price each connection independently, even when two read identical keys.
- **Initial loads and retries.** Complete an empty initial snapshot before generating orders. Historical snapshot rows are excluded from paid MAR. Record any late snapshot separately. Changes during a backfill can still count. Check how Fivetran classified retries and re-syncs. Qualifying unchanged re-imports may be exempt while the warehouse still runs.
- **Trial billing.** Verify both [account](https://fivetran.com/docs/getting-started/free-trials/account-trial) and [connection](https://fivetran.com/docs/getting-started/free-trials/new-connector-free-trial) dates. A new connection normally gets 14 days of usage at no charge after its initial sync. Track eligible trial usage separately from the paid equivalent and check which plan supports the features used during the trial.
- **Background activity.** The [Platform Connector](https://fivetran.com/docs/logs/fivetran-platform) normally creates `fivetran_metadata` and syncs daily. Its rows carry no MAR fee, but its queries may wake the warehouse. Isolate that activity or record it separately.

> **Small workloads.** Fivetran can be inexpensive when relatively few keys change. The [Free plan](https://www.fivetran.com/pricing/free-plan) covers up to 500,000 connection MAR across the account per month. Destination compute still costs extra. Paid quotes use the full billable volume.

See [MAR rules](https://fivetran.com/docs/core-concepts/usage-based-pricing) and [UTC usage reporting](https://fivetran.com/docs/core-concepts/usage-based-pricing/tracking-and-optimizing-usage).

## Check the estimator against the rate table

In the [Fivetran estimator](https://fivetran.com/pricing-estimator), select one MySQL connection, monthly pay as you go and no extra services. Enter each count as the entire month’s paid MAR. Switch plans and record the connector price before adding Databricks SQL. The 720,000 and 7.2 million quotes match the [preflight record](../preflight-results.md). The 20,000 quote prices the two-hour Enterprise scenario.

| Paid MAR | Plan | Estimator | Public rate calculation | Calculated fee |
| ---: | --- | ---: | --- | ---: |
| 20,000 | Enterprise | $18.23 | 5 + (0.02 − 0.000001) × 661.67 | $18.23 |
| 720,000 | Standard | $361.39 | 5 + (0.72 − 0.000001) × 495 | $361.40 |
| 720,000 | Enterprise | $481.39 | 5 + (0.72 − 0.000001) × 661.67 | $481.40 |
| 7,200,000 | Standard | $1,195.59 | 1,010 + (7.2 − 4) × 58 | $1,195.60 |
| 7,200,000 | Enterprise | $1,594.13 | 1,346.67 + (7.2 − 4) × 77.33 | $1,594.13 |

The [Service Consumption Table](https://www.fivetran.com/legal/service-consumption-table), version 11 effective 1 November 2026, publishes connection rates rounded to cents. For each tier, add its base spend to the incremental rate times the volume above the threshold, expressed in millions. The first paid tier starts at one row, or 0.000001 million. Zero paid MAR costs zero. The [2026 base charge](https://fivetran.com/docs/core-concepts/usage-based-pricing/pricing-updates/2026-pricing-updates) is already included. The two methods agree within one cent. We use the captured quotes throughout.

Standard’s blended connector cost falls from **$501.93 to $166.05 per million** as the volume grows tenfold. Enterprise falls from **$668.60 to $221.41**. Multiplying the 72-hour fee by ten would overstate the monthly cost.

## How auto-stop changes the bill

The [preflight list price](../preflight-results.md) was $0.70 per DBU. We model one cluster at 4 DBUs per hour, or **$2.80 per running hour**. See [Databricks cost assumptions](databricks.md) and verify the [Serverless SQL Compute SKU](https://www.databricks.com/product/pricing/databricks-lakehouse) and effective rate for the actual region. Databricks allows a [one-minute serverless timeout through the API](https://docs.databricks.com/aws/en/compute/sql-warehouse/create) with [`auto_stop_mins = 1`](https://docs.databricks.com/api/warehouses/v1/get-warehouse). The UI minimum is five minutes.

For isolated sessions, `SQL cost = wakes × (work seconds + idle seconds) × $2.80 / 3,600`. We assume each sync wakes a stopped warehouse. Some polls may issue no SQL, and overlapping work can share a session. The table includes active work and idle time.

| Period | Sync | Wakes | Work per wake | SQL at 1 min idle | SQL at 5 min idle | Savings at 1 min |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 72 hours | Hourly | 72 | 36 s | $5.38 | $18.82 | $13.44 |
| 72 hours | Daily | 3 | 120 s | $0.42 | $0.98 | $0.56 |
| 30 days | Hourly | 720 | 36 s | $53.76 | $188.16 | $134.40 |
| 30 days | Daily | 30 | 120 s | $4.20 | $9.80 | $5.60 |

For hourly runs the monthly idle component alone falls from $168 to $33.60. For daily runs it falls from $7 to $1.40. At one minute the $49.56 hourly premium consists of $32.20 extra idle time and $17.36 extra modeled active work. The original preflight subtotals of $1,363.59 hourly and $1,202.59 daily included only the Standard connector and five-minute idle time.

## Paid totals and annual commitments

Each total combines one Fivetran fee and its warehouse cost. Pay as you go (PAYG) prices the whole volume in that billing month.

[Fivetran’s billing tables](https://fivetran.com/docs/core-concepts/usage-based-pricing/billing-and-plans) show a **$12,000 annual minimum** and a **5%** discount in the first band. The band extends to $37,900 of annual list spend for Standard and $50,526 for Enterprise. A recurring 720,000-MAR month alone falls below the purchase minimum on either plan. Both recurring 7.2 million scenarios fit the first band. The order form controls actual terms.

| Plan | Sync | 72 h PAYG, 1 min idle | 30 d PAYG, 5 min idle | 30 d PAYG, 1 min idle | 30 d equivalent with commitment, 1 min idle |
| --- | --- | ---: | ---: | ---: | ---: |
| Standard | Hourly | $366.77 | $1,383.75 | $1,249.35 | $1,189.57 |
| Standard | Daily | $361.81 | $1,205.39 | $1,199.79 | $1,140.01 |
| Enterprise | Hourly | $486.77 | $1,782.29 | $1,647.89 | $1,568.18 |
| Enterprise | Daily | $481.81 | $1,603.93 | $1,598.33 | $1,518.62 |

We apply the discount to Fivetran alone. The following sensitivity holds volume at 7.2 million MAR for each of twelve periods. Real calendar months vary in length. We multiply the quoted monthly fee by 12 and 0.95 before rounding, then add SQL at the same rate as the monthly case.

| Plan | Annual list fee | Annual committed fee | Annual savings | Monthly fee equivalent | Annual total with hourly SQL | Annual total with daily SQL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard | $14,347.08 | $13,629.73 | $717.35 | $1,135.81 | $14,274.85 | $13,680.13 |
| Enterprise | $19,129.56 | $18,173.08 | $956.48 | $1,514.42 | $18,818.20 | $18,223.48 |

At this volume, reducing hourly auto-stop from five minutes to one saves **$134.40 per month**. That is more than the modeled monthly commitment savings of $59.78 on Standard or $79.71 on Enterprise. Those savings depend on the assumed 720 separate warehouse starts.

## One-minute polling for two hours

[Standard](https://www.fivetran.com/pricing) allows fixed hourly and daily intervals. An hourly schedule can have a destination-specific offset. [Native cron and one-minute syncs](https://fivetran.com/docs/core-concepts/syncoverview) require Enterprise or Business Critical. To reproduce an exact hourly minute with native cron, price Enterprise. Check any region or deployment restrictions separately.

A two-hour window offers 120 scheduled starts. Cron skips a start if the prior sync is still running. Verify both hourly batches and separate any earlier backlog. For an isolated, chargeable month containing only those **20,000** new IDs, the Enterprise estimator returned **$18.23**. If SQL runs continuously for two hours and idles once for one minute, the warehouse costs `121 / 60 × $2.80 = $5.65`. The total is **$23.88**. With the original five-minute timeout, the same warehouse costs $5.83, bringing the total to $24.06.

For an existing connection, price the entire month with and without the extra rows. For example, adding 20,000 billable keys to 7.2 million in the same month would add about $1.55 at the published Enterprise rate. An uninterrupted single cluster over 720 hours would use 2,880 DBUs ($2,016), bringing the 7.2 million Enterprise scenario to **$3,610.13** before storage. Check query history for actual warehouse uptime and destination timestamps for delivery latency.

## Reproduce the numbers and reconcile a run

Run from this directory using Python 3.9 or later. Each calculation prints CSV. The last command checks the results.

```sh
python cost_model.py
python cost_model.py --idle-minutes 5
python cost_model.py --curves
python -m unittest -v test_cost_model
```

1. Check completed source batches and destination keys with [check.sql](../check.sql) for a full 72-batch run. Save the initial snapshot count, trial dates, sync history, plan and paid MAR by connection. Reconcile with Billing & Usage after its daily refresh.
2. Run [cost.sql](../cost.sql) with `:workspace_id`, the dedicated warehouse ID as `:resource_id`, and `:start_utc` and `:end_utc` covering the first wake through the final shutdown, including catch-up. Inspect overlapping boundary records because the query counts whole billing rows. Flag setup, validation and shared activity separately.
3. Keep signed corrections in [billing usage](https://docs.databricks.com/aws/en/admin/system-tables/billing). Match [effective USD list prices](https://docs.databricks.com/aws/en/admin/system-tables/pricing) by SKU, cloud, unit and time. Treat missing records or prices as unknown. Billed DBUs already include idle time.
4. Report actual connector charges and actual warehouse charges separately. Label any reconstruction using DBUs times list rate as list cost. For a paid comparison, combine the paid connector estimate with the corresponding measured SQL cost. Compare one schedule at a time. For the lab bill, count all deployed resources, including setup and retries. Keep storage, source and generator charges separate and exclude network charges consistently.
