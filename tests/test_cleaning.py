import csv
import unittest
from io import BytesIO, StringIO
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from cleaning import csv_bytes, excel_bytes, finish, prepare, standard_names
from profiling import column_profile, numerical_profile
from reader import read_dataset


ROOT = Path(__file__).resolve().parents[1]


class CleaningTests(unittest.TestCase):
    def setUp(self):
        self.data = pd.DataFrame({"x": [1, 1, 4, 10, np.nan], "s": [" a ", " a ", "b", None, "c"]})
        self.roles = column_profile(self.data)["Role"]

    def test_treatments(self):
        before = self.data.copy()
        for method, expected in [("Mean", 4), ("Median", 2.5), ("Mode", 1), ("Custom", 8)]:
            with self.subTest(method=method):
                rule = {"missing": method, "custom": "8"}
                result, _, _ = prepare(self.data, self.roles, {"x": rule})
                self.assertEqual(result.x.iloc[-1], expected)
        result, _, _ = prepare(self.data, self.roles, {"s": {"missing": "Remove rows", "trim": True}})
        self.assertEqual(result.s.tolist(), ["a", "a", "b", "c"])
        pd.testing.assert_frame_equal(self.data, before)

    def test_unavailable_fill(self):
        data = pd.DataFrame({"x": [None, None], "s": ["a", None]})
        with self.assertRaises(ValueError):
            prepare(data, self.roles, {"x": {"missing": "Mode"}})
        with self.assertRaises(ValueError):
            prepare(self.data, self.roles, {"s": {"missing": "Mean"}})

    def test_duplicate_approval(self):
        staged, _, history = prepare(self.data, self.roles, {})
        pd.testing.assert_frame_equal(finish(staged, history)[0], self.data)
        cleaned, log = finish(staged, history, True)
        self.assertEqual(len(cleaned), 4)
        self.assertEqual(len(staged), 5)
        self.assertTrue(log)

    def test_clean_data_unchanged(self):
        data = pd.DataFrame({"amount": [10, 20], "city": ["Pune", "Delhi"]})
        staged, _, log = prepare(data, column_profile(data)["Role"], {})
        pd.testing.assert_frame_equal(finish(staged, log)[0], data)
        self.assertEqual(log, [])

    def test_types(self):
        data = pd.DataFrame({"x": ["1", "2"], "s": ["2026-03-01", None]})
        result, roles, _ = prepare(data, self.roles, {"x": {"type": "Number"}, "s": {"type": "Date"}})
        self.assertEqual(result.x.tolist(), [1, 2])
        self.assertEqual(result.s.iloc[0], pd.Timestamp("2026-03-01"))
        self.assertEqual(roles.s, "Potential date")
        with self.assertRaises(ValueError):
            prepare(self.data, self.roles, {"s": {"type": "Number"}})

    def test_names(self):
        self.assertEqual(standard_names([" Total $ Sales "]).tolist(), ["total_sales"])
        for names in [["A-B", "a b"], ["!"]]:
            with self.assertRaises(ValueError):
                standard_names(names)

    def test_identifier_protection(self):
        upload = BytesIO(b"Order ID,customer_id,ProductID,Cost\n001,002,003,4\n")
        upload.name = "id.csv"
        data = read_dataset(upload, None)
        roles = column_profile(data)["Role"]
        self.assertEqual(roles.tolist(), ["Identifier"] * 3 + ["Numerical"])
        self.assertEqual(data.iloc[0, :3].tolist(), ["001", "002", "003"])
        self.assertEqual(numerical_profile(data, roles)[0].index.tolist(), ["Cost"])
        for rule in [{"trim": True}, {"type": "Number"}, {"missing": "Median"}]:
            with self.assertRaises(ValueError):
                prepare(data, roles, {"Order ID": rule})
        roles["Cost"] = "Identifier"
        self.assertTrue(numerical_profile(data, roles)[0].empty)

    def test_exports(self):
        values = ["=1+1", " @test", "\t+1", "-3", "\r=2", "+2", '\ufeff=1', 'a","=1\nx']
        data = pd.DataFrame({"=header": values, "number": -2})
        rows = list(csv.reader(StringIO(csv_bytes(data).decode("utf-8-sig"), newline="")))
        self.assertEqual(rows[0][0], "'=header")
        self.assertEqual([r[0] for r in rows[1:-1]], ["'" + v for v in values[:-1]])
        self.assertEqual(rows[-1], [values[-1], "-2"])
        sheet = load_workbook(BytesIO(excel_bytes(data)), data_only=False).active
        self.assertTrue(all(c.data_type == "s" for c in sheet["A"]))
        # XML readers can normalize carriage returns to line feeds.
        self.assertEqual([c.value.replace("\r", "\n") for c in sheet["A"]],
                         ["=header"] + [v.replace("\r", "\n") for v in values])
        self.assertEqual(sheet["B2"].value, -2)
        self.assertEqual(data.iloc[0, 0], "=1+1")


