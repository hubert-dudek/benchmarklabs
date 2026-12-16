"""Run in this directory with python -m unittest -v test_cost_model."""
import unittest
from decimal import Decimal as D

import cost_model as model

def cells(rows):
    header, *data = model.formatted(rows)
    return {(r[0], r[1]): dict(zip(header, r)) for r in data}

class CostModelTest(unittest.TestCase):
    def test_managed_rows(self):
        rows = cells(model.scenarios())
        self.assertEqual(len(rows), 10)
        # 72 hours, per million, 30 days. Each pair is hourly then daily.
        expected = {
            "Lakeflow query": ("6.30 8.75 63.00", "0.53 0.73 5.25"),
            "Lakeflow CDC": ("60.48 84.00 604.80", "2.52 3.50 25.20"),
            "Snowflake Openflow": ("36.48 50.67 364.80", "32.08 44.56 320.80"),
            "Fivetran Standard": ("366.77 509.40 1249.35", "361.81 502.51 1199.79"),
            "Fivetran Enterprise": ("486.77 676.06 1647.89", "481.81 669.18 1598.33"),
        }
        for method, totals in expected.items():
            for sync, values in zip(("Hourly", "Daily"), totals):
                with self.subTest(method=method, sync=sync):
                    r = rows[method, sync]
                    self.assertEqual([r["total_72h"], r["per_1m_72h"], r["total_30d"]],
                                     values.split())

    def test_scheduled_cdc(self):
        for idle in (1, 5):
            short = model.costs(72, idle)
            for cadence, dbus in [("Hourly", "57.6"), ("Daily", "2.4")]:
                fee, compute = short["Lakeflow CDC", cadence]
                self.assertEqual(fee, 0)
                self.assertEqual(compute / model.DBU / 3, D(dbus))

    def test_five_minute_idle(self):
        rows = cells(model.scenarios(5))
        self.assertEqual([r["total_30d"] for (k, _), r in rows.items() if k.startswith("Fivetran")],
                         ["1383.75", "1205.39", "1782.29", "1603.93"])
        self.assertEqual(rows["Fivetran Standard", "Hourly"]["compute_72h"], "18.82")
        self.assertEqual(rows["Fivetran Enterprise", "Daily"]["compute_72h"], "0.98")

    def test_commitment_keeps_destination_sql_at_list(self):
        rows = cells(model.scenarios())
        for name, service, hourly, daily in [
            ("Standard", "13629.73", "1189.57", "1140.01"),
            ("Enterprise", "18173.08", "1568.18", "1518.62"),
        ]:
            for sync, total in (("Hourly", hourly), ("Daily", daily)):
                r = rows["Fivetran " + name, sync]
                self.assertEqual(r["commit_service_12x"], service)
                self.assertEqual(r["commit_total_30d"], total)
                self.assertEqual(D(r["commit_total_12x"]), D(service) + 12 * D(r["compute_30d"]))
            self.assertIsNone(model.commitment(name, model.QUOTES[name][720_000]))
            self.assertIsNone(model.commitment(name, D("6000")))  # higher discount band
        self.assertEqual(rows["Snowflake Openflow", "Daily"]["commit_total_30d"], "")

    def test_printed_curve_and_estimator(self):
        self.assertEqual(model.table_fee("Standard", 0), 0)
        self.assertEqual(model.table_fee("Standard", 1), 5)
        self.assertEqual(model.table_fee("Standard", 1_000_000), 500)
        self.assertEqual(model.table_fee("Enterprise", 4_000_000), D("1346.67"))
        with self.assertRaises(ValueError):
            model.table_fee("Standard", 16_000_000)
        rows = cells(model.curves())
        self.assertEqual([r["table_fee"] for r in rows.values()],
                         ["14.90", "361.40", "1195.60", "18.23", "481.40", "1594.13"])
        self.assertEqual(rows["Enterprise", "20000"]["quoted_fee"], "18.23")
        self.assertEqual(rows["Standard", "7200000"]["quote_minus_table"], "-0.01")
        self.assertEqual(rows["Enterprise", "7200000"]["quote_minus_table"], "0.00")

    def test_openflow_warehouse_billed_minutes(self):
        rows = cells(model.openflow_warehouse())
        for minute in (4, 10, 15, 30, 60):
            self.assertEqual(D(rows["Gen1", str(minute)]["daily_30d"]), minute)
            self.assertEqual(D(rows["Gen2", str(minute)]["hourly_30d"]), 30 * minute)
        self.assertEqual(rows["Gen1", "2"]["hourly_30d"], "48.00")
        scenarios = cells(model.scenarios())
        for cadence, minutes in [("Hourly", "2"), ("Daily", "4")]:
            with self.subTest(cadence=cadence):
                case = scenarios["Snowflake Openflow", cadence]
                self.assertEqual(rows["Gen1", minutes][cadence.lower() + "_30d"], case["compute_30d"])
                self.assertEqual(case["service_30d"], "316.80")

if __name__ == "__main__":
    unittest.main()
