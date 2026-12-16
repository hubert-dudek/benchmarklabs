"""Offline checks for calibrate.py and the published billing snapshot."""
import csv
import io
import unittest
from pathlib import Path
from decimal import Decimal as D

import calibrate as c


def row(phase="timed", sku=c.FREE, rate="", dbu="1", amount="",
        cadence="hourly", counts="4,0,0"):
    return (f"workspace_X,resource_X,{cadence},{phase},{sku},{rate},{dbu},{amount},"
            f"{counts},2026-12-15 16:00:00,2026-12-15 20:00:00\n")


def check(body, sample="hourly,lakeflow_query,4,0.35"):
    usage = io.StringIO(",".join(c.USAGE) + "\n" + body)
    samples = None
    if sample:
        headers = c.SAMPLES + (("warehouse_seconds",) if sample.count(",") == 4 else ())
        samples = io.StringIO(",".join(headers) + "\nworkspace_X,resource_X," + sample + "\n")
    return list(c.calibrate(usage, samples))


class CalibrationTest(unittest.TestCase):
    def test_paid_sensitivity_does_not_change_free_meter(self):
        r, = check(row())
        self.assertEqual((r["free_dbu"], r["metered_list_usd"]), (D(1), D(0)))
        self.assertEqual(r["paid_equiv_usd"], D("0.35"))
        self.assertEqual(r["paid_compute_72h_usd"], D("6.30"))
        self.assertEqual(r["paid_compute_30d_usd"], D("63"))
        r, = check(row(), "hourly,lakeflow_query,4,")
        self.assertIsNone(r["paid_equiv_usd"])
        self.assertEqual(r["status"], "free_rate_unspecified")

    def test_daily_counter_is_runs_not_rows(self):
        r, = check(row(cadence="daily", dbu="0.5", counts="7,2,2"),
                   "daily,lakeflow_query,1,0.35")
        self.assertEqual(r["status"], "single_run")
        self.assertEqual(r["rows_n"], 7)
        self.assertEqual(r["paid_compute_72h_usd"], D("0.525"))
        self.assertEqual(r["paid_compute_30d_usd"], D("5.25"))

    def test_sql_meter_includes_idle(self):
        r, = check(row(sku="TEST_SQL", rate=".70", dbu="1.6", amount="1.12"),
                   "hourly,fivetran_sql,4,,1455.786")
        self.assertEqual(r["sql_2xs_equiv_hours"], D("0.4"))
        self.assertEqual(r["warehouse_seconds"], D("1455.786"))
        self.assertEqual(r["paid_compute_30d_usd"], D("201.6"))

    def test_retractions_are_already_signed(self):
        r, = check(row(dbu="0.75") + row(sku="TEST_PAID", rate=".35", dbu=".25",
                                          amount=".0875", counts="3,1,1"))
        self.assertEqual((r["rows_n"], r["retractions"], r["restatements"]), (7, 1, 1))
        self.assertEqual(r["net_dbu"], D(1))
        self.assertEqual(r["metered_list_usd"], D(".0875"))
        self.assertEqual(r["paid_equiv_usd"], D(".35"))
        r, = check(row(dbu="-0.25", counts="1,1,0"))
        self.assertEqual(r["status"], "review_corrections")
        self.assertIsNone(r["paid_compute_30d_usd"])

    def test_no_inference_from_incomplete_data(self):
        missing, = check(row(sku="TEST_PAID"))
        self.assertIsNone(missing["metered_list_usd"])
        self.assertEqual(missing["status"], "missing_price")
        for sample in (None, "hourly,lakeflow_query,,.35"):
            result, = check(row(), sample)
            self.assertIsNone(result["paid_compute_72h_usd"])
        for phase in ("mixed", "setup", "fast", "partial", "pilot"):
            result, = check(row(phase=phase))
            self.assertIsNone(result["verified_runs"])
            self.assertIsNone(result["paid_compute_30d_usd"])
        for cadence in ("fast2h", "continuous2h", "source", "cdc_start", "cdc_stop", "tls"):
            result, = check(row(cadence=cadence, phase="pilot"), None)
            self.assertIsNone(result["paid_compute_72h_usd"])

    def test_reject_duplicate_and_inconsistent_rows(self):
        for body in ("", row() * 2, row(amount="1"), row(sku="PAID", rate="0.7", amount="1")):
            with self.assertRaises(ValueError):
                check(body)

    def test_no_resource_ids_in_csv(self):
        stream = io.StringIO()
        c.output(check(row()), stream)
        self.assertNotIn("workspace_X", stream.getvalue())
        self.assertNotIn("resource_X", stream.getvalue())
        self.assertIn("0.08750000", stream.getvalue())

    def test_numeric_placeholders_and_signed_corrections(self):
        for value in ("NULL", "-", "\u2013", "\u2014"):
            self.assertIsNone(c.num(value))
        self.assertEqual(c.num("\u22120.123"), D("-0.123"))


class SnapshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        location = Path(__file__).parent
        with (location / "usage-2026-12-16.csv").open(encoding="utf-8") as usage, \
             (location / "samples-2026-12-16.csv").open(encoding="utf-8") as samples:
            cls.rows = list(c.calibrate(usage, samples))

    def test_meter_totals(self):
        self.assertEqual(len(self.rows), 14)
        self.assertEqual(sum(r["rows_n"] for r in self.rows), 166)
        self.assertEqual(sum(r["retractions"] + r["restatements"] for r in self.rows), 0)
        self.assertEqual(sum(r["free_dbu"] for r in self.rows), D("13.18615938"))
        sql = [r for r in self.rows if r["method"] == "fivetran_sql"]
        self.assertEqual(sum(r["net_dbu"] for r in sql), D("14.19453888"))
        self.assertEqual(sum(r["metered_list_usd"] for r in sql), D("9.936178"))
        source, = [r for r in self.rows if r["method"] == "writer"]
        self.assertEqual(source["metered_list_usd"], D("0.039509"))

    def test_run_coverage_and_time(self):
        timed = [r for r in self.rows if r["phase"] == "timed"]
        self.assertEqual(len(timed), 2)
        for r in self.rows:
            if r["phase"] != "timed":
                self.assertIsNone(r["paid_equiv_usd"])
                self.assertIsNone(r["paid_compute_30d_usd"])
        ft, query = sorted(timed, key=lambda r: r["method"])
        self.assertEqual((ft["verified_runs"], ft["rows_n"]), (22, 22))
        self.assertEqual((query["verified_runs"], query["rows_n"]), (23, 46))
        self.assertEqual(query["metered_list_usd"], 0)
        self.assertEqual(query["paid_compute_30d_usd"], D("41.8917114"))
        self.assertEqual(ft["paid_compute_30d_usd"].quantize(D("0.01")), D("203.08"))
        self.assertEqual(ft["warehouse_seconds"], D("7973.354"))
        # Scale events and 2XS-equivalent DBU time differ. Preserve both.
        self.assertEqual(ft["sql_2xs_equiv_hours"] * 3600, D("7977.962997"))

    def test_cli_style_stream_matches_reusable_rows(self):
        self.assertEqual(list(c.hourly_snapshot(iter(self.rows))), list(c.hourly_snapshot(self.rows)))

    def test_matched_month_and_commitment(self):
        from cost_model import formatted

        header, *data = formatted(c.hourly_snapshot(self.rows))
        actual = {(r[0], r[1]): dict(zip(header, r)) for r in data}
        self.assertEqual(len(actual), 4)
        self.assertEqual(actual["Lakeflow query", "matched"]["total_30d"], "41.95")
        self.assertEqual(actual["Lakeflow query", "full"]["total_30d"], "41.89")
        for plan, total, committed in (("Standard", "1398.67", "1338.89"),
                                       ("Enterprise", "1797.21", "1717.50")):
            r = actual["Fivetran " + plan, "matched"]
            self.assertEqual(r["compute_30d"], "203.08")
            self.assertEqual((r["total_30d"], r["commit_total_30d"]), (total, committed))
        path = Path(__file__).with_name("calibrated-2026-12-16.csv")
        with path.open(encoding="utf-8") as f:
            self.assertEqual([header, *data], list(csv.reader(f)))
        with self.assertRaises(ValueError):
            list(c.hourly_snapshot([r for r in self.rows if r["method"] != "lakeflow_query"]))

    def test_published_output(self):
        stream = io.StringIO()
        c.output((r.copy() for r in self.rows), stream)
        path = Path(__file__).with_name("measured-2026-12-16.csv")
        self.assertEqual(stream.getvalue(), path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
