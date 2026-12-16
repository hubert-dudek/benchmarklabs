-- Databricks SQL. Managed MySQL pilot through 16 December 2026 17:00 UTC.
-- Use a separate reporting warehouse. The last timestamp is exclusive.
-- Supply workspace and resource IDs privately as string parameters.
-- :query_hourly, :query_daily, :query_fast, :cdc_pilot and :cdc_tls are pipeline IDs.
-- :ft_hourly, :ft_daily and :ft_fast are the three SQL warehouse IDs.
-- :query_hourly_job, :query_daily_job and :query_fast_job are fallback job IDs.
-- :source_job, :cdc_start and :cdc_stop identify the source and controller jobs.
-- Export one snapshot at a time. Keep raw IDs private. Never sum successive exports.
SET TIME ZONE 'UTC';

WITH bounds AS (
  SELECT TIMESTAMP '2026-12-14 00:00:00' AS lo,
         TIMESTAMP '2026-12-16 17:00:00' AS hi,
         TIMESTAMP '2026-12-15 16:00:00' AS hourly_start,
         TIMESTAMP '2026-12-16 15:00:00' AS daily_start,
         TIMESTAMP '2026-12-16 16:00:00' AS fast_start,
         TIMESTAMP '2026-12-16 00:00:00' AS meta_start,
         TIMESTAMP '2026-12-16 01:00:00' AS meta_end
), targets AS (
  -- A job fallback maps to the same reporting resource as its pipeline.
  SELECT 1 AS priority, :query_hourly AS lookup_id, :query_hourly AS resource_id, 'hourly' AS cadence
  UNION ALL SELECT 1, :query_daily, :query_daily, 'daily'
  UNION ALL SELECT 1, :query_fast, :query_fast, 'fast2h'
  UNION ALL SELECT 1, :cdc_pilot, :cdc_pilot, 'continuous2h'
  UNION ALL SELECT 1, :cdc_tls, :cdc_tls, 'tls'
  UNION ALL SELECT 2, :ft_hourly, :ft_hourly, 'hourly'
  UNION ALL SELECT 2, :ft_daily, :ft_daily, 'daily'
  UNION ALL SELECT 2, :ft_fast, :ft_fast, 'fast2h'
  UNION ALL SELECT 3, :query_hourly_job, :query_hourly, 'hourly'
  UNION ALL SELECT 3, :query_daily_job, :query_daily, 'daily'
  UNION ALL SELECT 3, :query_fast_job, :query_fast, 'fast2h'
  UNION ALL SELECT 3, :source_job, :source_job, 'source'
  UNION ALL SELECT 3, :cdc_start, :cdc_start, 'cdc_start'
  UNION ALL SELECT 3, :cdc_stop, :cdc_stop, 'cdc_stop'
), scoped AS (
  SELECT u.workspace_id, u.record_id, u.record_type, u.cloud, u.sku_name,
         u.usage_unit, u.usage_quantity, u.usage_start_time, u.usage_end_time,
         u.usage_metadata.dlt_pipeline_id AS pipeline_id,
         u.usage_metadata.warehouse_id AS warehouse_id,
         u.usage_metadata.job_id AS job_id
  FROM system.billing.usage AS u CROSS JOIN bounds AS b
  WHERE u.workspace_id = :workspace_id AND u.cloud = 'AWS' AND u.usage_unit = 'DBU'
    AND u.usage_start_time < b.hi AND u.usage_end_time > b.lo
), attributed AS (
  -- Use the first mapped ID (pipeline, warehouse, job) per record.
  -- Keep distinct negative retractions and restatements.
  SELECT u.*, t.resource_id, t.cadence, t.priority
  FROM scoped AS u
  JOIN targets AS t ON t.lookup_id = CASE t.priority
      WHEN 1 THEN u.pipeline_id
      WHEN 2 THEN u.warehouse_id
      WHEN 3 THEN u.job_id
    END
  QUALIFY ROW_NUMBER() OVER (PARTITION BY u.record_id ORDER BY t.priority, t.resource_id) = 1
), prices AS (
  -- Multiple applicable prices are unknown. Never multiply a usage row by a price join.
  SELECT u.record_id,
         CASE WHEN COUNT(*) = 1 THEN MAX(p.pricing.effective_list.default) END AS rate_usd
  FROM attributed AS u
  LEFT JOIN system.billing.list_prices AS p
    ON p.cloud = u.cloud AND p.sku_name = u.sku_name AND p.usage_unit = u.usage_unit
   AND p.currency_code = 'USD' AND u.usage_start_time >= p.price_start_time
   AND (p.price_end_time IS NULL OR u.usage_start_time < p.price_end_time)
  GROUP BY u.record_id
), classified AS (
  SELECT u.*, p.rate_usd,
         CASE
           WHEN u.usage_start_time < b.lo OR u.usage_end_time > b.hi THEN 'partial'
           WHEN u.cadence = 'tls' THEN 'setup'
           WHEN u.cadence IN ('continuous2h', 'cdc_start', 'cdc_stop', 'source') THEN 'pilot'
           -- The platform metadata syncs shared the SQL warehouses during this hour.
           WHEN u.priority = 2 AND u.usage_start_time < b.meta_end
                AND u.usage_end_time > b.meta_start THEN 'mixed'
           WHEN u.cadence = 'hourly' AND u.usage_end_time <= b.hourly_start THEN 'setup'
           WHEN u.cadence = 'hourly' AND u.usage_start_time >= b.hourly_start THEN 'timed'
           WHEN u.cadence = 'daily' AND u.usage_end_time <= b.daily_start THEN 'setup'
           WHEN u.cadence = 'daily' AND u.usage_start_time >= b.daily_start
                AND u.usage_end_time <= b.fast_start THEN 'timed'
           WHEN u.cadence = 'fast2h' AND u.usage_end_time <= b.fast_start THEN 'setup'
           WHEN u.cadence = 'fast2h' AND u.usage_start_time >= b.fast_start THEN 'fast'
           ELSE 'partial'
         END AS phase
  FROM attributed AS u JOIN prices AS p ON u.record_id = p.record_id
  CROSS JOIN bounds AS b
)
SELECT workspace_id, resource_id, cadence, phase, sku_name, rate_usd,
       SUM(usage_quantity) AS net_dbu,
       SUM(usage_quantity * rate_usd) AS list_usd,
       COUNT(*) AS rows_n, COUNT_IF(record_type = 'RETRACTION') AS retractions,
       COUNT_IF(record_type = 'RESTATEMENT') AS restatements,
       MIN(usage_start_time) AS first_utc, MAX(usage_end_time) AS last_utc
FROM classified
GROUP BY workspace_id, resource_id, cadence, phase, sku_name, rate_usd
ORDER BY cadence, resource_id, first_utc, sku_name, rate_usd;

-- Check which hours have actually posted before supplying verified run counts.
-- Source, controls, pilot, partial, setup and mixed rows stay outside timed scaling.
-- A blank rate on the Lakeflow free SKU is expected. Other gaps are unpriced.
