import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from reporting import excel_report, html_report, report_tables


ROOT = Path(__file__).resolve().parents[1]


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    def click(self, label):
        next(button for button in self.app.button if button.label == label).click().run()
        self.assertFalse(self.app.exception)

    def visit(self, page):
        self.app.sidebar.radio[0].set_value(page).run()
        self.assertFalse(self.app.exception)

    def test_sample_uses_real_rows(self):
        self.click("Try Sample Dataset")
        state = self.app.session_state
        sales = pd.read_csv(ROOT / "samples" / "retail_sales.csv")
        pd.testing.assert_frame_equal(state["original"], sales)
        self.assertEqual(state["section"], "Business Analysis")
        results = state["analysis_results"][0]
        self.assertAlmostEqual(results["Total revenue"].iat[0, 0], sales.Revenue.sum())
        self.assertEqual(results["Total orders"].iat[0, 0], sales["Order ID"].nunique())
        self.assertEqual(len(results["Monthly performance"]), sales.Date.str[:7].nunique())
        self.visit("Visualizations")
        self.assertTrue(self.app.get("plotly_chart"))

    def test_filtered_report_and_charts(self):
        self.click("Try Sample Dataset")
        app = self.app
        sales = app.session_state["original"]
        selected = sales.loc[(sales.Region == "West") & (sales.Category == "Office")]
        for field, value in [("region", "West"), ("category", "Office")]:
            widget = next(m for m in app.multiselect if m.label == "Filter by " + field)
            widget.select(value).run()
        self.assertNotIn("analysis_results", app.session_state)
        self.assertFalse(app.get("download_button"))
        with patch("reporting.report_tables", wraps=report_tables) as build:
            self.click("Run Analysis")
            tables = report_tables(*build.call_args.args, **build.call_args.kwargs)
        results = app.session_state["analysis_results"][0]
        self.assertAlmostEqual(results["Total revenue"].iat[0, 0], selected.Revenue.sum())
        self.assertEqual(results["Total orders"].iat[0, 0], selected["Order ID"].nunique())
        self.assertEqual(dict(tables["Data Quality"].values)["Rows"], len(selected))
        self.assertEqual(tables["Descriptive Statistics"].iloc[0]["count"], len(selected))
        book = load_workbook(BytesIO(excel_report(tables)))
        self.assertAlmostEqual(dict(list(book["Business KPIs"].values)[1:])["Total revenue"],
                               selected.Revenue.sum())
        overview = dict(list(book["Dataset Overview"].values)[1:])
        self.assertEqual(overview["Filter by region"], "West")
        self.assertIn(f"{selected.Revenue.sum():,.2f}", html_report(tables).decode())
        with patch("streamlit.plotly_chart") as plot:
            self.visit("Visualizations")
            bars = plot.call_args_list[0].args[0].data[0]
            self.assertAlmostEqual(sum(bars.y), selected.Revenue.sum())

    def test_invalid_replacement_preserves_session(self):
        self.click("Try Sample Dataset")
        self.visit("Data Upload")
        self.app.file_uploader[0].set_value(("empty.csv", b"", "text/csv")).run()
        self.assertFalse(self.app.exception)
        self.assertTrue(self.app.session_state["demo"])
        self.assertIn("analysis_results", self.app.session_state)
        self.assertTrue(any("previous dataset" in w.value for w in self.app.warning))

    def test_sample_needs_confirmation_to_replace_upload(self):
        self.click("Upload Dataset")
        self.app.file_uploader[0].set_value(("user.csv", b"Revenue\n82\n", "text/csv")).run()
        self.visit("Home")
        self.click("Try Sample Dataset")
        self.assertEqual(self.app.session_state["original"].Revenue.tolist(), [82])
        self.click("Cancel")
        self.assertNotIn("confirm_sample", self.app.session_state)
        self.click("Try Sample Dataset")
        self.click("Replace with sample")
        self.assertIn("analysis_results", self.app.session_state)

    def test_empty_filter_cannot_export(self):
        self.click("Try Sample Dataset")
        for field, value in [("category", "Travel"), ("product", "Desk Lamp")]:
            widget = next(m for m in self.app.multiselect if m.label == "Filter by " + field)
            widget.select(value).run()
        self.assertFalse(self.app.get("download_button"))
        self.assertNotIn("analysis_results", self.app.session_state)
        self.assertTrue(any("No rows match" in i.value for i in self.app.info))

    def test_filtered_general_cleaned_and_chart_controls(self):
        self.click("Upload Dataset")
        app = self.app
        content = b"Minutes,Team\n2,A\n2,A\n6,A\n90,B\n"
        app.file_uploader[0].set_value(("times.csv", content, "text/csv")).run()
        self.visit("Data Cleaning")
        app.checkbox[-1].check().run()
        self.click("Apply Cleaning")
        self.visit("Business Analysis")
        app.radio[0].set_value("Cleaned").run()
        app.selectbox[0].select("Minutes")
        app.selectbox[1].select("Team").run()
        app.multiselect[-1].select("A").run()
        self.click("Run Analysis")
        self.assertEqual(app.metric[-1].value, "4.00")
        self.visit("Visualizations")
        with patch("streamlit.plotly_chart") as plot:
            app.toggle[-1].set_value(False).run()
            bars = plot.call_args_list[0].args[0].data[0]
            self.assertEqual(bars.textposition, "none")
            self.assertEqual(list(bars.y), [8])
        self.visit("Report Generation")
        self.assertEqual(len(app.get("download_button")), 4)
