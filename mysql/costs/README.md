# What does it cost to ingest 10,000 MySQL orders an hour?

**16 December 2026 · USD · simulations before discounts and credits**

**[Managed connectors only](managed.md)** · Lakeflow query and integrated CDC, Snowflake Openflow and Fivetran. Includes free tiers, a two-hour comparison and classic VM support for MySQL. The wider lab below also includes custom code.

[Databricks and SQL metering](databricks.md) · [Snowflake](snowflake.md) · [Fivetran](fivetran.md) · [Price screenshots](#price-screenshots) · [Download the numbers](scenarios.csv)

[Databricks billing check, 15 December](databricks-2026-12-15.md) · [Openflow cost breakdown](snowflake.md#why-openflow-costs-stay-high-with-daily-merges)

The [pilot](../README.md) writes 10,000 unique order IDs each hour to Azure MySQL in East US. An hourly reader picks up 10,000 at a time. A daily reader must handle 240,000 at once. That changes both freshness and the number of times a warehouse can sit idle.

Three details drive the comparison.

- **Warehouse idle time.** On a dedicated Databricks SQL Serverless warehouse, reducing idle time from five minutes to one saves $134.40 over 720 hourly wakes. That is more than the $59.78 monthly saving from a modeled Fivetran Standard commitment.
- **Batch duration.** The $4 Snowpark estimate allows four billed minutes for the entire daily load. Each extra minute per day adds $1 per 30 days on Azure Gen1 XS. No Snowpark run has validated this budget.
- **Continuous capture.** The Openflow deployment keeps two pool nodes running even when merges are daily. That adds $316.80 over 30 days. A scheduled JDBC read by increasing ID cannot capture changes to earlier IDs.

## What service and compute mean

These columns split the bill by component. Each charge appears once. A dash means the model has no separate service fee for that path.

| Ingestion path | Service | Compute |
| --- | --- | --- |
| Lakeflow Connect query, integrated CDC or Spark JDBC serverless | — | Bundled serverless Databricks units (DBUs), including infrastructure |
| Spark JDBC classic on Azure | Databricks Jobs DBUs | Linux virtual machines for the driver and two workers |
| Snowflake Openflow | Control and runtime pool nodes, billed in credits | XS warehouse used for merges |
| Snowpark JDBC | — | XS warehouse for direct MySQL reads and writes |
| Fivetran to Databricks | One connector billed on monthly active rows (MAR) | Destination SQL Serverless 2X-Small warehouse |

## Cost at the same row volume

Each row is a separate deployment. The short case assumes 720,000 new IDs in one billing month. The 30-day case has 7.2 million. Both start with an empty source and assume all new IDs are chargeable for the paid Fivetran comparison. **Per million** uses the unrounded 72-hour total divided by 0.72. Round only for display. Reprice Fivetran at the larger volume instead of multiplying its fee by ten.

| Method | Sync | Service 72 h | Compute 72 h | Total 72 h | Per million | Total 30 days |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lakeflow query | Hourly | — | $6.30 | $6.30 | $8.75 | $63.00 |
| Lakeflow query | Daily | — | $0.53 | $0.53 | $0.73 | $5.25 |
| Lakeflow CDC | Hourly | — | $60.48 | $60.48 | $84.00 | $604.80 |
| Lakeflow CDC | Daily | — | $2.52 | $2.52 | $3.50 | $25.20 |
| JDBC serverless | Hourly | — | $25.20 | $25.20 | $35.00 | $252.00 |
| JDBC serverless | Daily | — | $1.58 | $1.58 | $2.19 | $15.75 |
| JDBC classic | Hourly | $3.78 | $3.02 | $6.80 | $9.45 | $68.04 |
| JDBC classic | Daily | $0.23 | $0.18 | $0.41 | $0.56 | $4.05 |
| Snowflake Openflow | Hourly | $31.68 | $4.80 | $36.48 | $50.67 | $364.80 |
| Snowflake Openflow | Daily | $31.68 | $0.40 | $32.08 | $44.56 | $320.80 |
| Snowpark JDBC | Hourly | — | $4.80 | $4.80 | $6.67 | $48.00 |
| Snowpark JDBC | Daily | — | $0.40 | $0.40 | $0.56 | $4.00 |
| Fivetran Standard | Hourly | $361.39 | $5.38 | $366.77 | $509.40 | $1,249.35 |
| Fivetran Standard | Daily | $361.39 | $0.42 | $361.81 | $502.51 | $1,199.79 |
| Fivetran Enterprise | Hourly | $481.39 | $5.38 | $486.77 | $676.06 | $1,647.89 |
| Fivetran Enterprise | Daily | $481.39 | $0.42 | $481.81 | $669.18 | $1,598.33 |

The [scheduled CDC model](databricks.md#scheduled-mysql-cdc) assumes 12 minutes at 12 DBUs/hour for either batch size. The monthly figures exclude the shared Lakeflow allowance.

The month assumes one minute of Databricks SQL auto-stop per independent wake and Gen1 XS for Snowflake. The [five-minute case](scenarios-5min.csv) reflects the pilot warehouse setting. Neither case includes the shared source, writer, storage, network transfer, setup, failed runs, retries, or separately metered services such as streaming and telemetry. The AWS destination and the Azure source can incur cross-cloud charges. The Azure VM rates and runtime allowances remain estimates.

### Two ways to reduce the Fivetran bill

The [estimator](https://fivetran.com/pricing-estimator) supplied the connector fee. The one-minute scenario adds 36 seconds of assumed SQL work per hourly sync or two minutes per daily sync. For 720 hourly runs, SQL alone is 720 × 96 seconds ÷ 3,600 × $2.80 = $53.76. Fivetran does not issue a stop command in this model. The destination warehouse times itself out after the last statement.

| Plan | 12 equal months of service | 5% annual saving | Annual service after discount | Hourly total per month with SQL | Daily total per month with SQL |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard | $14,347.08 | $717.35 | $13,629.73 | $1,189.57 | $1,140.01 |
| Enterprise | $19,129.56 | $956.48 | $18,173.08 | $1,568.18 | $1,518.62 |

These are monthly equivalents at constant volume. Only the connector is discounted. Check the term and $12,000 minimum against actual usage. For smaller workloads Fivetran can be inexpensive, especially with the [Free plan](https://www.fivetran.com/pricing/free-plan). The destination still bills for compute.

### What the pilot actually established

The first committed batch contained 10,000 IDs, 499,895,000 cents and 9,600,000 payload bytes. Fivetran reported 36 seconds for the sync. Its actual SQL uptime needs warehouse history. The Azure classic baseline failed during the TLS handshake. A diagnostic run succeeded with a network check and timeouts. Neither that recovery nor a short sync establishes a 30-day cost.

Reconcile each platform against its usage records after shutdown. Start with [Databricks billing SQL](databricks.md), [Snowflake meters](snowflake.md) and [Fivetran usage](fivetran.md). Keep billing periods, backfill, free allowances and the time to make new data visible separate. Compare continuous CDC with an equivalent freshness target. The two-hour fast-poll scenario is covered separately in the guides.

## Reproduce the tables

Run from `mysql/costs` with Python 3.9 or later. These commands read constants locally and make no cloud calls.

```sh
python cost_model.py > scenarios.csv
python cost_model.py --idle-minutes 5 > scenarios-5min.csv
python cost_model.py --curves > fivetran-quotes.csv
python cost_model.py --snowpark > snowpark-runtime.csv
python -m unittest -v test_cost_model
```

[Model inputs](cost_model.py) · [Tests](test_cost_model.py) · [Table versus estimator](fivetran-quotes.csv) · [XS sensitivity](snowpark-runtime.csv)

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

The 100 free DBUs per day are shared across the workspace. The modeled hourly query uses 6 DBUs per day, so the eligible net charge could be zero.

![Managed connectors in Oregon](evidence/2026-12-15/lakeflow-oregon.jpg)

#### [Lakeflow Jobs in Oregon](https://www.databricks.com/product/pricing/lakeflow-jobs)

Read the right column for Spark JDBC serverless. The left column prices AWS classic jobs. The classic pilot uses Azure Premium and separate VMs.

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
