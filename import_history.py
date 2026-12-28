"""Copy a trusted earlier CompanyPulse workspace into an empty new installation."""

import shutil
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
DB = "database/companypulse.db"


def read_only(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)


def copy_history(source, destination=ROOT):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError("Choose a separate older CompanyPulse folder.")
    if not (source / DB).is_file():
        raise ValueError(
            "That folder has no CompanyPulse database. Select the folder containing the old app.py."
        )
    target = destination / DB
    if target.exists():
        existing = read_only(target)
        try:
            if any(
                existing.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("uploads", "analyses", "generated_reports", "settings")
            ):
                raise ValueError(
                    "The new folder already has data or settings. Extract a fresh copy first."
                )
        finally:
            existing.close()
    with TemporaryDirectory(dir=destination) as tmp:
        staging = Path(tmp)
        snapshot = staging / "snapshot.db"
        src = read_only(source / DB)
        dest = sqlite3.connect(snapshot)
        try:
            src.backup(dest)
            if (
                dest.execute("PRAGMA quick_check").fetchone()[0] != "ok"
                or dest.execute("PRAGMA foreign_key_check").fetchall()
            ):
                raise ValueError("Inconsistent source database. Keep the original and check its backup.")
            paths = []
            for sql, folder in [
                ("SELECT original FROM uploads", "data/uploads"),
                ("SELECT processed FROM analyses", "data/processed"),
                ("SELECT excel FROM analyses", "reports/excel"),
                ("SELECT pdf FROM generated_reports", "reports/pdf"),
            ]:
                for (rel,) in dest.execute(sql):
                    if not rel:
                        continue
                    path = Path(rel)
                    if (
                        path.is_absolute()
                        or path.parent != Path(folder)
                        or not (source / path).resolve().is_relative_to(source)
                        or not (destination / path).resolve().is_relative_to(destination)
                    ):
                        raise ValueError("Unexpected file path in the old database.")
                    if (destination / path).exists():
                        raise ValueError("A destination file already exists. Choose a fresh copy.")
                    if not (source / path).is_file():
                        raise ValueError(
                            f"A required file is missing: {path}. Restore your old folder first."
                        )
                    paths.append(path)
            count = dest.execute("SELECT COUNT(*) FROM generated_reports").fetchone()[0]
            if not count:
                raise ValueError("No saved reports were found in the selected folder.")
        finally:
            dest.close()
            src.close()
        written = []
        try:
            for path in paths:
                (destination / path).parent.mkdir(parents=True, exist_ok=True)
                with (source / path).open("rb") as f, (destination / path).open("xb") as out:
                    written.append(destination / path)
                    shutil.copyfileobj(f, out)
            target.parent.mkdir(parents=True, exist_ok=True)
            snapshot.replace(target)
        except Exception:
            for file in written:
                file.unlink(missing_ok=True)
            raise
    return count


def choose():
    try:
        import tkinter as tk
        from tkinter.filedialog import askdirectory

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        value = askdirectory(title="Select your OLD CompanyPulse folder containing app.py", parent=root)
        root.destroy()
        return value
    except Exception:
        return input("Paste the OLD project folder path here: ").strip().strip('"')


if __name__ == "__main__":
    print("Stop both apps first. Choose your trusted OLD project folder. Its files will stay in place.")
    folder = choose()
    if folder:
        try:
            print("Copied", copy_history(folder), "reports. Start Run.bat and open Report History.")
        except Exception as exc:
            print("No import completed.", exc)
    else:
        print("Cancelled.")
