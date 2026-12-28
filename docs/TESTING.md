# Verification

The project was tested with CPython 3.12 on Linux, including Streamlit 1.69.0, pandas 3.1.2, Plotly 7.3.0 and PyMuPDF 1.26.7. The Windows launchers were reviewed, but not run on a native Windows machine. Run Test.bat locally after the first installation. The test suite uses temporary storage.

## Automated checks

The 40 tests cover CSV, Excel and text PDF upload, scanned or invalid input, data quality, no double counting on employee snapshots, weighted margins, ranking, zero denominators, mixed units, tasks, version isolation, past file import, the Infosys case and rejection of unrecognised model references or numbers. Streamlit AppTest checks page navigation and filtering.

An SDK mock checks request formation and draft handling with no external call. No API key, real model response or account-specific quota was tested. A passing test cannot guarantee that a model's business interpretation is correct.

## Browser checks

A Chromium session opened the local Streamlit server, uploaded the Infosys workbook, checked the quarterly dashboard, downloaded both exports, saved a second version, exercised the What-if control and saved an action. The local margin question returned Retail at 30.72%. After a second PDF upload and refresh, the session reopened the earlier file, task and chat. CSV and combined workbook uploads and navigation to the four domain views were also checked. A separate browser run checked the revenue match and the one-crore segment profit difference.

## Reproduce

From the extracted folder, after Run.bat has installed packages, execute this in PowerShell.

~~~powershell
.\venv\Scripts\python.exe -m unittest discover -v
~~~

To manually test online mode, use a public example, enable Gemini, review the outgoing prompt and approve one request. Inspect its evidence citations before saving a PDF. A failure leaves the local findings available.
