# Azure MySQL to Snowflake in East US

**16 December 2026 · Simulation only.** No Snowflake ingestion run or invoice backs these numbers. The 10,000-row source batch supplies a validation target. Prices come from the public rate card. The billed minutes are assumptions.

[Openflow rate-card screenshots and checksums](evidence/2026-12-16/openflow/README.md) · [Cost comparison and screenshot gallery](README.md) · [Calculator](cost_model.py) · [MySQL workload](../README.md) · [Setup observations](../preflight-results.md)

The pilot asks two different questions. How much does a scheduled JDBC read cost? How much does it cost to keep change capture running and publish the changes on a schedule? At one hourly batch of 10,000 new orders, the **30-day Gen1 XS compute projection is $48.00 for Snowpark JDBC and $364.80 for Openflow**. The $316.80 difference comes from two always-on Openflow pool nodes. It buys continuous capture, even between merges. A JDBC cursor on `id` works here because the [writer](../function/workload.js) only appends rows. It would miss updates and deletes to old IDs.

The earlier planning note used AWS Oregon. The current model places Snowflake beside Azure Database for MySQL in **Azure East US (Virginia), Standard edition**. Oregon also lists Standard credits at $2, but its AWS Gen2 XS uses 1.35 credits/hour. The Azure Gen2 XS uses 1.25. Verify the actual account region, edition and warehouse generation before rating a run.

## Why Openflow costs stay high with daily merges

The connector reads the MySQL binary log continuously and writes changes to a journal. A separate warehouse periodically merges those changes into the destination tables. Changing the [merge schedule](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/mysql/setup) delays when readers see the rows. It leaves the capture runtime running.

