import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from business_analysis import analyze_with_records
from visualization import comparison_chart, distribution_charts


ROOT = Path(__file__).resolve().parents[1]


class ChartTests(unittest.TestCase):
    def setUp(self):
        self.sales = pd.DataFrame({
            "region": ["East", "West", "East", "West", "East", "East", "West"],
            "category": ["A", "A", "B", "B", "B", "A", "A"],
            "product": list("ABCDEFA"),
            "date": ["2026-01-02"] * 3 + ["2026-03-02"] * 3 + ["invalid"],
            "revenue": [10, 25, 12, 8, 20, 11, 100],
        })
        self.mapping = {name: name for name in self.sales}
        self.results, _, self.records = analyze_with_records(self.sales, self.mapping)

    def test_categories_and_regions(self):
        for group in ["category", "region"]:
            name = "Revenue by " + group
            table = self.results[name]
            bars = comparison_chart(name, table, self.mapping).data[0]
            self.assertEqual(list(bars.y), table.revenue.tolist())
            expected = self.sales.groupby(group).revenue.sum()
            self.assertEqual(dict(zip(bars.x, bars.y)), expected.to_dict())

    def test_month_gap_and_invalid_date(self):
        name = "Monthly performance"
        table = self.results[name]
        line = comparison_chart(name, table, self.mapping).data[0]
        self.assertEqual(pd.DatetimeIndex(line.x).month.tolist(), [1, 2, 3])
        self.assertTrue(pd.isna(line.y[1]))
        self.assertEqual([line.y[0], line.y[2]], table.revenue.tolist())
        self.assertEqual(table.revenue.tolist(), [47, 39])
        self.assertIsNone(comparison_chart(name, table.head(1), self.mapping))

    def test_top_five_in_sql_order(self):
        name = "Top five products"
        table = self.results[name]
        chart = comparison_chart(name, table, self.mapping)
        bars = chart.data[0]
        self.assertEqual(bars.orientation, "h")
        self.assertEqual(chart.layout.yaxis.autorange, "reversed")
        self.assertEqual(list(bars.y), table["product"].tolist())
        expected = self.sales.groupby("product").revenue.sum().nlargest(5)
        self.assertEqual(list(bars.x), expected.tolist())

    def test_distribution_and_outliers(self):
        hist, box = distribution_charts(self.records, self.mapping)
        self.assertEqual(hist.data[0].type, "histogram")
        self.assertEqual(box.data[0].boxpoints, "outliers")
        self.assertEqual(list(hist.data[0].x), self.sales.revenue.tolist())
        self.assertEqual(list(box.data[0].x), self.sales.revenue.tolist())
        self.assertEqual(sum(hist.data[0].x), self.results["Total revenue"].iat[0, 0])

    def test_general_measure_and_missing_categories(self):
        data = pd.DataFrame({"Time": ["2", "bad", "7", None], "Team": ["A", "A", None, "B"]})
        mapping = {"measure": "Time", "category": "Team"}
        tables, _, records = analyze_with_records(data, mapping)
        name = "Category comparison"
        bars = comparison_chart(name, tables[name], mapping).data[0]
        self.assertEqual(dict(zip(bars.x, bars.y)), {"A": 2, "(Missing)": 7})
        charts = distribution_charts(records, mapping)
        self.assertEqual(len(charts), 1)
        self.assertEqual(list(charts[0].data[0].x), [2, 7])
        self.assertEqual(charts[0].layout.xaxis.title.text, "Time")

    def test_unsuitable_data(self):
        for frame in [pd.DataFrame(), pd.DataFrame({"revenue": [None, None]}),
                      pd.DataFrame({"revenue": [1, 1]})]:
            self.assertEqual(distribution_charts(frame, self.mapping), [])
        self.assertIsNone(comparison_chart("Revenue by region", pd.DataFrame(), self.mapping))


class ChartAppTests(unittest.TestCase):
    def test_original_and_cleaned(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        content = b"Time,Team\n2,A\n2,A\n5,B\n9,C\n"
        app.file_uploader[0].set_value(("times.csv", content, "text/csv")).run()
        app.checkbox[-1].check().run()
        app.button[-1].click().run()
        app.toggle[0].set_value(True).run()
        for source, count, total in [("Original", 3, "18.00"), ("Cleaned", 2, "16.00")]:
            app.radio[0].set_value(source).run()
            app.selectbox[0].select("Time")
            app.selectbox[1].select("Team")
            app.button[-1].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[-2].value, total)
            self.assertEqual(len(app.get("plotly_chart")), count)
