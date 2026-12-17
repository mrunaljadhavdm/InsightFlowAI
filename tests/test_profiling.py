import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from profiling import column_profile, completeness_percent, duplicate_rows, numerical_profile


ROOT = Path(__file__).resolve().parents[1]


class ProfilingTests(unittest.TestCase):
    def test_coverage_and_duplicates_preserve_input(self):
        data = pd.DataFrame({"Region": ["NA", "NA", "West"], "Price": [None, None, 5]})
        original = data.copy()
        profile = column_profile(data)
        self.assertEqual(profile.loc["Region", "Unique"], 2)
        self.assertEqual(profile.loc["Price", "Missing"], 2)
        self.assertAlmostEqual(profile.loc["Price", "Missing %"], 200 / 3)
        self.assertAlmostEqual(completeness_percent(data), 400 / 6)
        self.assertEqual(duplicate_rows(data).tolist(), [2])
        numerical_profile(data, profile["Role"])
        pd.testing.assert_frame_equal(original, data)

    def test_roles(self):
        data = pd.DataFrame({
            "text": ["2026-01-01"] * 4 + ["invalid"],
            "native": pd.date_range("2026-01-01", periods=5),
            "invalid": ["2026-02-30"] * 5,
            "flag": [True] * 5,
            "blank": [None] * 5,
        })
        roles = column_profile(data)["Role"]
        self.assertEqual(roles.tolist(), [
            "Potential date", "Potential date", "Categorical", "Categorical", "Unknown"
        ])
        self.assertTrue(numerical_profile(data, roles)[0].empty)

    def test_iqr_boundaries_and_missing(self):
        data = pd.DataFrame({"x": [-4, -3, 0, 0, 1, 2, 2, 5, 6, None], "constant": 3})
        stats, flags = numerical_profile(data, column_profile(data)["Role"])
        self.assertEqual(stats.loc["x", "50%"], 1)
        self.assertEqual(stats.loc["x", "count"], 9)
        self.assertEqual(stats["Outliers"].tolist(), [2, 0])
        self.assertEqual(data.loc[flags["x"], "x"].tolist(), [-4, 6])

    def test_empty(self):
        self.assertIsNone(completeness_percent(pd.DataFrame(columns=["A"])))


class StreamlitTests(unittest.TestCase):
    def upload(self, name, content):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        app.file_uploader[0].set_value((name, content, "application/octet-stream")).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        return app

    def test_csv_quality(self):
        app = self.upload("test.csv", b"Group,Units\na,10\na,10\nb,11\nc,12\n,100\n")
        self.assertEqual([m.value for m in app.metric], ["5", "2", "90.00%", "1"])
        self.assertEqual(app.dataframe[-1].value.iloc[0, 0], 100)
        self.assertEqual(app.dataframe[-1].value.index.tolist(), [5])

    def test_switch_worksheet(self):
        app = self.upload("sales.xlsx", (ROOT / "samples/sales.xlsx").read_bytes())
        self.assertEqual(app.metric[0].value, "3")
        app.selectbox[0].select("Inventory").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "2")
        self.assertEqual(app.dataframe[-1].value.index.tolist(), ["Stock"])

    def test_headers_only(self):
        app = self.upload("empty.csv", b"A,B\n")
        self.assertEqual(app.metric[0].value, "0")
        self.assertTrue(app.info)
