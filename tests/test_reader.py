import unittest
from io import BytesIO
from pathlib import Path

import pandas as pd

from reader import read_dataset


SAMPLES = Path(__file__).resolve().parents[1] / "samples"


class ReaderTests(unittest.TestCase):
    def test_csv_matches_excel(self):
        with open(SAMPLES / "sales.csv", "rb") as csv:
            sales = read_dataset(csv, None)
        with open(SAMPLES / "sales.xlsx", "rb") as excel:
            sheet = read_dataset(excel, lambda names: names[0])

        pd.testing.assert_frame_equal(sales, sheet)
        self.assertEqual(sales.shape, (3, 3))
        self.assertEqual(sales.iloc[2]["Revenue"], 75.25)
        self.assertTrue(pd.api.types.is_integer_dtype(sales["Units"]))

    def test_second_sheet(self):
        with open(SAMPLES / "sales.xlsx", "rb") as excel:
            stock = read_dataset(excel, lambda names: names[1])
        self.assertEqual(stock.shape, (2, 2))
        self.assertEqual(stock["Product"].tolist(), ["Pen", "Book"])

    def test_preserve_duplicates_and_na_label(self):
        upload = BytesIO(b"Region,Price\nNA,\nNA,\n")
        upload.name = "sales.CSV"
        data = read_dataset(upload, None)
        self.assertEqual(data["Region"].tolist(), ["NA", "NA"])
        self.assertTrue(data["Price"].isna().all())

    def test_invalid_files(self):
        for name in ["empty.csv", "broken.xlsx", "broken.xls", "notes.txt"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                upload = BytesIO(b"" if name == "empty.csv" else b"invalid")
                upload.name = name
                read_dataset(upload, None)
