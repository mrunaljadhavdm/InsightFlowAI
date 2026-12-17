import json
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from ai_insights import build_summary, generate_insights, validate_report
from business_analysis import analyze_with_records
from profiling import column_profile, numerical_profile, quality


ROOT = Path(__file__).resolve().parents[1]
MOCK_REPORT = {
    "executive": "The analysis covers [[rows]] records.",
    "findings": "The measure averages [[average]].",
    "performance": "",
    "quality": "There are [[missing_cells]] missing cells.",
    "recommendations": "Review the [[duplicate_rows]] repeated rows before reporting the total.",
}


def summary_for(data, mapping, mode):
    results, _, records = analyze_with_records(data, mapping)
    _, flags = numerical_profile(data, column_profile(data)["Role"])
    return build_summary(mode, results, records, quality(data, flags), mapping)


class SummaryTests(unittest.TestCase):
    def test_sales_accuracy_and_privacy(self):
        data = pd.DataFrame({
            "Customer ID": ["secret-id", "secret-id", "B", "C", "D", "E"],
            "Customer email": ["personal@example.org"] * 6,
            "Sales": [10, 10, 10, 10, 100, 10],
            "Day": ["2026-01-03"] * 3 + ["2026-02-03", "2026-02-04", "bad"],
        })
        mapping = {"order_id": "Customer ID", "category": "Customer email",
                   "date": "Day", "revenue": "Sales"}
        summary = summary_for(data, mapping, "Sales")
        facts = summary["facts"]
        self.assertEqual(facts["total_revenue"], data.Sales.sum())
        self.assertEqual(facts["total_orders"], 5)
        self.assertEqual(facts["average_order_value"], 30)
        self.assertEqual(facts["category_1_revenue"], 150)
        self.assertEqual(facts["month_2"], "2026-02")
        self.assertEqual(facts["latest_change_pct"], round((110 / 30 - 1) * 100, 2))
        self.assertEqual(facts["unusable_month"], 1)
        self.assertEqual(facts["outlier_cells"], 1)
        self.assertEqual(facts["duplicate_rows"], 1)
        for private in ["secret-id", "personal@example.org", "Customer", "Day", "2026-01-03"]:
            self.assertNotIn(private, json.dumps(summary, allow_nan=False))

    def test_general_invalid_and_missing(self):
        data = pd.DataFrame({"Minutes": ["4", "bad", None, "8"], "Branch": ["X", "X", "Y", "Y"]})
        summary = summary_for(data, {"measure": "Minutes", "category": "Branch"}, "General")
        facts = summary["facts"]
        self.assertEqual(facts["total"], 12)
        self.assertEqual(facts["average"], 6)
        self.assertEqual(facts["observations"], 2)
        self.assertEqual(facts["missing_cells"], 1)
        self.assertEqual(facts["unusable_measure"], 2)
        self.assertEqual(facts["category_1_total"], 8)
        self.assertNotIn("latest_change_pct", facts)
        self.assertNotIn("Minutes", json.dumps(summary, allow_nan=False))

    def test_bounds_and_zero_base(self):
        data = pd.DataFrame({"when": pd.date_range("2025-01-01", periods=12, freq="MS"),
                             "amount": [10] * 10 + [0, 12], "label": list("abcdefghijkl")})
        facts = summary_for(data, {"date": "when", "revenue": "amount", "category": "label"}, "Sales")["facts"]
        self.assertEqual(facts["month_1"], "2025-07")
        self.assertNotIn("month_7", facts)
        self.assertNotIn("category_6_revenue", facts)
        self.assertNotIn("latest_change_pct", facts)
        json.dumps(facts, allow_nan=False)


