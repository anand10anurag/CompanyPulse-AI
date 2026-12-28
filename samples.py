"""Recreate the small fictional input fixtures for local practice."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Table, TableStyle

root = Path(__file__).resolve().parent / "data" / "sample_data"


def save(name, body):
    (root / name).write_text(body.strip() + "\n", encoding="utf8")


save(
    "financial.csv",
    """Month,City,Category,Revenue,Expenses,COGS
2025-01,Noida,Membership,420000,390000,210000
2025-01,Pune,Workshops,350000,302000,195000
2025-02,Noida,Membership,385000,408000,225000
2025-02,Pune,Workshops,360000,342000,225000
2025-03,Noida,Membership,458000,405000,230000
2025-03,Pune,Workshops,431000,348000,190000""",
)
save(
    "workforce.csv",
    """Month,Department,Opening,Hires,Exits,Applicants,Present days,Working days,Payroll
2025-01,Support,68,4,2,118,1430,1518,2752000
2025-01,Product,35,3,0,90,770,803,2485000
2025-02,Support,70,1,6,80,1270,1350,2660000
2025-02,Product,38,1,2,73,735,750,2561000
2025-03,Support,65,3,1,104,1410,1452,2670000
2025-03,Product,37,4,1,120,822,847,2660000""",
)
save(
    "marketing.csv",
    """Date,Campaign,Channel,Segment,Clicks,Conversions,Ad Spend,Attributed Revenue,Ad contribution,New customers,Acquisition costs
2025-03-01,Spring,Email,Students,4100,128,21000,140000,58000,65,24600
2025-03-01,Spring,Search,Professionals,3800,81,65000,112000,52100,40,73100
2025-04-01,Summer,Email,Students,5400,150,28000,167000,79000,81,33100
2025-04-01,Summer,Search,Professionals,3900,94,61100,141000,64000,38,68000""",
)
save(
    "operations.csv",
    """Month,Region,Product,Orders,Completed,Delivered,On time,Processing hours,Capacity,Used capacity,Units,Labor hours,Operating costs
2025-01,North,Kits,520,501,489,462,3.4,1140,1050,1330,962,224500
2025-01,West,Passes,650,626,600,541,3.6,1400,1211,1720,1104,280400
2025-02,North,Kits,571,520,510,473,4.1,1220,1198,1500,1108,247600
2025-02,West,Passes,630,580,561,490,5.2,1500,1370,1530,1280,315000""",
)
p = Canvas(str(root / "sample_report.pdf"))
p.setTitle("Quarterly operations | Fictional data")
p.setFillColor(colors.HexColor("#123453"))
p.setFont("Helvetica-Bold", 20)
p.drawString(50, 753, "Quarterly operations")
p.setFont("Helvetica", 11)
p.drawString(50, 720, "Fictional company, Q1 2025. Amounts in INR.")
p.drawString(50, 696, "The Noida team scheduled an April review of venue fees and staffing.")
t = Table(
    [["City", "Revenue", "Expenses"], ["Noida", "420000", "390000"], ["Pune", "350000", "302000"]],
    colWidths=[160] * 3,
    rowHeights=[30] * 3,
)
t.setStyle(
    TableStyle(
        [
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )
)
t.wrapOn(p, 500, 200)
t.drawOn(p, 50, 561)
p.save()
