import os
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from modules.report_history import history
from tests.helpers import Storage


class Dashboard(Storage):
    def test_streamlit_offline(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            path = Path(__file__).resolve().parents[1] / "app.py"
            app = AppTest.from_file(str(path), default_timeout=60).run()
            self.assertFalse(app.exception)
            self.assertEqual(len(history()), 0)

            def click(label):
                next(x for x in app.button if x.label == label).click().run()
                self.assertFalse(app.exception)

            click("Try Sample Data")
            click("Analyse File")
            self.assertEqual(len(history()), 1)
            self.assertTrue(any(k.value == "261,070,646" for k in app.metric))
            next(x for x in app.multiselect if x.label == "City").set_value(["Noida"]).run()
            self.assertTrue(any(k.value == "16.47%" for k in app.metric))
            for name in [
                "Financial Analytics",
                "HR Analytics",
                "Marketing Analytics",
                "Operations Analytics",
                "AI Insights",
                "Ask Your Data",
                "Settings",
                "Report History",
                "Home",
            ]:
                click(name)
            self.assertEqual(len(history()), 1)
            # A fresh Streamlit session finds stored data without a new upload.
            reopened = AppTest.from_file(str(path), default_timeout=60).run()
            self.assertFalse(reopened.exception)
            self.assertEqual(reopened.metric[0].value, "1")
