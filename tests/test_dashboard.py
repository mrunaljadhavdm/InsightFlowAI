from datetime import date
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch

import pandas as pd
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from reporting import excel_report, html_report, report_tables
from visualization import category_colors, category_donut, comparison_chart


class DashboardTests(unittest.TestCase):
    def sample(self):
        path = Path(__file__).resolve().parents[1] / "app.py"
        self.app = AppTest.from_file(str(path), default_timeout=30).run()
        self.click("Try Sample Dataset")
        return self.app.session_state["original"]

    def click(self, label):
        next(b for b in self.app.button if b.label == label).click().run()
        self.assertFalse(self.app.exception)

    def test_date_region_reports_and_reset(self):
        data = self.sample()
        app = self.app
        app.date_input[0].set_value((date(2026, 1, 2), date(2026, 3, 31))).run()
        next(m for m in app.multiselect if m.label == "Filter by region").select("East").run()
        selected = data[data.Date.between("2026-01-02", "2026-03-31") & (data.Region == "East")]
        self.assertNotIn("analysis_results", app.session_state)
        with patch("reporting.report_tables", wraps=report_tables) as build:
            self.click("Run Analysis")
            tables = report_tables(*build.call_args.args, **build.call_args.kwargs)
        book = load_workbook(BytesIO(excel_report(tables)))
        cards = dict(list(book["Business KPIs"].values)[1:])
        self.assertAlmostEqual(cards["Total revenue"], selected.Revenue.sum())
        self.assertEqual(cards["Total orders"], selected["Order ID"].nunique())
        self.assertIn(f"{selected.Revenue.sum():,.2f}", html_report(tables).decode())
        app.sidebar.radio[0].set_value("Visualizations").run()
        results = app.session_state["analysis_results"][0]
        self.assertAlmostEqual(results["Monthly performance"].revenue.sum(), selected.Revenue.sum())
        self.click("Reset Filters")
        self.assertFalse(app.date_input[0].value)
        results = app.session_state["analysis_results"][0]
        self.assertAlmostEqual(results["Total revenue"].iat[0, 0], data.Revenue.sum())

    def test_general_single_day_and_partial_dates(self):
        data = self.sample()
        app = self.app
        next(r for r in app.radio if r.label == "Analysis type").set_value("General").run()
        day = date(2026, 1, 2)
        app.date_input[0].set_value((day,)).run()
        self.assertNotIn("analysis_results", app.session_state)
        app.date_input[0].set_value((day, day)).run()
        self.click("Run Analysis")
        summary = app.session_state["analysis_results"][0]["Numerical summary"]
        self.assertAlmostEqual(summary.total.iloc[0], data[data.Date == day.isoformat()].Revenue.sum())

    def test_category_views_keep_values_and_colors(self):
        table = pd.DataFrame({"category": ["B", "C"], "revenue": [5, 3]})
        colors = category_colors(pd.Series(["A", "B", "C"]))
        bars = comparison_chart("Revenue by category", table, {}, colors)
        donut = category_donut(bars)
        self.assertEqual(list(donut.data[0].values), [5, 3])
        self.assertEqual(list(donut.data[0].marker.colors), [colors["B"], colors["C"]])
        self.assertEqual(donut.layout.height, 315)
        table.loc[0, "revenue"] = -1
        bars = comparison_chart("Revenue by category", table, {}, colors)
        self.assertIs(category_donut(bars), bars)