@patch.dict("os.environ", {"GEMINI_API_KEY": "mock-secret"})
@patch("ai_insights.http.client.HTTPSConnection")
class MockedApiTests(unittest.TestCase):
    def setUp(self):
        self.summary = {"mode": "General", "facts": {"rows": 3, "average": 15,
                        "missing_cells": 0, "duplicate_rows": 1}}

    def test_no_consent_or_key(self, connection):
        with self.assertRaisesRegex(RuntimeError, "Confirm"):
            generate_insights(self.summary)
        with patch.dict("os.environ", {"GEMINI_API_KEY": ""}):
            with self.assertRaisesRegex(RuntimeError, "GEMINI_API_KEY"):
                generate_insights(self.summary, confirmed=True)
        connection.assert_not_called()

    def test_successful_mock_request(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"candidates": [
            {"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(MOCK_REPORT)}]}}
        ]}).encode()
        report = generate_insights(self.summary, confirmed=True)
        self.assertEqual(report["findings"], "The measure averages 15.")
        self.assertIsNone(report["performance"])
        connection.assert_called_once_with("generativelanguage.googleapis.com", timeout=20)
        args, kwargs = connection.return_value.request.call_args
        self.assertEqual(args[0], "POST")
        self.assertNotIn("mock-secret", kwargs["body"])
        parts = json.loads(kwargs["body"])["contents"][0]["parts"]
        self.assertEqual(json.loads(parts[1]["text"]), self.summary)
        connection.return_value.close.assert_called_once()

    def test_timeout_and_network(self, connection):
        for error in [TimeoutError("mock-secret"), OSError("mock-secret")]:
            connection.return_value.request.side_effect = error
            with self.assertRaises(RuntimeError) as caught:
                generate_insights(self.summary, confirmed=True)
            self.assertNotIn("mock-secret", str(caught.exception))

    def test_http_and_malformed_responses(self, connection):
        response = connection.return_value.getresponse.return_value
        for status in [401, 429, 503, 200]:
            response.status = status
            response.read.return_value = b'{"candidates":[]}'
            with self.assertRaises(RuntimeError):
                generate_insights(self.summary, confirmed=True)

    def test_reject_unverified_claims(self, connection):
        for text in ["Sales are 990.", "[[unknown]]", "Up due to ads [[rows]]",
                     "Double [[rows]]", "Improve performance."]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate_report(json.dumps({**MOCK_REPORT, "findings": text}), self.summary["facts"])
        with self.assertRaises(ValueError):
            validate_report(json.dumps({**MOCK_REPORT, "performance": "Revenue fell [[latest_change_pct]]%."}),
                            {**self.summary["facts"], "latest_change_pct": 10})
        connection.assert_not_called()


class InsightsAppTests(unittest.TestCase):
    @patch.dict("os.environ", {"GEMINI_API_KEY": ""})
    @patch("ai_insights.http.client.HTTPSConnection")
    def test_no_key_preserves_local_analysis(self, connection):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        app.file_uploader[0].set_value(("times.csv", b"Time\n5\n15\n", "text/csv")).run()
        app.toggle[0].set_value(True).run()
        app.selectbox[0].select("Time")
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[-1].value, "10.00")
        self.assertTrue(app.button[-1].disabled)
        connection.assert_not_called()

    @patch.dict("os.environ", {"GEMINI_API_KEY": "mock-only"})
    @patch("ai_insights._request_text", side_effect=TimeoutError("private detail"))
    def test_cleaned_sales_timeout(self, request):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        data = b"Revenue,Customer ID\n10,001\n10,001\n20,002\n"
        app.file_uploader[0].set_value(("local.csv", data, "text/csv")).run()
        app.checkbox[-1].check().run()
        app.button[-1].click().run()
        app.toggle[0].set_value(True).run()
        app.radio[0].set_value("Cleaned").run()
        app.radio[1].set_value("Sales").run()
        for widget in app.selectbox:
            if widget.label == "Revenue":
                widget.select("Revenue")
        app.button[-1].click().run()
        app.checkbox[-1].check()
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertIn("timed out", app.warning[-1].value)
        self.assertNotIn("private detail", app.warning[-1].value)
        facts = request.call_args.args[0]["facts"]
        self.assertEqual(facts["total_revenue"], 30)
        self.assertEqual(facts["duplicate_rows"], 0)
        self.assertEqual(app.metric[-1].value, "30.00")
        request.assert_called_once()

    @patch.dict("os.environ", {"GEMINI_API_KEY": "mock-only"})
    @patch("ai_insights._request_text", return_value=json.dumps(MOCK_REPORT))
    def test_approval_and_changed_selection(self, request):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        app.file_uploader[0].set_value(("local.csv", b"Time,Name\n10,Pat\n10,Pat\n20,Sam\n", "text/csv")).run()
        app.toggle[0].set_value(True).run()
        app.selectbox[0].select("Time")
        app.button[-1].click().run()
        self.assertEqual(app.button[-1].label, "Generate AI Insights")
        app.button[-1].click().run()
        request.assert_not_called()
        app.checkbox[-1].check()
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        request.assert_called_once()
        self.assertNotIn("Pat", json.dumps(request.call_args.args[0]))
        self.assertIn("insights", app.session_state)
        self.assertFalse(app.checkbox[-1].value)
        app.button[-1].click().run()
        request.assert_called_once()
        app.checkbox[-1].check()
        app.button[-1].click().run()
        self.assertEqual(request.call_count, 2)
        app.selectbox[1].select("Name").run()
        self.assertNotIn("insights", app.session_state)
        self.assertEqual(request.call_count, 2)
