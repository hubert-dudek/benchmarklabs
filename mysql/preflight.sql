-- Run on the source after schema.sql and before enabling the timer.
-- Record values with the run. Do not copy connection details or grants into public results.
SELECT VERSION() AS mysql_version, UTC_TIMESTAMP(6) AS checked_utc,
       @@GLOBAL.log_bin AS binary_logging,
       @@GLOBAL.binlog_format AS log_format,
       @@GLOBAL.binlog_row_image AS row_image,
       @@GLOBAL.binlog_expire_logs_seconds AS retention_seconds,
       @@GLOBAL.gtid_mode AS gtid_mode,
       @@GLOBAL.require_secure_transport AS tls_required;
-- Expect binary logging ON, ROW format, FULL row images and retention
-- longer than a full daily cycle plus recovery time. Target 604800 seconds.
SHOW SESSION STATUS LIKE 'Ssl_cipher';
SELECT COUNT(*) AS initial_rows FROM orders;
SELECT COUNT(*) AS initial_batches FROM load_log;

-- After ingestion, compare these source control totals against each target.
SELECT batch_id, COUNT(*) AS rows_in_batch, MIN(id) AS first_id, MAX(id) AS last_id,
       SUM(amount_cents) AS total_cents, SUM(OCTET_LENGTH(payload)) AS payload_bytes
FROM orders GROUP BY batch_id ORDER BY batch_id;
SELECT batch_id, scheduled_utc, finished_utc, row_count,
       TIMESTAMPDIFF(MICROSECOND, scheduled_utc, finished_utc)/1000000 AS writer_delay_seconds
FROM load_log ORDER BY batch_id;
