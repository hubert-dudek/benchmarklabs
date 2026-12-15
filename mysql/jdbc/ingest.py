# Databricks notebook source
"""Incremental, insert-only MySQL benchmark. Run as a single-writer notebook job."""
from datetime import datetime, timezone
import json
import re
import time
import uuid


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def ident(value):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError("Expected a simple SQL identifier")
    return value


def reader_options(p, watermark, secrets):
    # The generator commits each batch atomically, in increasing primary key order.
    sql = (
        "SELECT id, batch_id, CAST(written_utc AS CHAR) AS written_text, "
        "amount_cents, payload FROM benchmarklabs.orders "
        f"WHERE id > {int(watermark)}"
    )
    if p["read_option"] == "query":
        options = {"query": sql}
    elif p["read_option"] == "dbtable":
        options = {"dbtable": f"({sql}) AS batch_rows"}
    else:
        raise ValueError("read_option must be query or dbtable")

    if p["variant"] == "serverless":
        if p["host"]:
            raise ValueError("Configure the serverless host only on the UC JDBC connection")
        options["databricks.connection"] = ident(p["connection"])
    elif p["variant"] == "classic":
        host = p["host"]
        if p["connection"] or not re.fullmatch(
            r"[a-z0-9][a-z0-9-]{0,61}[a-z0-9]\.mysql\.database\.azure\.com", host
        ):
            raise ValueError("Classic requires one Azure MySQL host and no connection")
        options.update(
            url=f"jdbc:mysql://{host}:3306/benchmarklabs?"
                "sslMode=VERIFY_IDENTITY&connectionTimeZone=UTC&forceConnectionTimeZoneToSession=true"
                "&useCursorFetch=true&defaultFetchSize=1000",
            driver="com.mysql.cj.jdbc.Driver",
            user="bench_jdbc",
            password=secrets.get(scope="benchmarklabs-mysql", key="mysql-reader"),
        )
    else:
        raise ValueError("variant must be serverless or classic")
    return options


def ingest(spark, dbutils, p):
    started = now()
    clock = time.monotonic()
    if p["phase"] not in ("baseline", "measured"):
        raise ValueError("phase must be baseline or measured")
    if p["variant"] not in ("classic", "serverless"):
        raise ValueError("variant must be serverless or classic")
    catalog = ident(p["target_catalog"])
    schema = ident(p["target_schema"])
    variant = p["variant"]
    if not schema.lower().startswith(f"jdbc_{variant}_"):
        raise ValueError("Use a dedicated jdbc_<variant>_<schedule> schema")
    target = f"{catalog}.{schema}.orders"
    table = ".".join(f"`{name}`" for name in target.split("."))
    if p["phase"] == "baseline":
        spark.sql(f"""
            CREATE TABLE IF NOT EXISTS {table} (
              id BIGINT NOT NULL, batch_id INT NOT NULL,
              written_utc TIMESTAMP_NTZ NOT NULL, amount_cents INT NOT NULL, payload STRING NOT NULL
            ) USING DELTA
            TBLPROPERTIES ('benchmarklabs.variant' = '{variant}')
        """)
    # Require the baseline's table before an incremental run. Never overwrite another target.
    owner = spark.sql(f"SHOW TBLPROPERTIES {table} ('benchmarklabs.variant')").first()
    if not owner or owner["value"] != variant:
        raise RuntimeError("Target table does not belong to this JDBC variant")
    state = spark.sql(f"SELECT COALESCE(MAX(id), 0) AS hi, COUNT(*) AS n FROM {table}").first()
    previous = int(state["hi"])
    if previous % 10_000 or state["n"] != previous:
        raise RuntimeError("Incomplete target history. Inspect the Delta table before continuing.")
    read_start = time.monotonic()
    options = reader_options(p, previous, dbutils.secrets)
    incoming = spark.read.format("jdbc").options(**options).load()
    view = "jdbc_incoming_" + uuid.uuid4().hex
    incoming.createOrReplaceTempView(view)
    try:
        # MERGE is atomic. Only new IDs are inserted, including on task retries.
        spark.sql(f"""
            MERGE INTO {table} AS t USING {view} AS s ON t.id = s.id
            WHEN NOT MATCHED THEN INSERT (id, batch_id, written_utc, amount_cents, payload)
            VALUES (s.id, s.batch_id, CAST(s.written_text AS TIMESTAMP_NTZ), s.amount_cents, s.payload)
        """).collect()
        merged_at = now()
        merged = time.monotonic()
    finally:
        spark.catalog.dropTempView(view)

    batches = [row.asDict() for row in spark.sql(f"""
        SELECT batch_id, COUNT(*) AS rows_loaded, COUNT(DISTINCT id) AS unique_ids,
               MIN(id) AS first_id, MAX(id) AS last_id, SUM(amount_cents) AS total_cents,
               SUM(OCTET_LENGTH(payload)) AS payload_bytes,
               SUM(CASE WHEN amount_cents <> MOD(id * 7919, 100000)
                          OR OCTET_LENGTH(payload) <> 960 THEN 1 ELSE 0 END) AS bad_rows
        FROM {table} WHERE id > {previous} GROUP BY batch_id ORDER BY batch_id
    """).collect()]
    evidence = {
        "phase": p["phase"], "variant": variant, "target": target, "read_option": p["read_option"],
        "started_utc": started, "merge_finished_utc": merged_at,
        "previous_id": previous, "last_id": max((b["last_id"] for b in batches), default=previous),
        "rows_loaded": sum(b["rows_loaded"] for b in batches), "batches": batches,
        "jdbc_and_merge_seconds": round(merged - read_start, 3),
        "to_merge_seconds": round(merged - clock, 3),
        "validation_and_cleanup_seconds": round(time.monotonic() - merged, 3),
    }
    # The reference generator writes exactly 10,000 rows per transaction.
    expected_id = previous + 1
    for b in batches:
        if not (b["rows_loaded"] == b["unique_ids"] == 10_000 and
                b["first_id"] == expected_id == b["batch_id"] * 10_000 + 1 and
                b["last_id"] == expected_id + 9_999 and b["bad_rows"] == 0):
            print(json.dumps(evidence))
            raise RuntimeError("Failed batch reconciliation. Stop and inspect before continuing.")
        expected_id = b["last_id"] + 1
    return evidence


# COMMAND ----------

for key, default in {
    "variant": "", "target_catalog": "", "target_schema": "", "phase": "",
    "connection": "", "host": "", "read_option": "query"
}.items():
    dbutils.widgets.text(key, default)

params = {k: dbutils.widgets.get(k).strip() for k in (
    "variant", "target_catalog", "target_schema", "phase", "connection", "host", "read_option"
)}
report = json.dumps(ingest(spark, dbutils, params), sort_keys=True)
print(report)
dbutils.notebook.exit(report)
