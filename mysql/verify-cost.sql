-- Run on separate reporting compute with the private parameter values from cost.sql.
-- Times are UTC. Use the same billing snapshot. Later corrections may change the result.
SET TIME ZONE 'UTC';

-- First, normal and mixed rows for hourly-split-2026-12-16.csv.
WITH meters AS (
  SELECT record_id, usage_start_time t, usage_quantity dbu,
    CASE WHEN usage_metadata.dlt_pipeline_id = :query_hourly THEN 'lakeflow'
         WHEN usage_metadata.warehouse_id = :ft_hourly THEN 'sql'
         WHEN usage_metadata.job_id = :query_hourly_job THEN 'lakeflow' END meter
  FROM system.billing.usage
  WHERE workspace_id = :workspace_id AND cloud = 'AWS' AND usage_unit = 'DBU'
    AND usage_start_time >= TIMESTAMP '2026-12-15 16:00:00'
    AND usage_end_time <= TIMESTAMP '2026-12-16 15:00:00'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY record_id ORDER BY usage_start_time) = 1
), hourly AS (
  SELECT DATE_TRUNC('HOUR', t) hr,
         SUM(dbu) FILTER (WHERE meter = 'lakeflow') lf,
         SUM(dbu) FILTER (WHERE meter = 'sql') wh
  FROM meters WHERE meter IS NOT NULL GROUP BY 1
), marked AS (
  SELECT *, CASE WHEN hr = TIMESTAMP '2026-12-15 16:00:00' THEN 'first'
                 WHEN hr = TIMESTAMP '2026-12-16 00:00:00' THEN 'midnight'
                 ELSE 'normal' END AS period_name FROM hourly
)
SELECT period_name AS slice, IF(period_name = 'midnight', 'no', 'yes') AS include_in_match,
       COUNT(*) AS hours, SUM(lf) AS lakeflow_dbu, SUM(wh) AS sql_dbu,
       COUNT_IF(lf IS NULL OR wh IS NULL) AS incomplete_hours
FROM marked GROUP BY period_name;

-- Group timeline slices before counting the run. Job outcomes do not prove row uniqueness.
WITH runs AS (
  SELECT job_id, run_id, MIN(period_start_time) AS t,
         MAX_BY(result_state, period_end_time) AS outcome
  FROM system.lakeflow.job_run_timeline
  WHERE workspace_id = :workspace_id
    AND job_id IN (:query_hourly_job, :query_daily_job, :query_fast_job, :source_job)
    AND period_start_time >= TIMESTAMP '2026-12-15 16:00:00'
    AND period_start_time < TIMESTAMP '2026-12-16 17:00:00'
  GROUP BY job_id, run_id
)
SELECT job_id, outcome, DATE_TRUNC('HOUR',t) AS hr, COUNT(*) AS runs
FROM runs GROUP BY ALL ORDER BY hr, job_id, outcome;

-- Exclude staging COPY from target write counts. Check the target privately for each write.
SELECT compute.warehouse_id AS wh, DATE_TRUNC('HOUR',start_time) AS hr, statement_type,
       written_rows, COUNT(*) AS operations
FROM system.query.history
WHERE workspace_id = :workspace_id AND compute.warehouse_id IN (:ft_hourly,:ft_daily,:ft_fast)
  AND start_time >= TIMESTAMP '2026-12-15 16:00:00' AND start_time < TIMESTAMP '2026-12-16 17:00:00'
  AND execution_status = 'FINISHED' AND statement_type IN ('MERGE','INSERT') AND written_rows > 0
GROUP BY ALL ORDER BY hr, wh, statement_type;

-- Pair only consecutive scale events for this benchmark's single-cluster warehouses.
-- Check unmatched events before comparing with billed DBUs. Never add this cost again.
WITH scales AS (
  SELECT warehouse_id, event_type, event_time,
    LEAD(event_type) OVER (PARTITION BY warehouse_id ORDER BY event_time) AS next_type,
    LEAD(event_time) OVER (PARTITION BY warehouse_id ORDER BY event_time) AS next_event
  FROM system.compute.warehouse_events
  WHERE workspace_id = :workspace_id AND warehouse_id IN (:ft_hourly,:ft_daily,:ft_fast)
    AND event_time >= TIMESTAMP '2026-12-15 16:00:00' AND event_time < TIMESTAMP '2026-12-16 17:00:00'
    AND event_type IN ('SCALED_UP','SCALED_DOWN')
)
SELECT warehouse_id,
  CASE WHEN event_time >= TIMESTAMP '2026-12-16 15:00:00' THEN 'pending'
       WHEN DATE_TRUNC('HOUR',event_time) = TIMESTAMP '2026-12-16 00:00:00' THEN 'mixed'
       ELSE 'posted' END AS phase,
  COUNT(*) AS starts, COUNT_IF(next_type = 'SCALED_DOWN') AS paired,
  SUM(IF(next_type='SCALED_DOWN',TIMESTAMPDIFF(MILLISECOND,event_time,next_event),NULL))/1000 AS seconds
FROM scales WHERE event_type = 'SCALED_UP' GROUP BY ALL ORDER BY warehouse_id, phase;
