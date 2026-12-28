from unittest.mock import patch

from modules import database as db
from modules.report_history import delete, history, update
from tests.helpers import Storage


class Persistence(Storage):
    def test_duplicate_names_and_chats(self):
        a = self.save()
        b = self.save("operations.csv", "financial.csv")
        self.assertNotEqual(a, b)
        db.respond(a, "Test", "OK", "Local")
        db.setup()
        self.assertEqual(len(history()), 2)
        self.assertEqual(len(db.messages(a)), 1)
        self.assertEqual(db.messages(b), [])
        self.assertNotEqual(db.load(a)[2].shape, db.load(b)[2].shape)

    def test_versions(self):
        a = self.save()
        b = self.save("sample_report.pdf")
        self.assertEqual(update(a), 2)
        delete(history(a)[0]["id"])
        self.assertEqual(update(a), 3)
        for row in history(a):
            delete(row["id"])
        self.assertIsNone(db.load(a))
        self.assertTrue(db.path(history(b)[0]["pdf"]).exists())

    def test_idempotency(self):
        a = self.save()
        self.save(aid=a)
        self.assertEqual(len(history()), 1)

    def test_failed_export(self):
        with patch("modules.report_history.excel_file", side_effect=ValueError):
            with self.assertRaises(ValueError):
                self.save()
        self.assertFalse(history())
        self.assertFalse(list(db.path("data/uploads").iterdir()))
