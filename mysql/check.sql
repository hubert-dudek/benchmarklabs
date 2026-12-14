-- Databricks SQL, default workload. An empty result means all 72 batches pass.
WITH observed AS (
 SELECT batch_id, count(*) AS n, count(DISTINCT id) AS unique_ids,
 min(id) AS lo, max(id) AS hi,
 count_if(NOT (amount_cents <=> mod(id * 7919,100000)) OR
   coalesce(length(payload),0) <> 960 OR written_utc IS NULL) AS bad
 FROM IDENTIFIER(:target_table) GROUP BY batch_id
)
SELECT expected.id AS expected_batch, observed.*
FROM range(72) expected FULL OUTER JOIN observed ON expected.id=observed.batch_id
WHERE expected.id IS NULL OR observed.batch_id IS NULL OR n<>10000 OR unique_ids<>10000
 OR lo<>expected.id*10000+1 OR hi<>(expected.id+1)*10000 OR bad>0;
