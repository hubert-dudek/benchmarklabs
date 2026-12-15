# Azure MySQL to Snowflake with Openflow

**Status on 15 December 2026** — Feasibility and list-price model only. There are no measured Snowflake results in this file.

## Can this run on a free trial?

The [Snowflake platform trial](https://www.snowflake.com/en/snowflake-trial/) advertises $400 of usage for up to 30 days. The [self-service trial rules](https://docs.snowflake.com/en/user-guide/admin-trial-account) exclude Openflow and external network access. [Snowflake directs trial users to its account team](https://docs.snowflake.com/en/user-guide/data-integration/openflow/about) for Openflow enablement. Confirm both capabilities before scheduling the test. Signup requires a valid email address and a choice of cloud, region and edition. The base trial requires no payment method, ends when time or balance runs out, and requires Support for early account cancellation.

## Conditions for a fair run

- Use an isolated [Openflow Snowflake deployment](https://docs.snowflake.com/en/user-guide/data-integration/openflow/about-spcs) in AWS US West (Oregon). The [MySQL connector](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/mysql/about) supports Azure Database for MySQL 8.4. Set minimum and maximum runtime nodes to one. Record the runtime size, connector version, warehouse generation, edition and auto-suspend setting.
- Keep TLS enforced. A [Gen 2 runtime accepts a Gen 1 connector](https://docs.snowflake.com/en/user-guide/data-integration/openflow/gen2/openflow-generations). Use that combination because the Gen 2 MySQL connector currently lacks binlog TLS. Follow [MySQL setup](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/mysql/setup) for the MariaDB JDBC driver and certificate checks on snapshots. Separately configure the Gen 1 `CaptureChangeMySQL` processor with **Verify Identity** and a trusted CA. Recheck after upgrades.
- Verify binary logging, ROW format, FULL row image **and** FULL row metadata. Azure may require a support request for the metadata setting. Check that retention covers the longest pause. Use a separate TLS-only user with `REPLICATION SLAVE`, `REPLICATION CLIENT` and SELECT limited to the test table. Restrict the external access integration to the source host and port. Use the approved [Snowflake egress ranges](https://docs.snowflake.com/en/user-guide/egress-ip/network-egress) for the source firewall.
- Isolate each cadence with a separate target and warehouse. Run one case at a time for attributable pool costs. Log the snapshot separately. The full workload has 72 hourly commits of 10,000 inserts, totaling 720,000 unique IDs. Reconcile each batch against the source. For the two-hour window, report new rows separately from any catch-up.
- For hourly and daily tests, record both capture time and target visibility. The connector’s **Merge Task Schedule CRON** sets UTC merge times. The runtime can still collect changes between merges. A continuous test keeps capture and merge active for two hours. Record startup, shutdown and subsequent idle charges separately.

## Published rates and sensitivity

The [Snowflake Service Consumption Table](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf), effective 10 December 2026, lists AWS Oregon on-demand platform credits at **$2 for Standard** and **$3 for Enterprise**. Save the applicable rate sheet and edition with each result. Prices below use USD.

| Component | Unit rate | Evidence to collect |
| --- | ---: | --- |
| Management pool | 0.11 credits/hour | One CPU_X64_S while the deployment is active, including time with runtimes stopped |
| Small runtime pool | 0.11 credits/node-hour | Actual CPU_X64_S node uptime, including idle polling |
| Dedicated XS warehouse | Standard 1 or AWS Gen 2 1.35 credits/hour | Metered runtime including each resume, merges and idle tail |
| High-performance Snowpipe Streaming | 0.0037 credits/uncompressed GB | Confirm the architecture and billed volume. Classic has a different meter |
| Telemetry ingestion | 0.0212 credits/GB | Use the actual logging or telemetry line item |
| Standard storage | $23 per average TB-month | Include staging, journal, target and retained data if charged |

Sources are tables 1(a), 1(b), 1(f), 2(a), 3(a) and 5, plus [Openflow billing and scaling](https://docs.snowflake.com/en/user-guide/data-integration/openflow/cost-spcs). Openflow compute and the example non-interactive XS warehouse each have a 60-second minimum with per-second billing thereafter. A suspended warehouse stops accruing compute. The management pool continues to accrue credits until the deployment is inactive.

**Example only.** Two hours of management plus one Small node cost 0.44 credits. A Standard XS warehouse running throughout adds 2 credits. The subtotal is **2.44 credits**, or **$4.88 Standard / $7.32 Enterprise**, before other meters. Keeping both pools live for 72 hours consumes 15.84 credits before warehouse usage. Substitute actual billed hours for each component. Include any other attributable infrastructure, serverless services and adjusted cloud services. Report network charges and shared source expenses separately from the ingestion comparison. For cost per million inserts, divide attributable ingestion cost by the verified new distinct row count and multiply by 1,000,000. Leave that metric blank for empty baselines.

## Evidence queries

Use a separate reporting warehouse, and classify its cost as measurement overhead. The example covers full UTC days around the run. Replace the dates with the actual metering window, including provision and teardown. Keep full hours at the edges identifiable. Hourly usage cannot precisely split a shared hour. Keep raw exports private.

```sql
ALTER SESSION SET TIMEZONE = 'UTC';
SET d0 = '2026-12-15';
SET d1 = '2026-12-19';  -- exclusive

-- Inventory charges before assigning named resources to a case.
SELECT start_time, end_time, service_type, entity_id, name,
       credits_used_compute, credits_used_cloud_services, credits_used
FROM snowflake.account_usage.metering_history
WHERE start_time >= TO_TIMESTAMP_LTZ($d0)
  AND start_time <  TO_TIMESTAMP_LTZ($d1)
ORDER BY start_time, service_type, name;

-- Account-wide check after daily cloud-services adjustments.
SELECT usage_date, service_type, credits_used_compute,
       credits_used_cloud_services, credits_adjustment_cloud_services,
       credits_billed
FROM snowflake.account_usage.metering_daily_history
WHERE usage_date >= TO_DATE($d0) AND usage_date < TO_DATE($d1)
ORDER BY usage_date, service_type;

-- Optional if organization billing access is available in this account.
SELECT usage_date, region, service_level, currency, service_type,
       billing_type, rating_type, is_adjustment, balance_source,
       SUM(usage_in_currency) AS rated_amount
FROM snowflake.organization_usage.usage_in_currency_daily
WHERE account_locator = CURRENT_ACCOUNT()
  AND usage_date >= TO_DATE($d0) AND usage_date < TO_DATE($d1)
GROUP BY usage_date, region, service_level, currency, service_type,
         billing_type, rating_type, is_adjustment, balance_source
ORDER BY usage_date, service_type, balance_source;
```

1. For [hourly metering](https://docs.snowflake.com/en/sql-reference/account-usage/metering_history), identify `OPENFLOW_COMPUTE_SNOWFLAKE` by pool name and entity. Separate `_CONTROL_POOL` from runtime pools. A shared pool cannot prove a per-connector cost. Match dedicated warehouses, pipes and other meters independently. `OPENFLOW_USAGE_HISTORY` covers BYOC only.
2. Use [daily metering](https://docs.snowflake.com/en/sql-reference/account-usage/metering_daily_history) to reconcile credits. Use [daily currency usage](https://docs.snowflake.com/en/sql-reference/organization-usage/usage_in_currency_daily) to distinguish free usage and adjustments. These are three views of overlapping charges. Never sum their totals.
3. Allow up to 3 hours for normal hourly metering, 6 for cloud services, 12 for Snowpipe Streaming and 72 for daily currency data. Label missing values as pending. Report measured credits, modeled paid cost, trial coverage and invoiced cash separately. Preserve export times and recheck adjustments before publication.
