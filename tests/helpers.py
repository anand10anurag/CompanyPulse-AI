from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modules import database as db
from modules.data_analyzer import analyze, detect
from modules.data_cleaner import clean_data
from modules.file_handler import read_file
from modules.report_history import create

SAMPLES = Path(__file__).resolve().parents[1] / "data/sample_data"


def fixture(file):
    raw = (SAMPLES / file).read_bytes()
    obj = read_file(file, raw)
    frame, q = clean_data(next(iter(obj["tables"].values())))
    return raw, frame, dict(text=obj["text"], mapping=detect(frame), quality=q, source=file)


def sample(file="combined.xlsx"):
    _, df, obj = fixture(file)
    return analyze(df, obj["mapping"])


class Storage(TestCase):
    def setUp(self):
        old = db.BASE
        tmp = TemporaryDirectory()
        db.BASE = Path(tmp.name).resolve()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr, db, "BASE", old)
        db.setup()

    def save(self, file="financial.csv", name=None, aid=None):
        return create(name or file, *fixture(file), aid=aid)
