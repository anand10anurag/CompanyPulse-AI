"""Store an optional Gemini key in a local, git-ignored text file."""

import re
import sys
from getpass import getpass
from pathlib import Path


def configure(key, folder):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{15,255}", key):
        raise ValueError("Unexpected key format. Paste only the key, with no quotes.")
    path = folder / ".env"
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    lines = [s for s in text.splitlines() if not re.match(r"^\s*(?:export\s+)?GEMINI_API_KEY\s*=", s)]
    lines.append("GEMINI_API_KEY=" + key)
    with path.open("w", encoding="utf8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    print("Optional Gemini setup. Only for a private local folder.")
    print("Create a key at https://aistudio.google.com/apikey . This stores it as plain text in .env.")
    print("Your key will not appear while typing. Press Enter with no input to cancel.")
    if not sys.stdin.isatty():
        sys.exit("Run Setup-AI.bat from your desktop.")
    try:
        secret = getpass("Paste key: ").strip()
        if secret:
            configure(secret, Path(__file__).resolve().parent)
            print("Saved. Restart Run.bat and open AI Insights > Gemini. No API call was made.")
    except (ValueError, OSError) as exc:
        print("Setup failed.", exc)
