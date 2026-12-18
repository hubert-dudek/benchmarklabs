# Snowflake Openflow closeout · 18 December 2026

This final cost and deletion check supersedes the pending Snowflake status and 11-hour snapshot in this directory.

**Teardown verified.** Both deployments terminated. Six schedules, two pilot databases, one warehouse, one integration, one network rule and one role were removed. The final inventory showed zero pilot compute or schedules. The account was retained. [Historical storage fees](https://docs.snowflake.com/en/user-guide/data-cdp-storage-costs) and late postings can still occur.

## Recorded gross cost

| Meter | Credits |
|---|---:|
| Management | 4.805869522 |
| Runtime | 5.266005634 |
| Dedicated warehouse including cloud services | 1.285197838 |
| Serverless tasks | 0.188567511 |
| Attributable streaming | 0.003696288 |
| **Total** | **11.549336793** |

At $2 per credit, total identifiable activity was **$23.10**. It comprised $0.97 before the delivery window, $21.11 during 40 delivery hours and $1.02 afterward. Reporting, shared telemetry, storage and transfer are excluded. This is a gross comparison before adjustments or credits. Cash paid remains unconfirmed.

## Comparison with the initial model

| Observed mode | Sample | Gross USD | Equivalent over 720 hours |
|---|---:|---:|---:|
| Hourly reader alone, scheduled capture | 7 hours | 2.43479 | 250.44 |
| Hourly reader alone, uninterrupted capture during a fault | 6 hours | 2.85786 | 342.94 |
| Both readers delivering hourly | 24 hours | 14.23257 | 426.98 combined |

These samples are subsets of the 40 delivery hours. The original $364.80 model assumed uninterrupted capture. The closest interval came in 6.0% below that estimate. Scheduled hourly capture was 31.3% below it. The short samples limit the precision of monthly projections.

Both targets passed with 400,000 unique orders each. The hourly target received 40 merges. The daily target received 25, including 23 outside the intended windows. The $320.80 daily figure remains a model. A separate daily run is needed to validate it.
