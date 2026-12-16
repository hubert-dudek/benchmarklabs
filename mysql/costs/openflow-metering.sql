-- Managed Openflow on Snowflake. Run with a separate reporting warehouse.
-- Edit the UTC window to include provisioning through the end of billing.
-- Use whole hours and an exclusive end. The sample window is illustrative.
-- Pending or inaccessible meters are unknown. Do not treat them as zero.
ALTER SESSION SET TIMEZONE = 'UTC';
SET t0 = '2026-12-16 00:00:00';
SET t1 = '2026-12-17 00:00:00';
SET merge_wh = 'MYSQL_OPENFLOW_TEST_XS';
SET usd_per_credit = 2.00; -- model input, Standard on Azure East US

-- 1. Discover each control and runtime pool. Match IDs to the test deployment.
-- Keep shared pools separate. Do not charge a shared pool in full to one flow.
SELECT start_time, end_time, entity_id AS pool_id, name AS pool_name,
       credits_used_compute, credits_used_cloud_services, credits_used,
       credits_used * $usd_per_credit AS gross_pool_usd
FROM snowflake.account_usage.metering_history
WHERE service_type = 'OPENFLOW_COMPUTE_SNOWFLAKE'
  AND start_time >= TO_TIMESTAMP_LTZ($t0) AND start_time < TO_TIMESTAMP_LTZ($t1)
ORDER BY start_time, pool_id;

-- 2. Dedicated snapshot/merge warehouse. Check ID if a name was reused.
-- Query attribution may arrive later. The idle estimate includes resume minimums.
SELECT start_time, end_time, warehouse_id, warehouse_name,
       credits_used_compute, credits_attributed_compute_queries,
       credits_used_compute - credits_attributed_compute_queries AS idle_credits,
       credits_used_compute * $usd_per_credit AS gross_warehouse_compute_usd,
       credits_used_cloud_services
FROM snowflake.account_usage.warehouse_metering_history
WHERE warehouse_name = $merge_wh
  AND start_time >= TO_TIMESTAMP_LTZ($t0) AND start_time < TO_TIMESTAMP_LTZ($t1)
ORDER BY start_time, warehouse_id;

-- 3. Account-wide inventory to find streaming and other charges.
-- Includes meters from 1 and 2. Never add this inventory to those results.
SELECT service_type, entity_id, name, SUM(credits_used) AS gross_credits
FROM snowflake.account_usage.metering_history
WHERE start_time >= TO_TIMESTAMP_LTZ($t0) AND start_time < TO_TIMESTAMP_LTZ($t1)
GROUP BY service_type, entity_id, name
ORDER BY service_type, name;

-- 4. Full UTC days touched by the test. Includes unrelated account activity.
SELECT usage_date, service_type, credits_used_compute, credits_used_cloud_services,
       credits_adjustment_cloud_services, credits_billed
FROM snowflake.account_usage.metering_daily_history
WHERE usage_date BETWEEN TO_DATE(TO_TIMESTAMP_LTZ($t0))
                     AND TO_DATE(DATEADD(second, -1, TO_TIMESTAMP_LTZ($t1)))
ORDER BY usage_date, service_type;

-- 5. Optional organization billing access. May take up to 72 hours.
-- 'free usage' is credit coverage, 'overage' indicates on-demand usage.
SELECT usage_date, currency, service_type, billing_type, rating_type,
       balance_source, is_adjustment, SUM(usage_in_currency) AS rated_amount
FROM snowflake.organization_usage.usage_in_currency_daily
WHERE account_locator = CURRENT_ACCOUNT()
  AND usage_date BETWEEN TO_DATE(TO_TIMESTAMP_LTZ($t0))
                     AND TO_DATE(DATEADD(second, -1, TO_TIMESTAMP_LTZ($t1)))
GROUP BY usage_date, currency, service_type, billing_type, rating_type,
         balance_source, is_adjustment
ORDER BY usage_date, service_type, balance_source;

-- 6. Contract-wide end-of-day balances in currency, including the day before.
-- Keep raw billing exports private. A balance delta cannot isolate this test.
SELECT date, contract_number, currency, free_usage_balance, on_demand_consumption_balance
FROM snowflake.organization_usage.remaining_balance_daily
WHERE date BETWEEN DATEADD(day, -1, TO_DATE(TO_TIMESTAMP_LTZ($t0)))
               AND TO_DATE(DATEADD(second, -1, TO_TIMESTAMP_LTZ($t1)))
ORDER BY date, contract_number;
