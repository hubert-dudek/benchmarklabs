# MySQL billing check, 16 December 2026

**22 comparable hourly runs** · AWS Oregon · USD · [Usage extract](usage-2026-12-16.csv) · [Run evidence](samples-2026-12-16.csv) · [Meter totals](measured-2026-12-16.csv) · [Paid scenarios](calibrated-2026-12-16.csv)

The hourly Lakeflow query pipeline used **3.66218092 free DBUs** across the 22 hours that can be compared directly. The Fivetran destination used **8.86440333 SQL DBUs**, or **$6.205083** at the effective list price. These two meters measure different kinds of compute. Fivetran’s own service fee and any credits applied to either account require separate evidence.

## What the two meters cover

The billing query requested 14 December 00:00 through 16 December 17:00 UTC, with the end excluded. The last matching posted interval ended at **15:00 UTC on 16 December**. The first hourly delivery window began at 16:00 UTC on 15 December. All times below are UTC. Each row partitions the same 23 hours.

| Window | Hours | Lakeflow query, free DBUs | Fivetran warehouse, SQL DBUs | Included in matched cost |
| --- | ---: | ---: | ---: | --- |
| First delivery, 15 Dec 16:00–17:00 | 1 | 0.15418593 | 0.42127222 | Yes |
| 15 Dec 17:00 to 16 Dec 00:00 and 16 Dec 01:00–15:00 | 21 | 3.50799499 | 8.44313111 | Yes |
| 16 Dec 00:00–01:00 | 1 | 0.16126893 | 0.79687556 | No. Metadata syncs also used SQL |
| **Matched hours** | **22** | **3.66218092** | **8.86440333** | First two rows |

Lakeflow recorded 23 successful scheduled runs. Its full timed sample used **3.82344985 free DBUs** across 46 billing records. Excluding the midnight hour removes one successful run. Fivetran’s clean hours had 21 target INSERTs and one MERGE, each affecting 10,000 rows. The midnight INSERT also affected 10,000 rows. Its warehouse interval included other activity, so the matched sample excludes the entire interval. Counting staging COPY rows again would inflate the result.

The [run counts](samples-2026-12-16.csv) come from independent history. A successful pipeline run alone cannot establish the number of unique target IDs. SQL activity alone cannot establish Fivetran’s connector status. The [earlier sync checkpoint](managed-2026-12-16.md) covers a shorter period. Check [distinct IDs and batches](../check.sql) after the final drain. The target for a complete run is 720,000 unique IDs in batches 0–71.

### Warehouse time

The 22 paired intervals from scale events total **7,973.354 seconds** (362.425 seconds per run) at the pilot’s five-minute idle setting. The 2X-Small equivalent of 8.86440333 DBUs at 4 DBUs/hour is **7,977.963 seconds**. The two measures differ by 4.609 seconds. Use the posted DBUs to price the warehouse. They already cover the billable idle period. The event durations provide a cross-check and add no extra cost.

## Paid estimates if the observed workload repeats

The 72-hour scenario assumes 720,000 new IDs. The 30-day scenario assumes 7.2 million. Both use a separate billing month and one connection. For each horizon, multiply the compute cost per successful run by 72 or 720, then add the [Fivetran quote](fivetran.md) for that volume once. The sample includes the first run. The totals exclude extra setup hours, mixed SQL, source generation, storage and transfer. They do not predict the final invoice.

| Hourly scenario | Runs sampled | Compute per run | Service + compute, 72 h | Service + compute, 30 days | With annual commitment, per month |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lakeflow query, paid sensitivity | 22 | $0.058262 | $4.19 | $41.95 | — |
| Fivetran Standard | 22 | $0.282049 | $381.70 | $1,398.67 | $1,338.89 |
| Fivetran Enterprise | 22 | $0.282049 | $501.70 | $1,797.21 | $1,717.50 |
| Lakeflow query, full sample sensitivity | 23 | $0.058183 | $4.19 | $41.89 | — |

