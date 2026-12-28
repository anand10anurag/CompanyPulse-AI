import unittest

import pandas as pd

from modules.chatbot import local
from modules.data_analyzer import analyze, detect
from tests.helpers import sample


class Analysis(unittest.TestCase):
    def test_finance(self):
        m = sample().metrics()
        self.assertEqual(m["Revenue"], 261070646)
        self.assertEqual(m["Profit"], 62408519)
        self.assertAlmostEqual(m["Margin %"], 23.9048, 3)
        self.assertNotIn("Marketing ROI %", m)

    def test_hr(self):
        m = sample("workforce.csv").metrics()
        self.assertEqual(m["Closing headcount"], 107)
        self.assertAlmostEqual(m["Attrition %"], 1200 / 105)

    def test_no_double_counts(self):
        df = pd.DataFrame(
            dict(Month=["2025-01", "2025-02"], EmployeeID=["Aa", "Aa"], Status=["active", "active"])
        )
        m = analyze(df, detect(df)).metrics()
        self.assertEqual(m["Employees"], 1)
        self.assertEqual(m["Employee retention %"], 100)

    def test_marketing(self):
        m = sample("marketing.csv").metrics()
        self.assertAlmostEqual(m["Marketing ROI %"], 78000 / 175100 * 100)
        self.assertAlmostEqual(m["ROAS (x)"], 560000 / 175100)

    def test_ops(self):
        m = sample("operations.csv").metrics()
        self.assertAlmostEqual(m["Completion %"], 100 * 2227 / 2371)

    def test_missing(self):
        df = pd.DataFrame(dict(Sales=[34, None], Expenses=[10, 2]))
        m = analyze(df, detect(df)).metrics()
        self.assertNotIn("Profit", m)
        self.assertNotIn("Revenue", m)

    def test_zero(self):
        df = pd.DataFrame(dict(Sales=[0], Expenses=[12]))
        m = analyze(df, detect(df)).metrics()
        self.assertNotIn("Margin %", m)
        self.assertEqual(m["Profit"], -12)

    def test_local_chat(self):
        self.assertIn("261,070,646", local(sample(), dict(text=""), "What is my total revenue?"))
