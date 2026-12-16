-- Databricks SQL | 16 December MySQL integrated CDC pilot, UTC.
-- Supply workspace_id, cdc_pipeline, cdc_start_job, cdc_stop_job privately.
-- Pass a three-part table name as cdc_target. The version numbers below are
-- specific to this capture. Use DESCRIBE HISTORY before reusing them elsewhere.
-- Query from separate reporting compute. Retain the query timestamp.
SET TIME ZONE 'UTC';

-- The UI can show a newer update than the system tables. One row per
-- update avoids multiplying DBUs when a run crosses hourly slices.
WITH runs AS (
  SELECT workspace_id, pipeline_id, update_id,
         MIN(period_start_time) AS started_utc, MAX(period_end_time) AS last_seen_utc,
         MAX(result_state) AS final_state, MAX(trigger_type) AS trigger_type,
         MAX(update_type) AS update_type
  FROM system.lakeflow.pipeline_update_timeline
  WHERE workspace_id = :workspace_id AND pipeline_id = :cdc_pipeline
    AND period_start_time >= TIMESTAMP '2026-12-14 00:00:00'
    AND period_start_time < TIMESTAMP '2026-12-17 00:00:00'
  GROUP BY workspace_id, pipeline_id, update_id
), meter AS (
  SELECT workspace_id, usage_metadata.dlt_pipeline_id AS pipeline_id,
         usage_metadata.dlt_update_id AS update_id,
         usage_metadata.dlt_maintenance_id AS maintenance_id, sku_name,
         MIN(usage_start_time) AS meter_start, MAX(usage_end_time) AS meter_end,
         COUNT(*) AS billing_rows, SUM(usage_quantity) AS net_dbu,
         COUNT_IF(record_type = 'RETRACTION') AS retractions,
         COUNT_IF(record_type = 'RESTATEMENT') AS restatements
  FROM system.billing.usage
  WHERE workspace_id = :workspace_id AND cloud = 'AWS' AND usage_unit = 'DBU'
    AND usage_metadata.dlt_pipeline_id = :cdc_pipeline
    AND usage_date BETWEEN DATE '2026-12-14' AND DATE '2026-12-16'
  GROUP BY ALL
)
SELECT COALESCE(r.update_id, m.update_id) AS update_id, m.maintenance_id,
       r.started_utc, r.last_seen_utc, r.final_state, r.trigger_type, r.update_type,
       m.meter_start, m.meter_end, m.sku_name, m.billing_rows, m.net_dbu,
       m.retractions, m.restatements
FROM runs r FULL OUTER JOIN meter m
  ON r.workspace_id = m.workspace_id AND r.pipeline_id = m.pipeline_id
 AND r.update_id = m.update_id
ORDER BY COALESCE(r.started_utc, m.meter_start);

-- Independent cost ledger. Never add this to the summary above. Keep
-- the full stop hour, corrections and records with missing update IDs.
-- A clock interval alone cannot attribute a row to a specific update.
WITH scoped AS (
  SELECT record_id, record_type, usage_start_time, usage_end_time,
         usage_quantity, sku_name, cloud, usage_unit,
         usage_metadata.dlt_update_id AS update_id,
         usage_metadata.dlt_maintenance_id AS maintenance_id,
         CASE WHEN usage_metadata.dlt_pipeline_id = :cdc_pipeline THEN 'pipeline'
              WHEN usage_metadata.job_id = :cdc_start_job THEN 'start job'
              WHEN usage_metadata.job_id = :cdc_stop_job THEN 'stop job' END AS component
  FROM system.billing.usage
  WHERE workspace_id = :workspace_id AND cloud = 'AWS' AND usage_unit = 'DBU'
    AND usage_date BETWEEN DATE '2026-12-14' AND DATE '2026-12-16'
    AND (usage_metadata.dlt_pipeline_id = :cdc_pipeline
         OR usage_metadata.job_id IN (:cdc_start_job, :cdc_stop_job))
), rated AS (
  SELECT u.record_id,
         CASE WHEN COUNT(p.sku_name) = 1 THEN MAX(p.pricing.effective_list.default) END AS rate
  FROM scoped u LEFT JOIN system.billing.list_prices p
    ON u.cloud = p.cloud AND u.sku_name = p.sku_name AND u.usage_unit = p.usage_unit
   AND p.currency_code = 'USD' AND u.usage_start_time >= p.price_start_time
   AND (p.price_end_time IS NULL OR u.usage_start_time < p.price_end_time)
  GROUP BY u.record_id
)
SELECT component, update_id, maintenance_id, usage_start_time, usage_end_time,
       sku_name, rate, SUM(usage_quantity) AS net_dbu,
       CASE WHEN sku_name = 'LAKEFLOW_CONNECT_FREE_USAGE' THEN 0
            ELSE SUM(usage_quantity * rate) END AS list_usd,
       COUNT(*) AS rows_n, COUNT_IF(record_type <> 'ORIGINAL') AS corrections
FROM scoped JOIN rated USING (record_id)
GROUP BY ALL ORDER BY usage_start_time, component;

-- The allowance is shared across the workspace. Observe the actual free
-- meter independently of the full-price sensitivity. Never deduct it twice.
SELECT usage_date, SUM(usage_quantity) AS free_dbu, MAX(usage_end_time) AS latest_interval_end
FROM system.billing.usage
WHERE workspace_id = :workspace_id AND usage_unit = 'DBU'
  AND usage_date BETWEEN DATE '2026-12-14' AND DATE '2026-12-16'
  AND sku_name = 'LAKEFLOW_CONNECT_FREE_USAGE'
GROUP BY usage_date ORDER BY usage_date;

-- Inspect aggregate integrity and write timestamps. Exclude batches 0-23
-- from incremental latency. written_utc is a source write proxy.
SELECT batch_id, COUNT(*) AS n, COUNT(DISTINCT id) AS unique_ids,
       MIN(id) AS lo, MAX(id) AS hi, SUM(amount_cents) AS cents,
       SUM(OCTET_LENGTH(payload)) AS payload_bytes, MAX(written_utc) AS last_write_utc
FROM IDENTIFIER(:cdc_target) VERSION AS OF 16
GROUP BY batch_id ORDER BY batch_id;

DESCRIBE HISTORY IDENTIFIER(:cdc_target) LIMIT 12;

-- The first version with the complete batch gives the Delta endpoint.
SELECT 11 AS v, COUNT(*) AS n, COUNT_IF(batch_id = 24) AS b24, COUNT_IF(batch_id = 25) AS b25
FROM IDENTIFIER(:cdc_target) VERSION AS OF 11
UNION ALL
SELECT 12, COUNT(*), COUNT_IF(batch_id = 24), COUNT_IF(batch_id = 25)
FROM IDENTIFIER(:cdc_target) VERSION AS OF 12
UNION ALL
SELECT 15, COUNT(*), COUNT_IF(batch_id = 24), COUNT_IF(batch_id = 25)
FROM IDENTIFIER(:cdc_target) VERSION AS OF 15
UNION ALL
SELECT 16, COUNT(*), COUNT_IF(batch_id = 24), COUNT_IF(batch_id = 25)
FROM IDENTIFIER(:cdc_target) VERSION AS OF 16
ORDER BY v;