For one **dedicated Snowflake-managed deployment** in Azure East US, the [Openflow billing examples](https://docs.snowflake.com/en/user-guide/data-integration/openflow/cost-spcs) show a control node and one worker for an active Small S1 runtime. This scenario uses 720 hours, no scale-out, Standard credits at $2 and a Gen1 XS warehouse. Each Small node consumes 0.11 credits an hour, or $0.22 per hour and $5.28 per day.

| Component | Purpose | Hourly merges, 30 days | Daily merges, 30 days |
| --- | --- | ---: | ---: |
| Control pool | Keeps the deployment available, 720 × $0.22 | $158.40 | $158.40 |
| Runtime pool | Captures changes continuously, 720 × $0.22 | $158.40 | $158.40 |
| XS warehouse | Applies changes, 720 × 2 min or 30 × 4 min at $2/h | $48.00 | $4.00 |
| **Modeled compute** | **Both pools plus warehouse** | **$364.80** | **$320.80** |

**Only $44 changes.** The pools account for 86.8% of the hourly case and 98.8% of the daily case. The $316.80 applies to the dedicated deployment as a whole. If the deployment already serves other connectors, measure the additional nodes and warehouse time this connector requires. Allocate shared control cost once.

**Can the pools turn off?** Warehouse auto-suspend affects only the XS line. Suspending the runtime interrupts capture. If nothing else needs the runtime pool, it can scale to zero after ten minutes without demand. The control node remains at $158.40 per 30 days while the deployment exists. A scheduled stop also needs enough MySQL binlog retention for recovery, plus time to catch up. Measure this as a separate operating mode.

The table covers compute only. Reconcile actual streaming, telemetry, storage, transfer and cloud services separately. For the [published node and warehouse rates](README.md#snowflake-on-azure), see the source screenshots.

## Reproduce the compute comparison

Run these commands from `mysql/costs` with Python 3.9 or later. They calculate prices offline.

```sh
python cost_model.py
python cost_model.py --snowpark
```

Each row is a separate case. The 72-hour test has 72 hourly commits, 720,000 unique IDs and either 72 reads or 3 daily reads. The 30-day projection has 7.2 million IDs and either 720 reads or 30 daily reads. For Openflow, the cadence controls journal merges while capture continues. Both methods use the same assumed **total billed time per warehouse wake**, including any idle tail. Actual durations may differ.

| Method | Cadence | XS minutes per wake | Pools, 72 h | XS, 72 h | Total, 72 h | Per million IDs | Total, 30 days |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Snowpark JDBC | Hourly | 2 | — | $4.80 | $4.80 | $6.67 | $48.00 |
| Snowpark JDBC | Daily | 4 | — | $0.40 | $0.40 | $0.56 | $4.00 |
| Openflow | Hourly | 2 | $31.68 | $4.80 | $36.48 | $50.67 | $364.80 |
| Openflow | Daily | 4 | $31.68 | $0.40 | $32.08 | $44.56 | $320.80 |

- **Warehouse.** Multiply the count of distinct wakes by billed minutes per wake, divide by 60, then multiply by credits/hour and USD/credit. For hourly reads over 72 hours, `72 × 2 / 60 × 1 × $2 = $4.80`. For three daily reads, `3 × 4 / 60 × 1 × $2 = $0.40`.
- **Openflow.** Add billed node-hours for each pool. With one control node and one Small runtime node, `2 × 0.11 × $2 = $0.44/hour`. That is 15.84 credits over 72 hours or 158.4 credits over 30 days. Switching from hourly to daily merges saves $44 a month under these assumptions. The capture pools still cost $316.80.
- **Per million.** Divide each unrounded 72-hour subtotal by 0.72. For a live run use the verified number of new distinct IDs in millions. Leave the metric blank for an empty baseline.
- **Two-hour continuous case.** If the XS stays awake throughout, `2 × (0.11 + 0.11 + 1) = 2.44` credits. That costs **$4.88 on Standard** or **$7.32 on Enterprise** before the remaining meters. Report new rows separately from catch-up, even if the destination loads both together.

### Why warehouse settings matter

[New standard warehouses default to Gen2 where available](https://docs.snowflake.com/en/user-guide/warehouses-gen2). Pin the generation and record the actual warehouse configuration. The following comparison keeps the same timings to isolate the rate change.

| Azure XS | USD/hour | 1 billed minute | 5 billed minutes | JDBC hourly / daily, 30 days | Openflow hourly / daily, 30 days |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gen1 | $2.00 | $0.0333 | $0.1667 | $48 / $4 | $364.80 / $320.80 |
| Gen2 | $2.50 | $0.0417 | $0.2083 | $60 / $5 | $376.80 / $321.80 |

[Warehouse billing](https://docs.snowflake.com/en/user-guide/warehouses-overview) applies a **60-second minimum** each time a regular warehouse starts or resumes, then bills by the second. For each continuous awake interval use `max(60, ceil(awake_seconds))`. Several statements in one interval share the minimum. A suspended warehouse consumes zero warehouse compute.

[`AUTO_SUSPEND`](https://docs.snowflake.com/en/sql-reference/sql/create-warehouse) is an inactivity threshold in **seconds**. Snowflake checks for idle warehouses roughly every 30 seconds. A setting of 60 allows about a minute of idle time after work, and the check can add time. The billing minimum applies to the whole interval. Avoid adding another minute to a duration that already exceeds the minimum.

Snowflake's [MySQL connector example](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/mysql/setup) sets `AUTO_SUSPEND = 300`. Five idle minutes at every hourly wake would cost **$120/month in idle Gen1 XS compute alone** (720 × 5 / 60 × $2). The 2- and 4-minute scenarios require earlier suspension. Verify the actual idle tail and use the `--snowpark` sensitivity rows if it differs.

## List prices and separate charges

The [Snowflake Service Consumption Table](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf) used here took effect **10 December 2026**. The link can change when a new rate card takes effect. Page numbers below refer to that edition. All money amounts are USD before credits, discounts and tax.

| Component | Published rate | Where to verify |
| --- | --- | --- |
| Azure East US platform credit | $2 Standard, $3 Enterprise | [Table 2(a), p. 5](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=5) |
| Standard XS warehouse | Gen1 1 credit/h, Azure Gen2 1.25 credits/h | [Tables 1(a) and 1(b), p. 2](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=2) |
| Openflow control and Small runtime | 0.11 credits per `CPU_X64_S` node-hour for each pool | [Table 1(f), p. 2](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=2) |
| High-performance Snowpipe Streaming | 0.0037 credits per uncompressed GB ($0.0074 on Standard) | [Table 5, p. 17](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=17) |
| Telemetry Data Ingest | 0.0212 credits per GB ($0.0424 on Standard) | [Table 5, p. 17](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=17) |
| Standard storage, on demand | $23 per average TB-month, using compressed size when applicable | [Table 3(a), p. 8](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf#page=8) |

The comparison includes only warehouse compute and the modeled Openflow nodes. Reconcile these other costs separately.

1. **Streaming.** The MySQL connector loads through Snowpipe Streaming. [High-performance ingestion](https://docs.snowflake.com/en/user-guide/snowpipe-streaming/snowpipe-streaming-high-performance-cost) measures input bytes. A batch's 9,600,000 payload bytes exclude other fields, journal metadata and retries. Use the actual meter. Classic Streaming uses a different compute and client pricing model.
2. **Operations and retention.** Capture any logging or telemetry, SPCS infrastructure, data transfer, storage for stages, journals and retained data, serverless services and adjusted cloud services. Use the billed line item once. For eligible warehouse activity, daily cloud services receive an adjustment up to 10% of daily warehouse credits. Use the daily account view for that adjustment.
3. **Run boundaries.** Report initial snapshot, provisioning, retries, drain, shutdown, monitoring, generator, shared source and network charges separately. Azure co-location alone does not establish a zero network bill. Keep trial coverage and invoiced cash distinct from gross list cost.

## Access and a minimal JDBC test

The [platform trial](https://www.snowflake.com/en/snowflake-trial/) advertised $400 of usage for up to 30 days at review time. It starts without a card and ends when time or credits run out. [Trial accounts](https://docs.snowflake.com/en/user-guide/admin-trial-account) normally exclude outbound network access and Openflow. Ask the Snowflake account team about [external access](https://docs.snowflake.com/en/developer-guide/external-network-access/external-network-access-limitations) and, only for CDC, [Openflow](https://docs.snowflake.com/en/user-guide/data-integration/openflow/about). Adding a card and upgrading are separate actions. A paid upgrade retains unused trial credits, and excess usage can incur charges. Early trial cancellation goes through Support.

[Snowpark Python JDBC](https://docs.snowflake.com/en/developer-guide/snowpark/python/snowpark-jdbc) is in **open preview** at the review date. Its Java table function reads into a Snowflake temporary table. Stage only the approved JDBC driver JAR. The orders move directly from MySQL without user-managed data files, Parquet, Auto Loader or an Openflow deployment.

1. In a fresh test schema, use an isolated role and a MySQL user with read access to `orders`. Store the credentials in a Snowflake password secret. Restrict the [external access integration](https://docs.snowflake.com/en/developer-guide/external-network-access/creating-using-external-network-access) to that secret and an egress rule for the approved host and port. Check [egress addressing](https://docs.snowflake.com/en/user-guide/egress-ip/network-egress) and the permitted route to the Azure MySQL firewall. Test DNS, certificate trust and hostname verification without weakening TLS.
2. Stage the MySQL Connector/J JAR without compression. Record the driver version and checksum. Grant the test role only the required secret, integration, stage, schema and warehouse access, including the ability to create the temporary function and suspend this dedicated warehouse.
3. Confirm batch 0 has committed using the source log. A dedicated warehouse prevents interference. Create it once under a fresh name. Do not start a recurring job for this check.

```sql
CREATE WAREHOUSE MYSQL_JDBC_TEST_XS
  WAREHOUSE_TYPE = STANDARD
  WAREHOUSE_SIZE = XSMALL
  GENERATION = '1'
  INITIALLY_SUSPENDED = TRUE
  AUTO_RESUME = TRUE
  AUTO_SUSPEND = 60
  STATEMENT_TIMEOUT_IN_SECONDS = 180;
```

Use a Snowpark Python client session with the test database, schema and role selected. Adapt the example names, driver path and reserved `.invalid` hostname before use. The [MySQL TLS option](https://dev.mysql.com/doc/connector-j/en/connector-j-connp-props-security.html) verifies identity. Keep credentials out of the URL, source code and query tags. The `WHERE` clause limits the source rows. [JDBC partition bounds](https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.DataFrameReader.jdbc) only determine partition strides.

```python
def check_first_batch(session):
    session.use_warehouse("MYSQL_JDBC_TEST_XS")
    session.sql("ALTER SESSION SET QUERY_TAG = 'mysql_jdbc_batch_00'").collect()
    try:
        orders = session.read.jdbc(
            url="jdbc:mysql://source.example.invalid:3306/benchmark?sslMode=VERIFY_IDENTITY",
            udtf_configs={
                "external_access_integration": "MYSQL_READER_EAI",
                "secret": "MYSQL_READER_SECRET",
                "imports": ["@DRIVERS/mysql-connector-j.jar"],
            },
            query=(
                "SELECT id, batch_id, written_utc, amount_cents, payload FROM orders "
                "WHERE batch_id = 0 AND id BETWEEN 1 AND 10000"
            ),
            query_timeout=60,
        ).to_df("ID", "BATCH_ID", "WRITTEN_UTC", "AMOUNT_CENTS", "PAYLOAD")
        orders.write.save_as_table("JDBC_BATCH_00", table_type="temporary")
        result = session.sql("""
            SELECT COUNT(*), COUNT(DISTINCT id), MIN(id), MAX(id),
                   SUM(amount_cents), SUM(OCTET_LENGTH(payload))
            FROM JDBC_BATCH_00
        """).collect()[0]
        if tuple(result) != (10000, 10000, 1, 10000, 499895000, 9600000):
            raise ValueError(f"Unexpected batch totals: {tuple(result)}")
        return tuple(result)
    finally:
        session.sql("ALTER WAREHOUSE MYSQL_JDBC_TEST_XS SUSPEND").collect()


# In a fresh session, invoke once after configuring the prerequisites.
# print(check_first_batch(session))
```

This is a proposed connectivity and integrity check. It has not been run against the cloud account. The [writer](../function/workload.js) sets each amount to `MOD(id × 7919, 100000)` cents and each payload to 960 ASCII characters. Counts, sums and lengths cannot prove byte equality. Compare source and destination hashes if needed. Record elapsed time through validation, verify suspension even after an error and close the test session. The timeout applies per statement. Total spend can exceed a single statement's estimate.

For the full comparison, use a separate persistent target for each method and cadence. Run one case at a time. Select each bounded, committed ID range and merge by primary key. Advance the watermark only after successful validation. Check `load_log` for missing hours. Schedule the read ten minutes after the last write of each interval. For every batch record the source finish timestamp as a pre-commit proxy, first complete target visibility, execution duration and catch-up separately.

## Openflow CDC prerequisites

- **Use TLS throughout.** The [MySQL connector](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/mysql/about) supports Azure Database for MySQL 8.4. At review time the Gen2 MySQL connector is in public preview and lacks binlog TLS. Select a [Gen1 connector on a Gen2 runtime](https://docs.snowflake.com/en/user-guide/data-integration/openflow/gen2/openflow-generations). The XS warehouse generation is a separate choice.
- **Check both connections.** Follow [MySQL setup](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/mysql/setup) for the MariaDB JDBC driver and full certificate verification on snapshots. Separately set the Gen1 `CaptureChangeMySQL` processor to **Verify Identity** with a trusted CA. Recheck after upgrades. Use a separate TLS-only user with `REPLICATION SLAVE`, `REPLICATION CLIENT` and `SELECT` restricted to the test table. Restrict network access to the source endpoint.
- **Verify the binary log.** Check binary logging, `ROW` format, `FULL` row image, `FULL` row metadata and an empty `binlog_row_value_options`. The pilot reported `MINIMAL` metadata. [Azure added self-service configuration in March 2026](https://learn.microsoft.com/en-us/azure/mysql/release-notes/release-notes-2026#march-2026). Check whether the parameter is writable on the server and verify the effective value before testing. Retain the binlog beyond the longest pause. Snowflake recommends at least 72 hours. The preflight recorded 604,800 seconds (seven days).
- **Isolate the costs.** Use an [Openflow Snowflake deployment](https://docs.snowflake.com/en/user-guide/data-integration/openflow/about-spcs) in Azure East US and one [Small S1 runtime](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/cdc-runtime-sizing) with minimum and maximum nodes set to one for this scenario. Check sustained throughput and burst handling. Record the connector version and pool identities. The warehouse handles initial snapshots and incremental merges. Log them separately.
- **Measure freshness and shutdown.** The connector's `Merge Task Schedule CRON` uses UTC. Record both capture and target visibility, plus any final drain interval. [Openflow compute](https://docs.snowflake.com/en/user-guide/data-integration/openflow/cost-spcs) bills by the second with a 60-second minimum. Runtime pools can take ten minutes to scale to zero. The control pool keeps running with all runtimes stopped while the deployment remains active. Export evidence and verify that charges for dedicated test resources stop after teardown.

## Test one incremental batch

**Test protocol, 16 December 2026.** This isolates the incremental path for an append-only source. A single batch cannot establish the monthly bill, sustained throughput, delete handling or initial migration cost.

1. Choose a future batch from the [writer schedule](../function/workload.js). Use a new destination schema, a dedicated XS warehouse with 60-second auto-suspend, and one Small S1 runtime with the minimum and maximum both set to one. Verify the source prerequisites and warehouse generation. Inventory any existing pools and overlapping workloads before provisioning.
2. Follow [incremental replication without snapshots](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/mysql/incremental-replication). Before adding the table, select `incremental` and check that the starting binlog position is `Latest`. Include only the benchmark schema’s `orders` table. Leave the table regex empty. Record when capture becomes ready, before the next transaction. If a snapshot runs, count and price it separately.
3. Save the source commit time and the first time a reader can see the complete batch in the target, both in UTC. The writer sets `load_log.finished_utc` before commit. If exact commit time is unavailable, label this timestamp a proxy. Report the polling interval and any extra compute it used.
4. Run [the same checks](openflow-check.sql) on MySQL and Snowflake for the chosen batch. Expect 10,000 distinct IDs in the scheduled range, 9,600,000 payload bytes and 499,895,000 cents. Compare per-ID payload digests privately to verify random payloads. Retain the aggregate results, the batch number and the number of digest mismatches. Verify there was no backfill.
5. Record the last merge, warehouse suspension, runtime stop and deployment shutdown. Capture the connector version and configuration before teardown. For shared infrastructure, leave other workloads untouched and disclose which charges cannot be isolated. Repeat the [metering queries](openflow-metering.sql) after the reporting delay. A missing meter remains pending.

Keep raw evidence private. For publication use screenshots of the runtime size and node limits, merge schedule, warehouse generation and auto-suspend, batch results, and hourly metering rows. Exclude credentials, hostnames, identifiers, payment details and source payloads. Label list prices, measured credits, free coverage and actual cash separately.

## Meter an Openflow run

[Openflow trial access](https://docs.snowflake.com/en/user-guide/data-integration/openflow/setup-openflow-roles-login) requires enablement by the account team. Confirm outbound connectivity to MySQL and the source prerequisites before provisioning a deployment. The model stays provisional until a test delivers verified rows and its meters have settled.

Run [openflow-metering.sql](openflow-metering.sql) for a dedicated deployment and merge warehouse. Save the UTC start and end, pool and warehouse IDs, rows captured and merged, and the time the last target row became visible. Include startup, idle and shutdown. Classify the initial snapshot and incremental work separately where the meters allow it. Report any hour spanning both phases as shared.

For a trial, report measured pool and warehouse credits, their list-price equivalent, other services, and any paid amount separately. With organization billing access, `BALANCE_SOURCE` in daily currency usage identifies the amount covered by free usage. The [remaining balance](https://docs.snowflake.com/en/sql-reference/organization-usage/remaining_balance_daily) is a contract-wide end-of-day amount in currency. Other activity can change it. A zero cash bill alone cannot establish the cost of the connector.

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

-- Isolate the warehouse. Replace its name if testing a different case.
-- The difference estimates idle compute after query attribution settles.
SELECT start_time, end_time, warehouse_name, credits_used_compute,
       credits_attributed_compute_queries,
       credits_used_compute - credits_attributed_compute_queries AS idle_credits
FROM snowflake.account_usage.warehouse_metering_history
WHERE start_time >= TO_TIMESTAMP_LTZ($d0)
  AND start_time <  TO_TIMESTAMP_LTZ($d1)
  AND warehouse_name = 'MYSQL_JDBC_TEST_XS'
ORDER BY start_time;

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
2. Use [daily metering](https://docs.snowflake.com/en/sql-reference/account-usage/metering_daily_history) to reconcile credits. Use [daily currency usage](https://docs.snowflake.com/en/sql-reference/organization-usage/usage_in_currency_daily) to distinguish free usage and adjustments. The [warehouse breakdown](https://docs.snowflake.com/en/sql-reference/account-usage/warehouse_metering_history) explains compute already present in the account totals. Never sum the views.
3. Allow up to 3 hours for normal hourly metering, 6 for cloud services and warehouse query attribution, 12 for Snowpipe Streaming and 72 for daily currency data. Label missing values as pending. Report measured credits, modeled paid cost, trial coverage and invoiced cash separately. Preserve export times and recheck adjustments before publication.
