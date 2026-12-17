import os
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    def visit(self, name):
        self.app.sidebar.radio[0].set_value(name).run()
        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.session_state["section"], name)
        self.assertEqual(self.app.session_state["navigation"], name)

    def upload(self, name="sales.csv"):
        self.visit("Data Upload")
        content = (ROOT / "samples" / name).read_bytes()
        self.app.file_uploader[0].set_value((name, content, "application/octet-stream")).run()
        self.assertFalse(self.app.exception)

    def analyze(self):
        self.visit("Business Analysis")
        app = self.app
        next(box for box in app.selectbox if box.label == "Measure").select("Revenue")
        next(b for b in app.button if b.label == "Run Analysis").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[-2].value, "150.75")

    def test_getting_started(self):
        self.assertEqual(self.app.title[0].value, "InsightFlow AI")
        self.assertFalse(self.app.metric)
        self.visit("Visualizations")
        self.assertTrue(any("Data Upload" in item.value for item in self.app.info))
        self.app.button[0].click().run()
        self.assertEqual(self.app.session_state["section"], "Data Upload")

    @patch.dict(os.environ, {"GEMINI_API_KEY": ""})
    def test_all_views_and_saved_results(self):
        app = self.app
        self.upload()
        self.visit("Data Profiling")
        self.assertEqual(app.metric[2].value, "100.00%")
        self.visit("Data Cleaning")
        app.button[-1].click().run()
        self.analyze()
        with patch("business_analysis.analyze_with_records", side_effect=AssertionError("Queries repeated")):
            self.visit("Visualizations")
            self.assertTrue(app.get("plotly_chart"))
            self.visit("AI Insights")
            self.assertTrue(any("temporarily unavailable" in i.value for i in app.info))
            self.assertTrue(any("JSON" in exp.label for exp in app.expander))
            self.visit("Report Generation")
            self.assertEqual(len(app.get("download_button")), 4)
            self.visit("Home")
            self.visit("Business Analysis")
            self.assertEqual(app.session_state["original"].shape, (3, 3))
            self.assertEqual(app.metric[-2].value, "150.75")
        app.selectbox[0].select("Units").run()
        self.assertNotIn("analysis_results", app.session_state)
        self.assertEqual(len(app.get("download_button")), 2)

    def test_switch_sheet_clears_saved_results(self):
        self.upload("sales.xlsx")
        self.analyze()
        self.visit("Data Upload")
        self.app.selectbox[0].select("Inventory").run()
        self.assertNotIn("analysis_results", self.app.session_state)
        self.visit("Data Profiling")
        self.assertEqual(self.app.session_state["original"].shape, (2, 2))
        self.assertFalse(self.app.get("download_button"))

    def test_cleaned_selection_persists_until_reset(self):
        self.upload()
        app = self.app
        self.visit("Data Cleaning")
        app.checkbox[0].check().run()
        app.button[-1].click().run()
        self.visit("Business Analysis")
        app.radio[0].set_value("Cleaned").run()
        app.selectbox[0].select("revenue")
        app.button[-1].click().run()
        self.visit("Report Generation")
        self.assertEqual(app.session_state["analysis_selection"][1], "Cleaned")
        self.assertEqual(app.metric[-2].value, "150.75")
        self.visit("Data Cleaning")
        app.button[0].click().run()
        self.assertNotIn("analysis_results", app.session_state)
        self.assertNotIn("applied", app.session_state)
        self.assertFalse(app.get("download_button"))

    def test_sales_settings_and_replacement(self):
        self.upload()
        app = self.app
        self.visit("Business Analysis")
        app.radio[1].set_value("Sales").run()
        for widget in app.selectbox:
            if widget.label in ("Revenue", "Region"):
                widget.select(widget.label)
        app.button[-1].click().run()
        self.visit("Visualizations")
        self.assertEqual(app.session_state["analysis_results"][0]["Total revenue"].iat[0, 0], 150.75)
        self.assertTrue(app.get("plotly_chart"))
        self.visit("Data Upload")
        app.file_uploader[0].set_value(("sales.csv", b"Region,Revenue\nEast,5\n", "text/csv")).run()
        self.assertNotIn("analysis_results", app.session_state)
        self.visit("Report Generation")
        self.assertFalse(app.get("download_button"))
        self.assertEqual(app.session_state["original"].shape, (1, 2))
