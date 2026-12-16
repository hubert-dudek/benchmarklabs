# What does it cost to ingest 10,000 MySQL orders an hour?

**16 December 2026 · USD** · [Billing evidence](databricks-2026-12-16.md) · [Measured compute](measured-2026-12-16.csv) · [Paid estimates](calibrated-2026-12-16.csv)

**[Managed connectors](managed.md)** · Lakeflow query and integrated CDC, Snowflake Openflow and Fivetran. The comparison covers free tiers, a two-hour window and classic VM support for Lakeflow.

[Databricks and SQL metering](databricks.md) · [Snowflake](snowflake.md) · [Fivetran](fivetran.md) · [Price screenshots](#price-screenshots) · [Baseline assumptions](cost_model.py)

[Databricks billing check, 15 December](databricks-2026-12-15.md) · [Openflow cost breakdown](snowflake.md#why-openflow-costs-stay-high-with-daily-merges)

The [pilot](../README.md) writes 10,000 unique order IDs each hour to Azure MySQL in East US. Hourly delivery publishes 10,000 new orders at a time. Daily delivery groups 240,000. These schedules affect freshness, warehouse idle time and the cost of each load.

## Hourly costs using the available evidence

In **22 matched hours**, the Lakeflow query pipeline used 3.66218092 free DBUs. The Fivetran destination used 8.86440333 SQL DBUs costing $6.205083 at list. The measurement covers **compute**. The estimates below add the cost of one connector where applicable and assume 720,000 new IDs in 72 hours or 7.2 million in a 30-day month.

| Hourly delivery | Evidence for compute | 72 h total | Service, 30 days | Compute, 30 days | Total, 30 days | Monthly with commitment |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lakeflow query | 22 hours, hypothetical paid rate | $4.19 | — | $41.95 | **$41.95** | — |
| Lakeflow CDC, scheduled hourly | [Model only](databricks.md#scheduled-mysql-cdc), gross before shared allowance | $60.48 | — | $604.80 | **$604.80** | — |
| Snowflake Openflow | Continuous capture and hourly merge model only | $36.48 | $316.80 | $48.00 | **$364.80** | — |
| Fivetran Standard | 22 hours, five-minute SQL idle timeout | $381.70 | $1,195.59 | $203.08 | **$1,398.67** | $1,338.89 |
| Fivetran Enterprise | Same warehouse sample | $501.70 | $1,594.13 | $203.08 | **$1,797.21** | $1,717.50 |

**How to read the CDC figure.** [Scheduled MySQL extraction](https://docs.databricks.com/aws/en/ingestion/lakeflow-connect/mysql-integrated-pipeline) runs for at least 10 minutes per update. The model assumes two additional minutes and 12 DBUs/hour. That gives 720 × 12/60 × 12 × $0.35 = **$604.80 gross**. Neither assumption has been verified on a completed scheduled run. At 6 DBUs/hour the same schedule would cost $302.40 gross. The [shared allowance](databricks.md#apply-the-lakeflow-allowance-once) of 100 DBUs per workspace per day ($35 at $0.35/DBU) can bring the original model to **$0 additional connector spend** if 57.6 DBUs remain available each day.

**Measured continuous CDC.** The [two-hour run](cdc-2026-12-16.md) delivered two new 10,000-row batches. The final target held **260,000 distinct IDs**, including 240,000 from before the window. The two write-to-Delta intervals were 29.771 and 30.203 seconds. The run stopped as scheduled. Its timed charge is pending.

Lakeflow query’s actual connector SKU was free. The paid sensitivity uses $0.35/DBU. The [full sample](databricks-2026-12-16.md) includes one more Lakeflow run, for 23 successes and 3.82344985 free DBUs. That changes the paid estimate to **$41.89 per month**. Fivetran’s SQL sample excludes the hour when metadata syncs shared the warehouse. Its [service quotes](fivetran.md) assume all new IDs are chargeable. A modeled 5% annual commitment reduces only the service fee. Trial coverage, cash charges and final target counts remain unverified.

Billing records in this extract end at 15:00 UTC on 16 December. [Daily and fast runs](databricks-2026-12-16.md#activity-awaiting-billing) after that are pending. Openflow assumes two Small nodes for continuous capture and a Gen1 XS for two billed minutes per hourly merge. No Openflow batch had been ingested.

## What service and compute mean

These columns split the bill by component. Each charge appears once. A dash means the model has no separate service fee for that path.

| Ingestion path | Service | Compute |
| --- | --- | --- |
| Lakeflow Connect query or integrated CDC | — | Bundled serverless Databricks units (DBUs), including infrastructure |
| Snowflake Openflow | Control and runtime pool nodes, billed in credits | XS warehouse used for merges |
| Fivetran to Databricks | One connector billed on monthly active rows (MAR) | Destination SQL Serverless 2X-Small warehouse |

## Original model at the same row volume

The [baseline simulation](scenarios.csv) keeps its original assumptions for reproducibility. Here Lakeflow query uses 0.25 DBU per hourly update and Fivetran SQL uses 36 seconds of work plus one idle minute. The headline table above replaces those assumptions with the actual hourly DBUs. Use one scenario per comparison.

Each row is a separate deployment. The short case assumes 720,000 new IDs in one billing month. The 30-day case has 7.2 million. Both start with an empty source and assume all new IDs are chargeable for the paid Fivetran comparison. **Per million** uses the unrounded 72-hour total divided by 0.72. Round only for display. Reprice Fivetran at the larger volume instead of multiplying its fee by ten.

| Method | Sync | Service 72 h | Compute 72 h | Total 72 h | Per million | Total 30 days |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lakeflow query | Hourly | — | $6.30 | $6.30 | $8.75 | $63.00 |
| Lakeflow query | Daily | — | $0.53 | $0.53 | $0.73 | $5.25 |
| Lakeflow CDC | Hourly | — | $60.48 | $60.48 | $84.00 | $604.80 |
| Lakeflow CDC | Daily | — | $2.52 | $2.52 | $3.50 | $25.20 |
| Snowflake Openflow | Hourly | $31.68 | $4.80 | $36.48 | $50.67 | $364.80 |
| Snowflake Openflow | Daily | $31.68 | $0.40 | $32.08 | $44.56 | $320.80 |
| Fivetran Standard | Hourly | $361.39 | $5.38 | $366.77 | $509.40 | $1,249.35 |
| Fivetran Standard | Daily | $361.39 | $0.42 | $361.81 | $502.51 | $1,199.79 |
| Fivetran Enterprise | Hourly | $481.39 | $5.38 | $486.77 | $676.06 | $1,647.89 |
| Fivetran Enterprise | Daily | $481.39 | $0.42 | $481.81 | $669.18 | $1,598.33 |

The [scheduled CDC model](databricks.md#scheduled-mysql-cdc) assumes 12 minutes at 12 DBUs/hour for either batch size. The monthly figures exclude the shared Lakeflow allowance.

The month assumes one minute of Databricks SQL auto-stop per independent wake and Gen1 XS for Snowflake. The [five-minute case](scenarios-5min.csv) reflects the pilot warehouse setting. Neither case includes the shared source, writer, storage, network transfer, setup, failed runs, retries, or separately metered services such as streaming and telemetry. The AWS destination and the Azure source can incur cross-cloud charges.

### Commitment and idle time in the original model

The [estimator](https://fivetran.com/pricing-estimator) supplied the connector fee. The one-minute scenario adds 36 seconds of assumed SQL work per hourly sync or two minutes per daily sync. For 720 hourly runs, SQL alone is 720 × 96 seconds ÷ 3,600 × $2.80 = $53.76. Fivetran does not issue a stop command in this model. The destination warehouse times itself out after the last statement.

| Plan | 12 equal months of service | 5% annual saving | Annual service after discount | Hourly total per month with SQL | Daily total per month with SQL |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard | $14,347.08 | $717.35 | $13,629.73 | $1,189.57 | $1,140.01 |
| Enterprise | $19,129.56 | $956.48 | $18,173.08 | $1,568.18 | $1,518.62 |

These are monthly equivalents at constant volume with one modeled idle minute. The hourly commitment totals at observed usage are $1,338.89 for Standard and $1,717.50 for Enterprise. Only the connector is discounted. Check the term and $12,000 minimum against actual usage. For smaller workloads Fivetran can be inexpensive, especially with the [Free plan](https://www.fivetran.com/pricing/free-plan). The destination still bills for compute.

### What the pilot actually established

The first committed batch contained 10,000 IDs, 499,895,000 cents and 9,600,000 payload bytes. Fivetran reported a 36-second sync. [Warehouse events](databricks-2026-12-15.md) show that the first SQL session lasted 379 seconds, including idle time. By the [16 December checkpoint](managed-2026-12-16.md), Fivetran reported 19 consecutive hourly syncs of 10,000 rows each. The [later check](databricks-2026-12-16.md) covers 22 clean hourly writes and one write in a shared SQL hour. The combined result still needs a distinct-ID check.

Reconcile each platform against its usage records after shutdown. Start with [Databricks billing SQL](databricks.md), [Snowflake meters](snowflake.md) and [Fivetran usage](fivetran.md). Keep billing periods, backfill, free allowances and the time to make new data visible separate. Compare continuous CDC with an equivalent freshness target. The two-hour fast-poll scenario is covered separately in the guides.

## Reproduce the tables

Run from `mysql/costs` with Python 3.9 or later. The first two commands use the [anonymized usage extract](usage-2026-12-16.csv) and [verified run counts](samples-2026-12-16.csv). The remaining model commands reproduce the original assumptions. All run offline.

```sh
python calibrate.py usage-2026-12-16.csv --samples samples-2026-12-16.csv > measured-2026-12-16.csv
python calibrate.py usage-2026-12-16.csv --samples samples-2026-12-16.csv --hourly > calibrated-2026-12-16.csv
python cost_model.py > scenarios.csv
python cost_model.py --idle-minutes 5 > scenarios-5min.csv
python cost_model.py --curves > fivetran-quotes.csv
python cost_model.py --openflow-warehouse > openflow-warehouse.csv
python -m unittest -v test_calibrate test_cost_model
```

[Model inputs](cost_model.py) · [Tests](test_cost_model.py) · [Table versus estimator](fivetran-quotes.csv) · [Openflow merge warehouse costs](openflow-warehouse.csv)

## Price screenshots

The excerpts below show public vendor tables and configuration rules as checked on 15 December 2026. Each heading links to its source. Use the rate for the cloud, region and edition where each component runs.

### Databricks on AWS

#### [Serverless SQL in Oregon](https://www.databricks.com/product/pricing/databricks-lakehouse)

$0.70 per DBU includes infrastructure. A single 2X-Small cluster at 4 DBU/h therefore costs $2.80 per running hour.

![Serverless SQL in Oregon](evidence/2026-12-15/sql-oregon.jpg)

#### [Databricks SQL auto-stop](https://docs.databricks.com/aws/en/compute/sql-warehouse/create)

The serverless API allows one minute. The UI minimum is five minutes. Pro and classic SQL have a different minimum.

![Databricks SQL auto-stop](evidence/2026-12-15/databricks-auto-stop.jpg)

#### [Managed connectors in Oregon](https://www.databricks.com/product/pricing/lakeflow-connect)

The allowance is 100 free DBUs per workspace per day ($35 at $0.35/DBU), [shared across eligible managed sources](https://www.databricks.com/product/data-engineering/lakeflow-connect). It offsets usage and has no cash value. The matched hourly sample implies about 4 DBUs/day. The original model assumed 6. The extract shows the free SKU for this pilot.

![Managed connectors in Oregon](evidence/2026-12-15/lakeflow-oregon.jpg)

#### [Lakeflow Jobs in Oregon](https://www.databricks.com/product/pricing/lakeflow-jobs)

The right column prices AWS serverless jobs. Use it for the controller jobs that start and stop the two-hour Lakeflow CDC test. Meter the pipeline separately.

![Lakeflow Jobs in Oregon](evidence/2026-12-15/jobs-oregon.jpg)

### Fivetran

#### [Connection MAR pricing](https://www.fivetran.com/legal/service-consumption-table)

Version 11, effective 1 November 2026. In the 4M tier, Standard costs $1,010 plus $58 per extra million. The printed rates give $1,195.60 at 7.2M, one cent above the estimator.

![Connection MAR pricing](evidence/2026-12-15/fivetran-mar.jpg)

#### [Annual commitments](https://fivetran.com/docs/core-concepts/usage-based-pricing/billing-and-plans)

Compare annual list spend to the applicable band, then check the $12,000 minimum. At 7.2M MAR each month both paid plans fall in the 5% band.

![Annual commitments](evidence/2026-12-15/fivetran-commitment.jpg)

### Snowflake on Azure

[Openflow price evidence](evidence/2026-12-16/openflow/README.md) · Nine source extracts with page numbers, checksums and reproduction details. [One-batch test protocol](snowflake.md#test-one-incremental-batch) · [Validation SQL](openflow-check.sql) · [Cost reconciliation SQL](openflow-metering.sql)

The [Snowflake Service Consumption Table](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf) used here took effect on 10 December 2026.

#### [Azure East US credit price, table 2(a)](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=5)

Read the East US (Virginia) row. In order, the price columns are Standard, Enterprise, Business Critical and Virtual Private Snowflake. The model uses the first price, $2.00.

![Azure East US credit price, table 2(a)](evidence/2026-12-15/azure-price.png)

#### [Warehouse credits per hour, tables 1(a) and 1(b)](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=2)

XS consumes 1 credit per hour on Gen1. On Azure, Gen2 XS uses 1.25.

![Warehouse credits per hour, tables 1(a) and 1(b)](evidence/2026-12-15/warehouse-credits.png)

#### [Openflow compute, table 1(f)](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=2)

The rightmost column gives 0.11 credits per CPU_X64_S node-hour. This simulation keeps two such nodes running for 720 hours.

![Openflow compute, table 1(f)](evidence/2026-12-15/pool-credits.png)

#### [Snowflake warehouse idle timeout](https://docs.snowflake.com/en/sql-reference/sql/create-warehouse)

AUTO_SUSPEND counts idle seconds. The background check can add time after the threshold.

![Snowflake warehouse idle timeout](evidence/2026-12-15/snowflake-auto-suspend.jpg)

#### [Snowflake warehouse billing](https://docs.snowflake.com/en/user-guide/warehouses-overview)

Each start has a 60-second minimum. A 60-second idle timeout can still leave more than one billable minute per run.

![Snowflake warehouse billing](evidence/2026-12-15/snowflake-billing.jpg)
