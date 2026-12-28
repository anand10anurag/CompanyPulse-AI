"""Tests use invented local data and a mock SDK. No API calls or secrets."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd
import pymupdf

from import_history import copy_history
from modules import database as db
from modules.ai_insights import evidence, gemini, validate
from modules.chatbot import local
from modules.data_analyzer import analyze, detect
from modules.data_cleaner import clean_data
from modules.decisions import breakdown, reconcile, scenario, summary
from modules.report_generator import report
from modules.report_history import delete, history, update
from setup_ai import configure
from tests.helpers import Storage, sample


def quarter():
    raw = pd.DataFrame(
        {
            "Quarter": ["Q4 FY26", "Q4 FY26", "Q1 FY26", "Q1 FY26", "Q3 FY26", "Q3 FY26"],
            "Date": ["2026-03-31"] * 2 + ["2025-06-30"] * 2 + ["2025-12-31"] * 2,
            "Unit": ["INR crore"] * 6,
            "Profit basis": ["Segment profit"] * 6,
            "Segment": ["Alpha", "Beta"] * 3,
            "Revenue": [220, 80, 100, 100, 170, 90],
            "Profit": [44, 8, 50, 10, 17, 9],
        }
    )
    df, q = clean_data(raw)
    a = analyze(df, detect(df))
    return a, dict(source="Quarterly business", quality=q, text="", mapping=a.m)


class Findings(Storage):
    def test_quarter(self):
        a, obj = quarter()
        self.assertEqual(a.grain, "Quarter")
        self.assertEqual(a.metrics()["Revenue growth %"], 50)
        self.assertIn("Q1 FY26 to Q4 FY26", summary(a, obj))
        self.assertIn("INR crore", summary(a, obj))
        self.assertIn("Segment profit", summary(a, obj))

    def test_old_mapping(self):
        a, obj = quarter()
        b = analyze(
            a.df, {"Date": "Date", "Profit": "Profit", "Revenue": "Revenue", "Segment": "Segment"}
        )
        self.assertEqual(a.findings, b.findings)
        self.assertEqual(b.basis, "Segment profit")

    def test_quarter_without_date(self):
        a, _ = quarter()
        df = a.df.drop(columns="Date")
        b = analyze(df, detect(df))
        self.assertEqual(b.metrics()["Revenue growth %"], 50)

    def test_mixed_units(self):
        a, _ = quarter()
        df = a.df.copy()
        df.loc[0, "Unit"] = "USD"
        r = analyze(df, detect(df))
        self.assertNotIn("Revenue", r.metrics())
        self.assertNotIn("Profit", r.metrics())
        self.assertTrue(any("Mixed" in n for n in r.notes))

    def test_zero_denominator(self):
        df = pd.DataFrame({"Revenue": [0, 1], "Profit": [12, 0], "Segment": ["First", "Second"]})
        g = breakdown(analyze(df, detect(df)))
        self.assertTrue(pd.isna(g.loc["First", "Margin %"]))
        self.assertEqual(g.loc["Second", "Margin %"], 0)

    def test_weighted_and_drivers(self):
        a, _ = quarter()
        g = breakdown(a)
        self.assertAlmostEqual(g.loc["Alpha", "Margin %"], 111 / 490 * 100)
        self.assertEqual(g.loc["Beta", "Latest change"], -10)
        self.assertEqual(g.loc["Alpha", "Latest change"], 50)
        self.assertAlmostEqual(g["Share %"].sum(), 100)

    def test_sensitivity(self):
        a, _ = quarter()
        before = a.metrics().copy()
        self.assertAlmostEqual(scenario(a, 1, "Alpha")[0], 4.9)
        self.assertAlmostEqual(scenario(a, -1)[2], before["Margin %"] - 1)
        self.assertEqual(a.metrics(), before)

    def test_reconcile(self):
        self.assertEqual(reconcile(1.1 + 2.2, 3.3), 0)
        self.assertEqual(reconcile(80, 81), -1)

    def test_local_margin_not_march(self):
        a, obj = quarter()
        self.assertIn("Alpha", local(a, obj, "Which segment has the highest margin?").splitlines()[1])
        self.assertIn("Beta", local(a, obj, "Sabse kam margin kis segment ka hai?").splitlines()[1])
        self.assertIn("220 INR crore", local(a, obj, "Alpha revenue in Q4 FY26"))
        self.assertIn("unavailable", local(a, obj, "What was net profit?"))
        self.assertIn("cannot establish", local(a, obj, "Why did profit decrease?"))

    def test_quarter_pdf(self):
        a, obj = quarter()
        raw = report("demo.xlsx", "test-id", 1, db.now(), obj, a, {})
        with pymupdf.open(stream=raw, filetype="pdf") as pdf:
            text = " ".join(pg.get_text() for pg in pdf)
        for label in (
            "Revenue by quarter",
            "Q1 FY26",
            "Q4 FY26",
            "Segment profit",
            "INR crore",
            "Beta",
            "Margin gap",
        ):
            self.assertIn(label, text)
        self.assertNotIn("by month", text)

    def test_other_domains(self):
        for file, part in [
            ("workforce.csv", "Staffing changes"),
            ("marketing.csv", "Acquisition performance"),
            ("operations.csv", "Order fulfilment"),
        ]:
            self.assertIn(part, [x["title"] for x in sample(file).findings])

    def test_invented_number(self):
        for s in ["Revenue 209 [E1]", "Revenue 20 [E9]", "Revenue 20"]:
            with self.assertRaises(ValueError):
                validate(s, "[E1] Revenue 20")

    def test_model_offline_mock(self):
        a, obj = quarter()
        facts = evidence(a, obj)
        self.assertIn("Q1 FY26", facts)
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "FAKE_TEST_VALUE"}),
            patch("google.genai.Client") as fake,
        ):
            call = fake.return_value.__enter__.return_value.interactions.create
            call.return_value.output_text = "Revenue totalled 760 INR crore [E1]."
            self.assertIn("760", gemini("Summarise", facts))
            self.assertFalse(call.call_args.kwargs["store"])
            self.assertNotIn("FAKE_TEST_VALUE", call.call_args.kwargs["input"])

    def test_task_state(self):
        a = self.save()
        b = self.save()
        for state in ["Planned", "Done"]:
            db.save_task(a, "Check pricing", "Manager", "2027-01-30", state, "Read the invoice.")
        self.assertEqual(len(db.tasks(a)), 1)
        self.assertEqual(db.tasks(a)[0]["status"], "Done")
        self.assertFalse(db.tasks(b))
        delete(history(a)[0]["id"])
        self.assertFalse(db.tasks(a))

    def test_migrate(self):
        aid = self.save()
        db.respond(aid, "Revenue?", "2404000", "Local")
        before = db.path(history(aid)[0]["pdf"]).read_bytes()
        with TemporaryDirectory() as dest:
            # Simulate the v1 schema.
            with db.session() as conn:
                conn.execute("DROP TABLE work_items")
            self.assertEqual(copy_history(db.BASE, dest), 1)
            with self.assertRaises(ValueError):
                copy_history(db.BASE, dest)
            with patch.object(db, "BASE", Path(dest)):
                db.setup()
                self.assertEqual(len(db.messages(aid)), 1)
                self.assertEqual(update(aid), 2)
                self.assertEqual(db.path(history(aid)[1]["pdf"]).read_bytes(), before)
            self.assertEqual(len(history(aid)), 1)

    def test_keys(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / ".env").write_text("EXTRA_SETTING=1\n")
            configure("test_string_for_unittest", folder)
            self.assertIn("EXTRA_SETTING=1", (folder / ".env").read_text())
            with self.assertRaises(ValueError):
                configure("abc\nX=1", folder)

    def test_reported_comparison(self):
        a, obj = quarter()
        self.assertIn("can't verify", local(a, obj, "Revenue in Q4 FY23"))
        self.assertIn("17.33%", local(a, obj, "Compare margin by quarter"))

    def test_demo_case(self):
        from tests.helpers import fixture

        _, df, obj = fixture(
            Path(__file__).resolve().parents[1] / "docs/case-study/Infosys_FY26_Segments.xlsx"
        )
        a = analyze(df, obj["mapping"])
        self.assertEqual(a.metrics()["Revenue"], 178650)
        self.assertEqual(a.metrics()["Profit"], 42444)
        self.assertAlmostEqual(a.metrics()["Margin %"], 23.75819, 4)
        self.assertAlmostEqual(a.metrics()["Revenue growth %"], 9.75189, 4)
        self.assertEqual(breakdown(a)["Margin %"].idxmax(), "Retail")
        self.assertEqual(breakdown(a)["Latest change"].idxmin(), "Manufacturing")
        self.assertEqual(reconcile(a.metrics()["Profit"], 42445), -1)

    def test_review_pdf(self):
        aid = self.save()
        db.save_insight(aid, "Gemini", "Sample review [E1].")
        self.assertEqual(update(aid, include=True), 2)
        with pymupdf.open(db.path(history(aid)[0]["pdf"])) as pdf:
            self.assertIn("Sample review [E1]", "".join(p.get_text() for p in pdf))