- **Lakeflow.** The usage table identifies a free SKU, with no paid price in the extract. This contributes $0 for connector DBUs. The hypothetical gross rate of [$0.35/DBU](README.md#databricks-on-aws) values the 22-hour sample at $1.281763322. The full 23-hour sample would cost $1.3382074475. Both are alternative estimates for the same pipeline.
- **Fivetran.** At the posted $0.70/DBU, destination SQL projects to $20.31 over 72 hours and $203.08 over 30 days. The two service plans are alternatives. The [commitment](README.md#annual-commitments) assumes 12 months of 7.2 million chargeable monthly active rows (MAR) each, with a 5% reduction on service alone. SQL stays at list. No trial invoice, discount entitlement or actual paid MAR count is established here.
- **Sensitivity to the first run.** With only the remaining 21 matched hours, the monthly compute estimates are $42.10 for paid Lakeflow and $202.64 for destination SQL. The [original simulation](scenarios.csv) uses independent assumptions, including one idle minute. The [five-minute simulation](scenarios-5min.csv) uses a 36-second proxy for active SQL time. Both are separate from the observed meter.

## Posted usage, including setup

The [aggregate export](usage-2026-12-16.csv) covers 166 billing records in 14 groups. There were no retractions or restatements in this snapshot. The mixed SQL row includes both ingestion and platform metadata activity. All DBUs are net of signed corrections.

| Resource | Phase | DBUs | Effective list USD |
| --- | --- | ---: | ---: |
| Lakeflow query, hourly | Timed, all 23 hours | 3.82344985 | $0 free |
| Lakeflow query, hourly, daily and fast | Setup | 4.83913519 | $0 free |
| Integrated CDC | Pilot | 3.07447765 | $0 free |
| Earlier CDC TLS test | Setup | 1.44909669 | $0 free |
| Fivetran destination, hourly | Timed, 22 hours | 8.86440333 | $6.205083 |
| Fivetran destinations, all three | Setup | 3.73558111 | $2.614907 |
| Fivetran destinations, all three | Mixed metadata hour | 1.59455444 | $1.116188 |
| Source writer job | Source generation | 0.11288655 | $0.039509 |

Across all phases the Lakeflow total is **13.18615938 free DBUs**. Fivetran destination SQL totals **14.19453888 DBUs** or **$9.936178**. The separate writer job brings the scoped priced total to **$9.975687**. These sums use the displayed six-decimal USD amounts from the extract. Small rounding differences can appear when multiplying DBUs by rates. This is a partial meter check. It excludes unrelated services and cannot establish total spend against the $250 budget. The [15 December check](databricks-2026-12-15.md) overlaps this snapshot. Never add the snapshots together.

The source timer timed out before batch 0. Separate recovery at 16:06:54 UTC on 15 December produced 10,000 rows, 499,895,000 cents and 9,600,000 payload bytes. The fallback writer inserts only unclaimed batches. Its job charge excludes the original timer and MySQL infrastructure. The CDC meter includes pilot activity. Billing interval boundaries do not prove a continuous two-hour run or exact start and stop times.

## Activity awaiting billing

No timed usage for **16 December 15:00–17:00 UTC** had appeared in this extract. These observations remain outside the estimates.

| Schedule | Lakeflow query | Fivetran destination SQL |
| --- | --- | --- |
| Hourly | Two additional successful runs | No additional cost inferred |
| Daily | One successful run | 240,000-row MERGE and 388.310 seconds in paired scale events |
| Fast, 16:00–17:00 only | 53 successes and seven skipped starts | 240,000-row catch-up MERGE, then a 10,000-row INSERT. Paired events cover only 588.729 seconds |

The fast observations cover the first hour only. The backlog predates the fast window. Use only new in-window commits for latency and keep catch-up costs visible. Neither a skipped start nor an empty poll proves a data delivery. [Snowflake Openflow](snowflake.md#openflow-cdc-prerequisites) has source configuration evidence only. No Openflow ingestion result is included.

## Reproduce the numbers

The [billing SQL](../cost.sql) selects one workspace and uses the first matching pipeline, warehouse or job per record. The join to [effective USD list prices](https://docs.databricks.com/aws/en/admin/system-tables/pricing) uses cloud, SKU, unit and the usage start timestamp in a half-open price interval. Multiple or missing price matches leave the rate blank. Preserve signed [billing corrections](https://docs.databricks.com/aws/en/admin/system-tables/billing). Replace private IDs with consistent aliases across both inputs before publication.

| SKU in this extract | Treatment |
| --- | --- |
| `LAKEFLOW_CONNECT_FREE_USAGE` | Blank rate and amount in raw data. Recognized as free in the report |
| `PREMIUM_SERVERLESS_SQL_COMPUTE_US_WEST_OREGON` | $0.70/DBU, warehouse only |
| `PREMIUM_JOBS_SERVERLESS_COMPUTE_US_WEST_OREGON` | $0.35/DBU, source job only |

The SQL groups by phase. Its minimum and maximum timestamps can span gaps. The [hourly split](hourly-split-2026-12-16.csv) supplies the midnight adjustment. [Verification queries](../verify-cost.sql) reproduce the split, write counts and paired warehouse times. [The calculator](calibrate.py) checks that the split reconciles to the meter totals and successful run counts. The regular output preserves every timed Lakeflow run. The `--hourly` option verifies the dated totals, selects the matched hours and uses the existing [quote table](cost_model.py) for service and commitment. Run these offline from `mysql/costs`.

```sh
python calibrate.py usage-2026-12-16.csv --samples samples-2026-12-16.csv > measured-2026-12-16.csv
python calibrate.py usage-2026-12-16.csv --samples samples-2026-12-16.csv --hourly > calibrated-2026-12-16.csv
python -m unittest -v test_calibrate test_cost_model
```
