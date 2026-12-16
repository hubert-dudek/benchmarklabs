# Snowflake Openflow price evidence

**Azure East US (Virginia) · Standard edition · On-demand USD · Captured 16 December 2026**

The [Snowflake Service Consumption Table](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf) took effect on 10 December 2026. These extracts establish the prices used in the model. Actual spend depends on metered usage, the account agreement and any promotional balance.

![Effective date from the first page](p01-effective-date.png)

## Which rate applies?

[Table 1(h), page 3](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=3) distinguishes the two deployment types. A Snowflake-managed deployment uses the Openflow column in Table 1(f). The per-vCPU rate applies to BYOC.

![Snowflake-managed and BYOC pricing references](p03-openflow-deployments.png)

[Table 1(f), page 2](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=2) lists **0.11 platform credits per hour** per running `CPU_X64_S` node for Openflow. The [Openflow scaling guide](https://docs.snowflake.com/en/user-guide/data-integration/openflow/cost-spcs) maps both the control pool and a Small runtime to this family. On Azure, each Small runtime pod occupies one worker.

![Openflow node rates in the right-hand column](p02-openflow-pools.png)

[Page 1](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=1) gives the specific minimum for Openflow compute.

![Openflow billing minimum and time unit](p01-openflow-minimum.png)

## What is one credit worth?

The following two unaltered excerpts show the header and the last four rows of [Table 2(a), page 5](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=5). Intervening regions are omitted. Read the first dollar column in the **East US (Virginia)** row, second from the bottom.

![Table 2(a) on-demand edition headings](p05-editions.png)

![Azure East US Standard is $2.00 per platform credit](p05-east-us-row.png)

For one dedicated deployment with one control node and one Small worker, one full hour at these rates costs **2 × 0.11 × $2 = $0.44**. Keeping both nodes active for 720 hours would cost $316.80 before warehouse and other charges. Suspending a runtime can leave its worker billing during scale-down. The control node continues to accrue costs while the deployment remains active. Attribute shared pools only once.

## What does the merge warehouse add?

[Tables 1(a) and 1(b), page 2](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=2) price an XS warehouse at **$2.00 per running hour** for Gen1 or **$2.50** for Gen2 on Azure at the Standard rate. Record the actual warehouse generation, resume events and idle time. Warehouse generation is independent of the connector and runtime generations.

![Standard and Gen2 warehouse credits per hour](p02-warehouse-rates.png)

## Which other meters matter?

These two excerpts show the headings and final rows of [Table 5, page 17](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=17). Check footnotes 20–22 and the actual service types in usage history. High-performance Snowpipe Streaming charges per uncompressed GB. Classic Streaming has separate compute and client charges. Include applicable telemetry or logging charges and reconcile storage and transfer separately.

![Serverless feature table headings](p17-service-header.png)

![Streaming and telemetry rows in Table 5](p17-service-rates.png)

## Reproduce the extracts

The [manifest](manifest.json) records the PDF fingerprint, page numbers, crop rectangles and PNG checksums. Each image is a direct, lossless PNG rendering of one contiguous source rectangle. The example below renders Table 1(f) with Poppler 26.11.0.

```sh
pdftoppm -f 2 -l 2 -singlefile -png -r 216 -x 120 -y 1644 -W 1596 -H 468 CreditConsumptionTable.pdf p02-openflow-pools
```

Snowflake updates the PDF at the same URL. Compare its SHA-256 with the manifest before trying to reproduce a capture. Renderer and font differences can affect PNG hashes.
