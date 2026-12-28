import unittest

import pandas as pd
import pymupdf

from modules.data_cleaner import clean_data
from modules.file_handler import read_file, safe_name
from tests.helpers import fixture


class Upload(unittest.TestCase):
    def test_excel(self):
        self.assertEqual(fixture("combined.xlsx")[1].shape, (48, 11))

    def test_csv(self):
        self.assertEqual(len(fixture("financial.csv")[1]), 6)

    def test_pdf(self):
        raw, df, obj = fixture("sample_report.pdf")
        self.assertIn("Noida", obj["text"])
        self.assertEqual(df.Revenue.sum(), 770000)

    def test_scanned(self):
        with pymupdf.open() as doc:
            doc.new_page()
            with self.assertRaisesRegex(ValueError, "OCR"):
                read_file("scan.pdf", doc.tobytes())

    def test_bad_input(self):
        for name, content in [
            ("run.exe", b"MZ"),
            ("bad.pdf", b"hi"),
            ("blank.csv", b""),
            ("bad.xlsx", b"bad"),
            ("bad.csv", b"a\x00"),
            ("huge.csv", b"x" * 15000001),
        ]:
            with self.assertRaises(Exception):
                read_file(name, content)
        self.assertEqual(safe_name("../../report.csv"), "report.csv")

    def test_clean(self):
        raw = pd.DataFrame(
            {
                " Cost ": [" ₹1,30,000 ", "₹1,30,000", None],
                "Rate": ["4%", "4%", None],
                "Empty": [" ", "", ""],
            }
        )
        df, quality = clean_data(raw)
        self.assertEqual(df.shape, (2, 2))
        self.assertEqual(df.Rate.iloc[0], 0.04)
        self.assertEqual(df.Cost.iloc[0], 130000)
        self.assertEqual(len(clean_data(raw, True)[0]), 1)
