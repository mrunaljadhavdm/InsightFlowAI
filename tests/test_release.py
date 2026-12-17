import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from business_analysis import analyze
from reader import MAX_UPLOAD_BYTES, read_dataset


ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_reader_checks_limit_before_parsing(self):
        upload = BytesIO(b"Value\n1")
        upload.name = "values.csv"
        with patch.object(upload, "seek", return_value=MAX_UPLOAD_BYTES + 1):
            with self.assertRaisesRegex(ValueError, "20 MB"):
                read_dataset(upload, None)

    def test_sql_uses_fixed_fields_and_literal_values(self):
        field = 'Customer "group"; SELECT 1'
        label = "O'Brien; SELECT 2"
        frame = pd.DataFrame({field: [label, label], "Amount": [4, 8]})
        results, _ = analyze(frame, {"category": field, "measure": "Amount"})
        row = results["Category comparison"].iloc[0]
        self.assertEqual(row["category"], label)
        self.assertEqual(row["total"], 12)

    @patch.dict("os.environ", {"GEMINI_API_KEY": ""})
    def test_sessions_keep_separate_data_and_results(self):
        first = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
        next(b for b in first.button if b.label == "Try Sample Dataset").click().run()
        original = first.session_state["original"].copy()
        second = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
        self.assertNotIn("original", second.session_state)
        second.file_uploader[0].set_value(("other.csv", b"Value\n13\n", "text/csv")).run()
        self.assertFalse(second.exception)
        self.assertEqual(second.session_state["original"].Value.tolist(), [13])
        self.assertNotIn("analysis_results", second.session_state)
        first.sidebar.radio[0].set_value("AI Insights").run()
        self.assertFalse(first.exception)
        self.assertTrue(any("temporarily unavailable" in msg.value for msg in first.info))
        pd.testing.assert_frame_equal(first.session_state["original"], original)
        self.assertAlmostEqual(first.session_state["analysis_results"][0]["Total revenue"].iat[0, 0],
                               original.Revenue.sum())
        first.file_uploader[0].set_value(("new.csv", b"Value\n42\n", "text/csv")).run()
        self.assertFalse(first.exception)
        self.assertNotIn("analysis_results", first.session_state)
        self.assertNotIn("insights", first.session_state)
        self.assertEqual(second.session_state["original"].Value.tolist(), [13])

