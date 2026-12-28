# Infosys FY26 case study

## Business question

Which segments contributed most to the latest change in revenue, and does the segment with the most revenue also have the strongest margin?

## Reproduce the review

Open Upload Data, choose My file and select the workbook in docs/case-study. Keep the default column mapping and click Analyse File. If you already imported this file from the earlier release, reopen its dashboard instead. Use Report options to generate an updated PDF.

1. Check that the app read 32 rows covering eight segments and four quarters. The sheet stores rupees in crore. It has revenue and segment profit only. It cannot support an HR, advertising or net income analysis.
2. Open Segment comparison. Rank by revenue and then margin. Financial Services generated the largest share of revenue, 27.94%. Retail had the highest margin, 30.72%. We divide total segment profit by total segment revenue so that a small quarter does not get as much weight as a large one.
3. Select Latest change. Between Q3 and Q4 total revenue rose by INR 923 crore. Communication contributed an increase of INR 234 crore. Manufacturing fell by INR 212 crore. We would need sales volume, pricing and contract timing to explain the movement.
4. Go to AI Insights and open Check totals. Set the measure to Segment profit and enter 42445, the full-year value in the audited statement. The four published quarter totals sum to 42444. The INR 1 crore difference is consistent with rounding. The underlying unrounded records are unavailable. Keep the original figures intact.
5. Open What-if, select Manufacturing and apply a one percentage point improvement in margin at unchanged revenue. The increase is INR 290.79 crore on the uploaded segment revenue. This is a sensitivity calculation. It does not predict what will happen.
6. Open Action plan, pick Revenue drivers and assign a review of order timing to a team member. Save the task. Ask Your Data can answer “Which segment has the highest margin?” and “What was Manufacturing revenue in Q4 FY26?”.
7. Generate another PDF, upload a different file and return to Report History. Reopen the first file to show that previous PDF versions, local messages and actions are still available.

## What to say in an interview

“I used a real quarterly filing to test whether my app could distinguish revenue leadership from margin leadership. I summed the quarterly rows by segment and checked the result against the annual filing. The comparison exposed a one-crore difference in reported segment profit. I kept both figures visible and separated assumptions from the calculated results. The next question for management would be whether Manufacturing's decline came from order timing or a more persistent change in demand.”

Use this after running the demonstration and confirming the numbers yourself. Do not describe an actual business saving or a live customer deployment.

## Resume wording

**CompanyPulse AI — Business analytics and decision support**

- Built a Python and Streamlit analytics app that cleans Excel, CSV and text-based PDF inputs, calculates business KPIs, and stores versioned reports and follow-up actions in SQLite.
- Analysed eight Infosys business segments across four quarters, compared weighted margins and revenue changes, and flagged a one-crore difference between the quarterly sum and annual segment profit.

Use “integrated optional Gemini summaries with evidence checks” only if you can walk through the integration. Explain which work was AI-assisted and what you personally tested.

## Data sources

The included workbook is a transcription of the quarterly columns in section 5 of the following audited results. It is not an official Infosys workbook. No annual or half-year subtotal rows were imported. The dashboard and report therefore reflect sums of individually rounded quarter figures. Segment profit is distinct from consolidated net profit.

- [Infosys Q2 and H1 FY26, section 5, page 15](https://www.infosys.com/investors/reports-filings/quarterly-results/2025-2026/q2/documents/q2-and-h1-fy26-financial-results-auditorsreports.pdf#page=15) covers the quarters ended June and September 2025.
- [Infosys Q4 and FY26, section 5, page 18](https://www.infosys.com/investors/reports-filings/quarterly-results/2025-2026/q4/documents/q4-and-12m-fy26-financial-results-auditorsreports.pdf#page=18) covers the quarters ended December 2025 and March 2026, along with the annual controls.
