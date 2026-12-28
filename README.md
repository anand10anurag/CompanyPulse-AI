# CompanyPulse AI

CompanyPulse AI is a local business analytics app that turns CSV files, Excel workbooks and text-based PDFs into saved analyses. Explore KPIs, ask questions about a file and export a PDF for review. Each analysis keeps its own chat history and report versions.

**Python · Streamlit · pandas · Plotly · SQLite · Optional Google Gemini**

![CompanyPulse AI business dashboard](docs/dashboard.png)

## Case study | Infosys FY26

**Did the segment with the most revenue also have the highest profit margin?**

Financial Services contributed **27.94% of revenue**, the largest share. Retail led on **segment margin at 30.72%**. A manager evaluating where to grow would want to compare both measures before choosing a segment.

The [included workbook](docs/case-study/Infosys_FY26_Segments.xlsx) covers eight segments over four quarters. The figures below come from its 32 rows.

| Measure | Result |
| --- | ---: |
| Revenue | ₹178,650 crore |
| Segment profit | ₹42,444 crore |
| Segment margin | 23.76% |
| Revenue change from Q3 to Q4 | +₹923 crore |

The app calculates the overall margin by dividing total segment profit by total revenue. The quarterly figures sum to ₹1 crore less than the published annual segment profit. **Check totals** makes the difference visible so the analyst can investigate rounding or source discrepancies.

[Reproduce the analysis and review sources](docs/DEMO.md) · [View the sample report](docs/case-study/Infosys_FY26_Review.pdf)

## What you can analyse

| Dashboard | Business question | Example inputs |
| --- | --- | --- |
| Finance | Which segments account for the latest revenue change? | Quarter, segment, revenue, profit |
| HR | How are hires distributed across job levels? | Category, hires |
| Marketing | Which channel generates the most attributed revenue per unit of ad spend? | Channel, ad spend, ad revenue |
| Operations | When was the gap between production and deliveries largest? | Quarter, units produced, delivered |

The app shows KPIs supported by the mapped columns. If a heading is misspelled or unfamiliar, assign its meaning manually during upload. A file with production and delivery counts alone cannot establish financial profit.

## Run locally on Windows

Install 64-bit Python 3.12 with the Windows Python launcher. Download or clone the repository, then open the folder containing `app.py` in PowerShell.

```powershell
py --version
.\Run.bat
```

The first launch creates a virtual environment and installs [the dependencies](requirements.txt). Keep the terminal open and visit [127.0.0.1:8501](http://127.0.0.1:8501). Press **Ctrl+C** to stop the server. Local analysis works without an API key.

<details>
<summary>Manual setup in VS Code or PowerShell</summary>

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

These commands use the virtual environment directly. If port 8501 is occupied, change the port to 8502 and open the corresponding browser address.

</details>

## Try your first analysis

1. Open **Upload Data** and select **My file**. Choose the Infosys workbook linked above, or use **Sample files** to explore fictional datasets.
2. Check the cleaned preview, column mapping and monetary unit. Select **Analyse File**.
3. In **Business Dashboard**, compare segments by revenue and margin. Dashboard filters affect the charts and KPIs on that screen. Reports and chat use the saved selection.
4. Open **AI Insights → What-if**. Increase Manufacturing margin by one percentage point while holding revenue fixed. The estimated increase in segment profit is ₹290.79 crore. This scenario leaves the source data unchanged.
5. In **Ask Your Data**, try “Which segment has the highest margin?” Use **Action plan** to record a follow-up, owner and due date.
6. Generate an updated PDF and open **Report History** to download it or revisit an earlier version.

[What-if preview](docs/scenario.png) · [Chat preview](docs/chat.png) · [Report history](docs/history.png)

## Optional Gemini setup

1. Stop the app. Create a key in [Google AI Studio](https://aistudio.google.com/apikey).
2. Run `Setup-AI.bat` and paste the key at the hidden prompt. Restart `Run.bat` and select a model available to your account in **Settings**.
3. Open **AI Insights** or **Ask Your Data**. Review the outgoing prompt, evidence and any included conversation context before approving a request. Usage charges and quotas may apply.

Python calculates the metrics locally. Gemini can draft explanations in English or Hinglish using numbered evidence references. The app checks reference IDs and numbers, but a reviewer still needs to verify each interpretation. For example, a quarterly delivery gap alone cannot establish a delay.

## How it works

| Component | Responsibility |
| --- | --- |
| `app.py` and `views/` | Streamlit navigation, upload workflow and dashboard screens |
| `modules/file_handler.py` and `modules/data_cleaner.py` | Read files, clean tabular data and report quality issues |
| `modules/data_analyzer.py` and domain modules | Map fields, calculate KPIs and compare groups |
| `modules/ai_insights.py` and `modules/chatbot.py` | Prepare evidence, answer questions and handle optional AI requests |
| `modules/database.py` and `modules/report_history.py` | Store analysis records, conversations and report versions |
| `modules/report_generator.py` | Generate PDF reports and cleaned Excel exports |

## Testing

After setup, run the test suite from the project folder.

```powershell
.\venv\Scripts\python.exe -m unittest discover -v
```

You can also run `Test.bat`. See the [testing guide](docs/TESTING.md) for coverage and the [SQL examples](docs/analytics.sql) for read-only queries.

## Data handling and limits

- This is a single-user local app. SQLite records, uploads, exports and the API key in `.env` are stored without encryption. Keep them in a private folder and out of Git.
- Uploads are limited to 15 MB. Use CSV, XLSX or PDFs with selectable text. Scanned documents require OCR before upload. Structured spreadsheets work best for KPI comparisons.
- Choosing a monetary unit labels the figures without converting currency. Keep currencies and scales consistent within each analysis.
- Stop the app before backing up `database/`, `data/` and `reports/` together. To migrate an older workspace, run `Import-History.bat` in a fresh copy before saving settings or analysing files.
- Deleting the last PDF version also removes its analysis, associated upload, chat and exports from the workspace. Keep separate copies of reports you need to retain.
