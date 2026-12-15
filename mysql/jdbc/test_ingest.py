"""Offline checks for ingest.py. Only Python's standard library is needed."""
from datetime import datetime
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import Mock


def notebook_functions():
    code = Path(__file__).with_name("ingest.py").read_text(encoding="utf-8")
    scope = {}
    exec(compile(code.split("# COMMAND ----------")[0], "ingest.py", "exec"), scope)
    return scope


notebook = notebook_functions()
ingest = notebook["ingest"]
reader_options = notebook["reader_options"]


class Record(dict):
    def asDict(self):
        return dict(self)


class Rows(list):
    def collect(self):
        return self

    def first(self):
        return self[0] if self else None


class SimulatedSpark:
    """Execute the MySQL filter and control SQL locally. Simulate Delta insert-only MERGE."""
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.create_function("OCTET_LENGTH", 1, lambda s: len(s.encode()))
        self.db.create_function("MOD", 2, lambda a, b: a % b)
        self.db.executescript("""
            ATTACH DATABASE ':memory:' AS benchmarklabs;
            CREATE TABLE benchmarklabs.orders(
                id INTEGER PRIMARY KEY, batch_id INTEGER, written_utc TEXT,
                amount_cents INTEGER, payload TEXT
            );
            CREATE TABLE result AS SELECT * FROM benchmarklabs.orders WHERE 0;
            CREATE UNIQUE INDEX result_id ON result(id);
        """)
        self.read = self
        self.catalog = self
        self.variant = None
        self.view = None

    def batch(self, batch_id):
        first = batch_id * 10000 + 1
        self.db.executemany("INSERT INTO benchmarklabs.orders VALUES(?,?,?,?,?)", (
            (i, batch_id, "2030-01-01 01:02:03.456789", i * 7919 % 100000, "a" * 960)
            for i in range(first, first + 10000)
        ))

    def format(self, fmt):
        if fmt != "jdbc":
            raise ValueError(fmt)
        return self

    def options(self, **opts):
        self.opts = opts
        return self

    def load(self):
        if "query" in self.opts:
            query = self.opts["query"]
        else:
            query = "SELECT * FROM " + self.opts["dbtable"]
        self.db.execute("CREATE TEMP VIEW incoming AS " + query)
        return self

    def createOrReplaceTempView(self, name):
        self.view = name

    def dropTempView(self, name):
        if name != self.view:
            raise ValueError(name)
        self.db.execute("DROP VIEW incoming")
        self.view = None

    def sql(self, stmt):
        stmt = stmt.strip()
        if stmt.startswith("CREATE TABLE"):
            if self.variant is None:
                self.variant = stmt.split("'benchmarklabs.variant' = '")[1].split("'")[0]
            return Rows()
        if stmt.startswith("SHOW TBLPROPERTIES"):
            return Rows([Record(value=self.variant)])
        if stmt.startswith("MERGE INTO"):
            if f"USING {self.view} AS s ON t.id = s.id" not in stmt or "WHEN NOT MATCHED" not in stmt:
                raise ValueError(stmt)
            self.db.execute("""
                INSERT INTO result
                SELECT id, batch_id, written_text, amount_cents, payload FROM incoming AS s
                WHERE NOT EXISTS (SELECT 1 FROM result AS t WHERE t.id = s.id)
            """)
            return Rows()
        stmt = stmt.replace(self.table, "result")
        return Rows(Record(row) for row in self.db.execute(stmt))


