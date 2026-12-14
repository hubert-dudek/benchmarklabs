-- Databricks SQL. Use a dedicated pipeline or warehouse per variant.
-- Include the full billing window through shutdown. Inspect boundary records.
SET TIME ZONE 'UTC';
WITH billed AS (
 SELECT u.*, p.pricing.effective_list.default AS usd_per_dbu
 FROM system.billing.usage u
 LEFT JOIN system.billing.list_prices p
 ON p.sku_name=u.sku_name AND p.cloud=u.cloud AND p.usage_unit=u.usage_unit
 AND p.currency_code='USD' AND u.usage_start_time>=p.price_start_time
 AND (p.price_end_time IS NULL OR u.usage_start_time<p.price_end_time)
 WHERE u.cloud='AWS' AND u.workspace_id=:workspace_id AND u.usage_unit='DBU'
 AND u.usage_start_time<CAST(:end_utc AS TIMESTAMP)
 AND u.usage_end_time>CAST(:start_utc AS TIMESTAMP)
 AND (u.usage_metadata.dlt_pipeline_id=:resource_id OR u.usage_metadata.warehouse_id=:resource_id)
)
SELECT sku_name, min(usage_start_time) AS first_usage, max(usage_end_time) AS last_usage,
 sum(usage_quantity) AS dbu, count_if(usd_per_dbu IS NULL) AS missing_prices,
 CASE WHEN count_if(usd_per_dbu IS NULL)=0 THEN sum(usage_quantity*usd_per_dbu) END AS list_usd
FROM billed GROUP BY sku_name;
