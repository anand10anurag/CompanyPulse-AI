-- Read-only queries for SQLite. Open database/companypulse.db after running the app.
-- One row per file. Counting versions separately prevents duplicate totals.
SELECT u.name, a.id, a.nrows, a.category, a.created,
       (SELECT COUNT(*) FROM generated_reports r WHERE r.analysis_id=a.id) AS saved_versions
FROM analyses a JOIN uploads u ON u.id=a.upload_id
ORDER BY a.created DESC;

-- Financial measures in the original source unit of each upload.
SELECT a.id, u.name,
       MAX(CASE WHEN m.label='Revenue' THEN m.value END) AS revenue,
       MAX(CASE WHEN m.label='Profit' THEN m.value END) AS profit_in_file,
       ROUND(MAX(CASE WHEN m.label='Margin %' THEN m.value END),2) AS margin_percent
FROM uploads u JOIN analyses a ON u.id=a.upload_id
JOIN business_metrics m ON a.id=m.analysis_id
WHERE m.area='Financial'
GROUP BY a.id,u.name ORDER BY a.created DESC;

-- Outstanding actions across all analysed files.
SELECT u.name, w.title, w.owner, w.due, w.status
FROM work_items w JOIN analyses a ON w.analysis_id=a.id
JOIN uploads u ON a.upload_id=u.id
WHERE w.status<>'Done' ORDER BY w.due;
