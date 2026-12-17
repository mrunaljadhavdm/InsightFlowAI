import os
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from business_analysis import KPI_NAMES, analyze_with_records
from profiling import column_profile, numerical_profile, quality
from reporting import excel_report, html_report, report_tables
from visualization import comparison_chart, distribution_charts


ROOT = Path(__file__).resolve().parents[1]


def sales_example():
    data = pd.DataFrame({
        "ID": ["001", "001", "002", "003", "004"],
        "Amount": [10, 15, 25, 30, 20],
        "Team": ["=2+3", "West", "West", "North", "</script><script>alert(7)</script>"],
        "Item": ["Pen", "Pad", "Pen", "Bag", "Pen"],
        "Day": ["2026-01-01", "2026-01-01", "2026-01-05", "2026-02-03", "2026-02-04"],
    })
    mapping = {"revenue": "Amount", "order_id": "ID", "category": "Item",
               "product": "Item", "region": "Team", "date": "Day"}
    results, notes, records = analyze_with_records(data, mapping)
    cards = {key: results[key].iat[0, 0] for key in KPI_NAMES if key in results}
    stats, flags = numerical_profile(data, column_profile(data)["Role"])
    tables = report_tables("Sales <test>.csv", "Original", "Sales", mapping,
                           quality(data, flags), cards, results, stats,
                           columns=len(data.columns), notes=notes)
    charts = []
    for name, table in results.items():
        chart = comparison_chart(name, table, mapping)
        if chart is not None:
            charts.append(chart)
    return data, tables, charts + distribution_charts(records, mapping)


class ReportTests(unittest.TestCase):
    def test_workbook_matches_sql_and_pandas(self):
        data, tables, _ = sales_example()
        book = load_workbook(BytesIO(excel_report(tables)), data_only=False)
        self.assertEqual(book.sheetnames, list(tables))
        self.assertNotIn("Cleaning Summary", book.sheetnames)
        self.assertNotIn("AI Insights", book.sheetnames)
        self.assertEqual(book["Business KPIs"].freeze_panes, "A2")
        values = dict(list(book["Business KPIs"].values)[1:])
        self.assertEqual(values, dict(tables["Business KPIs"].values))
        self.assertEqual(values["Total revenue"], data.Amount.sum())
        self.assertEqual(values["Total orders"], data.ID.nunique())
        self.assertEqual(values["Average order value"], data.groupby("ID").Amount.sum().mean())
        self.assertEqual(book["Monthly Performance"]["B2"].value, 50)
        self.assertEqual(book["Monthly Performance"]["C3"].value, 0)
        self.assertEqual(book["Descriptive Statistics"]["A2"].value, "Amount")
        self.assertEqual(book["Top Products"]["B2"].value, 55)
        self.assertEqual(book["Category Analysis"]["B2"].value, 55)
        self.assertIn("Category Counts", book.sheetnames)

    def test_excel_untrusted_text(self):
        _, tables, _ = sales_example()
        tables["Cleaning Summary"] = pd.DataFrame({"=header": ["=1+1", "+2", "@example", "-3", "\t=5"]})
        book = load_workbook(BytesIO(excel_report(tables)), data_only=False)
        for sheet in book:
            for row in sheet:
                for cell in row:
                    self.assertNotEqual(cell.data_type, "f")
        self.assertTrue(all(c.data_type == "s" for c in book["Cleaning Summary"]["A"]))
        self.assertIn("=2+3", [c.value for c in book["Regional Analysis"]["A"]])

    def test_offline_html(self):
        _, tables, charts = sales_example()
        page = html_report(tables, charts).decode()
        self.assertIn("Sales analysis | Original data", page)
        self.assertIn("Sales &lt;test&gt;.csv", page)
        self.assertIn("<strong>100.00</strong>", page)
        self.assertIn("&lt;script&gt;alert(7)", page)
        self.assertNotIn("<script>alert(7)", page)
        self.assertNotIn("<script src=", page)
        self.assertEqual(page.count('class="plot"'), len(charts))
        self.assertNotIn("AI Insights", page)

    def test_category_only(self):
        data = pd.DataFrame({"Branch": ["West", "East", "East"]})
        mapping = {"category": "Branch"}
        results, _, _ = analyze_with_records(data, mapping)
        tables = report_tables("counts.csv", "Original", "General", mapping,
                               quality(data, pd.DataFrame()), {}, results, None,
                               columns=1, insights={"Performance": None})
        book = load_workbook(BytesIO(excel_report(tables)))
        self.assertEqual(book.sheetnames, ["Dataset Overview", "Data Quality", "Category Analysis"])
        self.assertEqual(book["Category Analysis"]["B2"].value, 2)
        self.assertNotIn(b"<script>", html_report(tables))

    def test_general_cleaned_and_optional_text(self):
        data = pd.DataFrame({"Time": [5, 10, 15], "Branch": ["A", "B", "A"]})
        mapping = {"category": "Branch", "measure": "Time"}
        results, notes, _ = analyze_with_records(data, mapping)
        stats, flags = numerical_profile(data, column_profile(data)["Role"])
        tables = report_tables("work.xlsx", "Cleaned", "General", mapping,
                               quality(data, flags), {"Average": data.Time.mean()}, results, stats,
                               columns=2, sheet="Delivery", notes=notes, cleaning=["Trimmed Branch"],
                               insights={"Section": "<test>", "Unavailable": None})
        book = load_workbook(BytesIO(excel_report(tables)))
        self.assertEqual(book["Cleaning Summary"]["A2"].value, "Trimmed Branch")
        self.assertEqual(book["Numerical Summary"]["C2"].value, data.Time.mean())
        self.assertEqual(book["AI Insights"].max_row, 2)
        page = html_report(tables).decode()
        self.assertIn("General analysis | Cleaned data", page)
        self.assertIn("&lt;test&gt;", page)
        self.assertNotIn("Monthly Performance", page)


class ReportAppTests(unittest.TestCase):
    @patch.dict(os.environ, {"GEMINI_API_KEY": ""})
    @patch("ai_insights._request_text")
    def test_downloads_follow_current_selection(self, request):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        data = b"Time,Team\n2,A\n2,A\n6,B\n"
        app.file_uploader[0].set_value(("times.csv", data, "text/csv")).run()
        app.checkbox[-1].check().run()
        app.button[-1].click().run()
        app.toggle[0].set_value(True).run()
        for version, total in [("Original", 10), ("Cleaned", 8)]:
            app.radio[0].set_value(version).run()
            self.assertEqual(len(app.get("download_button")), 2)
            app.selectbox[0].select("Time")
            with patch("reporting.report_tables", wraps=report_tables) as build:
                app.button[-1].click().run()
                self.assertFalse(app.exception)
                self.assertEqual(build.call_args.args[1], version)
                self.assertEqual(build.call_args.args[5]["Total"], total)
                self.assertFalse(any(build.call_args.kwargs["insights"].values()))
            buttons = [b.label for b in app.get("download_button")]
            self.assertEqual(buttons, ["Download cleaned CSV", "Download cleaned Excel",
                                       "Download Excel report", "Download HTML report"])
        app.selectbox[1].select("Team").run()
        self.assertEqual(len(app.get("download_button")), 2)
        request.assert_not_called()