class CleaningAppTests(unittest.TestCase):
    def upload(self, content):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        app.file_uploader[0].set_value(("test.csv", content, "text/csv")).run()
        self.assertFalse(app.exception)
        return app

    def test_apply_and_reset(self):
        app = self.upload(b"Order ID,Cost\n001,1\n001,1\n002,\n003,4\n")
        self.assertFalse(app.get("download_button"))
        app.multiselect[1].select("Cost").run()
        app.selectbox[-1].select("Mean").run()
        app.checkbox[-1].check().run()
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        result = app.session_state["applied"][2]
        self.assertEqual(result.Cost.tolist(), [1, 2, 4])
        self.assertEqual(len(app.get("download_button")), 2)
        self.assertEqual(len(app.dataframe[0].value), 4)
        app.selectbox[-1].select("Median").run()
        self.assertFalse(app.checkbox[-1].value)
        self.assertFalse(app.get("download_button"))
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertNotIn("applied", app.session_state)
        self.assertEqual(app.session_state["history"], [])
        self.assertEqual(app.multiselect[1].value, [])
        self.assertEqual(app.metric[0].value, "4")

    def test_changed_upload(self):
        app = self.upload(b"a,b\n1,2\n")
        app.button[-1].click().run()
        self.assertIn("applied", app.session_state)
        app.file_uploader[0].set_value(("test.csv", b"a,b\n2,3\n", "text/csv")).run()
        self.assertNotIn("applied", app.session_state)

    def test_remove_all_rows(self):
        app = self.upload(b"Name,Cost\nA,\nB,\n")
        app.multiselect[1].select("Cost").run()
        app.selectbox[-1].select("Remove rows").run()
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.session_state["applied"][2].empty)
        self.assertEqual(len(app.get("download_button")), 2)

    def test_worksheet_reset(self):
        book = BytesIO()
        with pd.ExcelWriter(book, engine="openpyxl") as writer:
            for name in ("East", "West"):
                pd.DataFrame({"Order ID": ["001"], "Area": [name]}).to_excel(
                    writer, sheet_name=name, index=False
                )
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        app.file_uploader[0].set_value(("orders.xlsx", book.getvalue(), "application/octet-stream")).run()
        app.button[-1].click().run()
        self.assertEqual(app.session_state["applied"][2].iloc[0, 0], "001")
        app.selectbox[0].select("West").run()
        self.assertFalse(app.exception)
        self.assertNotIn("applied", app.session_state)
        self.assertEqual(app.dataframe[0].value.iloc[0, 1], "West")

    def test_new_duplicate_after_trim(self):
        app = self.upload(b"Region,Cost\nWest ,1\nWest,1\n")
        app.multiselect[1].select("Region").run()
        app.checkbox[1].check().run()
        self.assertFalse(app.checkbox[-1].value)
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.session_state["applied"][2]), 2)
        app.checkbox[-1].check().run()
        app.button[-1].click().run()
        self.assertEqual(len(app.session_state["applied"][2]), 1)
        self.assertEqual(len(app.session_state["history"]), 2)

    def test_role_override(self):
        app = self.upload(b"Code,Cost\n123,4\n")
        app.multiselect[0].select("Code").run()
        app.selectbox[0].select("Identifier").run()
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[-1].value.index.tolist(), ["Cost"])