class JdbcTest(unittest.TestCase):
    def setUp(self):
        self.spark = SimulatedSpark()
        self.addCleanup(self.spark.db.close)
        self.utils = Mock()
        self.params = dict(variant="serverless", target_catalog="lab",
                           target_schema="jdbc_serverless_hourly", connection="mysql_jdbc",
                           host="", read_option="query", phase="baseline")
        self.spark.table = ".".join(f"`{n}`" for n in ("lab", "jdbc_serverless_hourly", "orders"))

    def test_baseline_append_and_retry(self):
        self.assertEqual(ingest(self.spark, self.utils, self.params)["rows_loaded"], 0)
        self.utils.secrets.get.assert_not_called()
        self.assertEqual(set(self.spark.opts), {"databricks.connection", "query"})
        self.params["phase"] = "measured"
        self.spark.batch(0)
        report = ingest(self.spark, self.utils, self.params)
        self.assertEqual(report["rows_loaded"], 10000)
        self.assertEqual(report["last_id"], 10000)
        batch = report["batches"][0]
        self.assertEqual(batch["total_cents"], sum(i * 7919 % 100000 for i in range(1, 10001)))
        self.assertEqual(batch["payload_bytes"], 9600000)
        self.assertIsNone(self.spark.view)
        self.assertEqual(ingest(self.spark, self.utils, self.params)["rows_loaded"], 0)
        self.spark.batch(1)
        self.spark.batch(2)
        report = ingest(self.spark, self.utils, self.params)
        self.assertIn("WHERE id > 10000", self.spark.opts["query"])
        self.assertEqual([b["batch_id"] for b in report["batches"]], [1, 2])
        self.assertEqual(report["last_id"], 30000)
        self.assertEqual(self.spark.db.execute("SELECT COUNT(*) FROM result").fetchone()[0], 30000)

    def test_classic_dbtable(self):
        self.params.update(variant="classic", connection="", read_option="dbtable",
                           target_schema="jdbc_classic_daily", host="demo.mysql.database.azure.com")
        self.spark.table = self.spark.table.replace("serverless_hourly", "classic_daily")
        self.spark.batch(0)
        report = ingest(self.spark, self.utils, self.params)
        self.assertEqual(report["phase"], "baseline")
        self.assertEqual(report["rows_loaded"], 10000)
        self.utils.secrets.get.assert_called_once_with(scope="benchmarklabs-mysql", key="mysql-reader")
        self.assertIn("sslMode=VERIFY_IDENTITY", self.spark.opts["url"])
        self.assertNotIn("query", self.spark.opts)
        self.assertIs(self.spark.opts["password"], self.utils.secrets.get.return_value)
        self.assertNotIn("password", str(report))

    def test_invalid_args_and_isolation(self):
        for changed in (dict(target_catalog="lab;"), dict(target_schema="jdbc_classic_hourly"),
                        dict(phase="unknown"), dict(phase="measured")):
            with self.assertRaises((ValueError, RuntimeError)):
                ingest(self.spark, self.utils, self.params | changed)
        for changed in (dict(variant="classic", connection="", host="demo.mysql.database.azure.com?sslMode=DISABLED"),
                        dict(host="other"), dict(connection="x.y"), dict(read_option="sql")):
            with self.assertRaises(ValueError):
                reader_options(self.params | changed, 0, self.utils.secrets)
        self.utils.secrets.get.assert_not_called()

    def test_missing_batch_is_visible(self):
        from unittest.mock import patch
        self.spark.batch(1)
        with patch("builtins.print"), self.assertRaisesRegex(RuntimeError, "batch reconciliation"):
            ingest(self.spark, self.utils, self.params)
        self.assertIsNone(self.spark.view)
        with self.assertRaisesRegex(RuntimeError, "Incomplete target history"):
            ingest(self.spark, self.utils, self.params | {"phase": "measured"})



class WindowTest(unittest.TestCase):
    def setUp(self):
        self.params = dict(phase="measured", variant="classic", target_catalog="lab",
                           target_schema="jdbc_classic_fast2h",
                           window_start_utc="2030-01-01T00:00:00+00:00")
        self.start = datetime.fromisoformat(self.params["window_start_utc"]).timestamp()
        self.elapsed = 0
        self.duration = 1
        self.ticks = []
        self.logs = []

    def advance(self, seconds):
        self.elapsed += seconds

    def poll(self, spark, dbutils, params):
        self.ticks.append(self.elapsed)
        self.advance(self.duration)
        return {"rows_loaded": 10000 if len(self.ticks) == 1 else 0,
                "jdbc_and_merge_seconds": 0.125}

    def execute(self, **changes):
        return notebook["run_case"](
            None, None, self.params | changes, clock=lambda: self.start + self.elapsed,
            sleep=self.advance, poll=self.poll, log=self.logs.append
        )

    def test_whole_minutes_and_summary(self):
        self.elapsed = -900
        result = self.execute()
        self.assertEqual(self.ticks, list(range(0, 7200, 60)))
        self.assertEqual(result["skipped_ticks"], 0)
        self.assertEqual(result["empty_polls"], 119)
        self.assertEqual(result["rows_loaded"], 10000)
        self.assertEqual(result["jdbc_and_merge_seconds"], 15)
        self.assertEqual(len(self.logs), 120)
        self.assertIn("01:59:00+00:00", self.logs[-1])

    def test_late_start_and_slow_polls(self):
        self.elapsed = 61
        self.duration = 61
        result = self.execute(window_start_utc="2030-01-01T00:00:00Z")
        self.assertEqual(self.ticks, list(range(120, 7200, 120)))
        self.assertEqual(result["polls"], 59)
        self.assertEqual(result["skipped_ticks"], 61)

    def test_expired_window_and_late_wakeup(self):
        self.elapsed = 7200
        self.assertEqual(self.execute()["polls"], 0)
        self.elapsed = 7100
        self.advance = lambda seconds: setattr(self, "elapsed", 7201)
        self.assertEqual(self.execute()["polls"], 0)
        self.assertEqual(self.ticks, [])

    def test_invalid_or_too_early(self):
        for stamp in ("", "2030-01-01", "2030-01-01T00:00:01Z", "2030-01-01T00:00:00-03:00",
                      "2030-02-31T00:00:00+00:00"):
            with self.assertRaises(ValueError):
                self.execute(window_start_utc=stamp)
        with self.assertRaises(ValueError):
            self.execute(target_schema="jdbc_classic_daily")
        self.elapsed = -901
        with self.assertRaises(ValueError):
            self.execute()
        self.assertEqual(self.ticks, [])

    def test_baseline_and_regular_single_run(self):
        self.assertEqual(self.execute(phase="baseline")["rows_loaded"], 10000)
        self.execute(target_schema="jdbc_classic_daily", window_start_utc="")
        self.assertEqual(self.ticks, [0, 1])


if __name__ == "__main__":
    unittest.main()
