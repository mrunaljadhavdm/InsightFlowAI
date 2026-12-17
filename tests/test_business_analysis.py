import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from business_analysis import analyze


ROOT = Path(__file__).resolve().parents[1]


class BusinessTests(unittest.TestCase):
    def setUp(self):
        self.sales = pd.DataFrame({
            "Order ID": ["001", "001", "002", "003", None],
            "Amount": [10, 15, 30, 20, 5],
            "Units": [1, 2, 3, 2, 1],
            "Group": ["A", "B", "A", "B", "A"],
            "Day": ["2025-12-01", "2025-12-02", "2026-01-01", "2026-02-01", "bad"],
        })
        self.mapping = {"order_id": "Order ID", "revenue": "Amount", "quantity": "Units",
                        "category": "Group", "date": "Day"}

    def test_order_metrics_and_preservation(self):
        before = self.sales.copy()
        results, _ = analyze(self.sales, self.mapping)
        self.assertEqual(results["Total revenue"].iat[0, 0], 80)
        self.assertEqual(results["Total quantity"].iat[0, 0], 9)
        self.assertEqual(results["Total orders"].iat[0, 0], 3)
        self.assertEqual(results["Average order value"].iat[0, 0], 25)
        pd.testing.assert_frame_equal(self.sales, before)

    def test_group_totals_against_pandas(self):
        results, _ = analyze(self.sales, {**self.mapping, "region": "Group"})
        expected = self.sales.groupby("Group").Amount.sum()
        for group in ["category", "region"]:
            actual = results["Revenue by " + group].set_index(group).revenue
            pd.testing.assert_series_equal(actual, expected, check_names=False, check_dtype=False)

    def test_months_and_invalid_dates(self):
        results, notes = analyze(self.sales, self.mapping)
        monthly = results["Monthly performance"]
        self.assertEqual(monthly.month.tolist(), ["2025-12", "2026-01", "2026-02"])
        self.assertEqual(monthly.revenue.tolist(), [25, 30, 20])
        self.assertTrue(pd.isna(monthly.change_pct[0]))
        self.assertAlmostEqual(monthly.change_pct[1], 20)
        self.assertAlmostEqual(monthly.change_pct[2], -100 / 3)
        self.assertTrue(notes)

    def test_zero_and_gap(self):
        data = pd.DataFrame({"Day": ["2026-01-01", "2026-02-01", "2026-04-01"],
                             "Amount": [0, 100, 120], "Order ID": [None, "", " "]})
        results, _ = analyze(data, self.mapping)
        self.assertEqual(results["Total orders"].iat[0, 0], 0)
        self.assertTrue(pd.isna(results["Average order value"].iat[0, 0]))
        self.assertTrue(results["Monthly performance"].change_pct.isna().all())

    def test_empty_and_partial(self):
        self.assertFalse(analyze(pd.DataFrame(), self.mapping)[0])
        self.assertFalse(analyze(self.sales, {})[0])
        results, notes = analyze(self.sales, {"quantity": "Units", "order_id": "missing"})
        self.assertEqual(list(results), ["Total quantity"])
        self.assertTrue(notes)

    def test_top_five(self):
        data = pd.DataFrame({"Item": list("ABCDEFA"), "Amount": [2, 5, 4, 3, 1, 5, 6]})
        results, _ = analyze(data, {"product": "Item", "revenue": "Amount"})
        self.assertEqual(results["Top five products"]["product"].tolist(), list("ABFCD"))

    def test_general_mode_and_untrusted_headers(self):
        header = 'x"; DROP TABLE records; --'
        data = pd.DataFrame({header: ["10", "20", "invalid", "40"], "Team": ["A", "A", "B", "B"]})
        results, notes = analyze(data, {"measure": header, "category": "Team"})
        summary = results["Numerical summary"].iloc[0]
        self.assertAlmostEqual(summary.average, 70 / 3)
        self.assertEqual(summary.observations, 3)
        self.assertEqual(results["Category comparison"].average.tolist(), [40, 15])
        self.assertTrue(notes)
        counts, _ = analyze(data, {"category": "Team"})
        self.assertEqual(counts["Category counts"].records.tolist(), [2, 2])

    def test_unusable_values(self):
        data = pd.DataFrame({"Amount": ["bad", "inf"], "Day": ["bad", None]})
        results, notes = analyze(data, {"revenue": "Amount", "date": "Day"})
        self.assertEqual(results, {})
        self.assertEqual(len(notes), 3)


class AnalysisAppTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        content = b"Order ID,Cost,Region\n001,10,East\n001,10,East\n002,20,West\n"
        self.app.file_uploader[0].set_value(("orders.csv", content, "text/csv")).run()

    def test_general_original(self):
        app = self.app
        app.toggle[0].set_value(True).run()
        self.assertEqual(app.selectbox[0].options, ["Cost"])
        self.assertIn("Region", app.selectbox[1].options)
        self.assertTrue(any("Measure: Numerical" in c.value for c in app.caption))
        self.assertTrue(any("Category: Descriptive" in c.value for c in app.caption))
        app.selectbox[0].select("Cost")
        app.selectbox[1].select("Region")
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[-2].value, "40.00")
        self.assertEqual(len(app.code), 2)

    def test_mixed_measure_and_large_total(self):
        app = self.app
        content = (b"Product ID,Price,Product,Active,Date\n"
                   b"001,123456789012.25,Pen,True,2026-01-01\n"
                   b"002,bad,Book,False,2026-01-02\n"
                   b"003,,Bag,False,2026-01-03\n")
        app.file_uploader[0].set_value(("prices.csv", content, "text/csv")).run()
        app.toggle[0].set_value(True).run()
        self.assertEqual(app.selectbox[0].options, ["Price"])
        app.selectbox[0].select("Price").run()
        self.assertTrue(any("invalid numeric values (1)" in w.value for w in app.warning))
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[-2].value, "123,456,789,012.25")
        self.assertEqual(app.metric[-3].value, "1")

    def test_category_only(self):
        app = self.app
        content = b"Region,Product\nEast,Pen\nWest,Bag\n"
        app.file_uploader[0].set_value(("labels.csv", content, "text/csv")).run()
        app.toggle[0].set_value(True).run()
        self.assertEqual(app.selectbox[0].options, [])
        app.selectbox[1].select("Region")
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[-1].value["records"].tolist(), [1, 1])

    def test_cleaned_sales_and_reset(self):
        app = self.app
        app.checkbox[-1].check().run()
        app.button[-1].click().run()
        app.toggle[0].set_value(True).run()
        app.radio[0].set_value("Cleaned").run()
        app.radio[1].set_value("Sales").run()
        for widget in app.selectbox:
            if widget.label == "Revenue":
                widget.select("Cost")
            if widget.label == "Order ID":
                widget.select("Order ID")
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertEqual([m.value for m in app.metric[-3:]], ["30.00", "2", "15.00"])
        self.assertTrue(any("COUNT(DISTINCT" in code.value for code in app.code))
        app.button[0].click().run()
        self.assertFalse(app.code)
        self.assertFalse(app.toggle[0].value)
