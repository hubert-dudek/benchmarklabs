-- Run in a worksheet with the TEST orders schema selected, separately on MySQL
-- and Snowflake (default case-insensitive connector identifiers). Read-only.
-- Replace the example batch 0 with the same previously chosen batch on both sides.
-- Select the batch in advance from the writer schedule. Never pick MAX(batch_id)
-- independently on each side because a missed load could then go undetected.
WITH expected AS (
    SELECT 0 AS wanted_batch
),
observed AS (
    SELECT COUNT(*) AS rows_seen, COUNT(DISTINCT id) AS unique_ids,
           MIN(id) AS first_id, MAX(id) AS last_id,
           SUM(amount_cents) AS total_cents,
           SUM(OCTET_LENGTH(payload)) AS payload_bytes,
           SUM(CASE WHEN amount_cents IS NULL OR amount_cents <> MOD(id * 7919, 100000)
                         OR payload IS NULL OR OCTET_LENGTH(payload) <> 960
                         OR written_utc IS NULL THEN 1 ELSE 0 END) AS invalid_rows
    FROM orders
    WHERE batch_id = (SELECT wanted_batch FROM expected)
)
SELECT e.wanted_batch, o.*,
       CASE WHEN o.rows_seen = 10000 AND o.unique_ids = 10000
                  AND o.first_id = e.wanted_batch * 10000 + 1
                  AND o.last_id = (e.wanted_batch + 1) * 10000
                  AND o.payload_bytes = 9600000 AND o.invalid_rows = 0
            THEN 'PASS' ELSE 'FAIL' END AS shape_check
FROM expected e CROSS JOIN observed o;

-- Run on the fresh Snowflake destination only. Report unexpected backfill
-- or additional batches even if the selected batch passed the shape check.
SELECT batch_id, COUNT(*) AS rows_seen, MIN(id) AS first_id, MAX(id) AS last_id
FROM orders GROUP BY batch_id ORDER BY batch_id;

-- Optional byte-level check. Replace 0 again. Export privately in ID order on
-- both engines and compare all (id, digest) pairs, ignoring digest case.
-- The writer uses random bytes, so the same payload length can hide a byte change.
-- SELECT id, LOWER(SHA2(payload, 256)) AS digest
-- FROM orders WHERE batch_id = 0 ORDER BY id;
