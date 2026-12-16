# Azure classic JDBC pilot through 11:10 CET on 16 December

This separate engineering baseline uses custom JDBC code. The [managed connector comparison](managed.md) excludes it. The numbers below are Azure costs in EUR. The [earlier Databricks snapshot](databricks-2026-12-15.md) used list prices in USD.

## What posted to Azure

Azure Cost Management returned **€2.598173** in pretax actual cost tagged to the hourly job. The query covered 14 December 00:00 UTC through 16 December 10:20 UTC. It includes setup or failed work carrying the same job tag. The most recent run finished after the query boundary. Charges may still arrive for earlier usage.

| Service | Posted EUR |
| --- | ---: |
| Azure Databricks | 0.794425 |
| Virtual machines | 1.032240 |
| Storage | 0.769281 |
| Bandwidth | 0.002228 |
| **Total from unrounded amounts** | **2.598173** |

To reproduce, query Azure Cost Management for ActualCost, sum PreTaxCost and group by resource group and service name. Include the workspace and managed resource groups, filtering both by the exact hourly JobId tag. Exclude unrelated resources. Untagged usage, other job IDs and the diagnostic run require separate attribution. Avoid adding a second DBU estimate to the Azure Databricks line.

The dedicated source resource group separately showed **€0.001132** for storage and zero posted charges for its other services in this window. This is a partial reading. It excludes AWS charges for the fallback writer and the managed destinations. Recheck after billing settles.

## What the job history shows

The hourly job reported **15 successes and 3 timeouts in 18 scheduled starts**. Successful runs averaged 13m 40s. The configured timeout was 16 minutes. All five starts after the last timeout succeeded. The earlier failed manual setup and the successful diagnostic are excluded from these counts.

| Date | Start CET | Job outcome | Displayed duration |
| --- | --- | --- | ---: |
| 15 Dec | 18:10 | Succeeded | 15m 32s |
| 15 Dec | 19:10 | Succeeded | 14m 19s |
| 15 Dec | 20:10 | Timed out | 16m 31s |
| 15 Dec | 21:10 | Succeeded | 14m 42s |
| 15 Dec | 22:10 | Succeeded | 13m 46s |
| 15 Dec | 23:10 | Timed out | 17m 04s |
| 16 Dec | 00:10 | Succeeded | 14m 24s |
| 16 Dec | 01:10 | Succeeded | 12m 21s |
| 16 Dec | 02:10 | Succeeded | 14m 04s |
| 16 Dec | 03:10 | Succeeded | 12m 00s |
| 16 Dec | 04:10 | Succeeded | 13m 49s |
| 16 Dec | 05:10 | Succeeded | 14m 04s |
| 16 Dec | 06:10 | Timed out | 16m 46s |
| 16 Dec | 07:10 | Succeeded | 13m 32s |
| 16 Dec | 08:10 | Succeeded | 14m 35s |
| 16 Dec | 09:10 | Succeeded | 12m 43s |
| 16 Dec | 10:10 | Succeeded | 12m 03s |
| 16 Dec | 11:10 | Succeeded | 12m 59s |

A timeout can occur before or after a target write. Check the target by batch and ID with [check.sql](../check.sql) before concluding that data was lost or recovered. Wall time alone cannot establish VM uptime, DBUs or cost per successful batch.
