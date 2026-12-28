from io import BytesIO

import openpyxl
import pandas as pd
import pymupdf

from modules import database as db
from modules.report_generator import excel_file
from modules.report_history import history
from tests.helpers import Storage


class Reports(Storage):
    def test_outputs(self):
        row = history(self.save())[0]
        with pymupdf.open(db.path(row["pdf"])) as pdf:
            text = " ".join(p.get_text() for p in pdf)
        self.assertIn(row["id"], text)
        self.assertIn("209,000", text)
        wb = openpyxl.load_workbook(db.path(row["excel"]))
        self.assertEqual(wb.active.max_row, 7)
        wb.close()

    def test_literal_cell(self):
        x = excel_file(pd.DataFrame({"Field": ["=1+1"]}))
        wb = openpyxl.load_workbook(BytesIO(x))
        self.assertEqual(wb.active["A2"].data_type, "s")
        wb.close()
