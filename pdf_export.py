import calendar
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def export_monthly_pdf(
    output_path: str,
    app_title: str,
    year: int,
    month: int,
    bereich_filter: str,
    rows: List[Dict[str, Any]],
) -> None:
    days_in_month = calendar.monthrange(year, month)[1]
    doc = SimpleDocTemplate(
        output_path,
        pagesize=landscape(A4),
        leftMargin=8 * mm,
        rightMargin=8 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
    )
    styles = getSampleStyleSheet()
    elements = []

    title = Paragraph(
        f"<b>{app_title} – Monatsübersicht {month:02d}/{year} (Bereich: {bereich_filter})</b>",
        styles["Heading2"],
    )
    elements.append(title)
    elements.append(Spacer(1, 4 * mm))

    header = ["PNr", "Name, Vorname", "Bereich"] + [f"{d:02d}" for d in range(1, days_in_month + 1)] + ["Gesamt"]
    table_data = [header]

    yellow_cells = []
    for r_idx, r in enumerate(rows, start=1):
        line = [
            r["pos_nr"],
            f"{r['nachname']}, {r['vorname']}",
            r["bereich"],
        ]
        for d in range(1, days_in_month + 1):
            val = r["days"].get(d, "")
            line.append(val)
            if r["day_modified"].get(d, False):
                yellow_cells.append((2 + d, r_idx))
        line.append(r["total_hours_str"])
        table_data.append(line)

    col_widths = [14 * mm, 40 * mm, 16 * mm] + [6.1 * mm] * days_in_month + [16 * mm]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)

    style_cmds = [
        ("FONTSIZE", (0, 0), (-1, -1), 6.5),
        ("FONTSIZE", (0, 0), (-1, 0), 7),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF7")),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    for col_i, row_i in yellow_cells:
        style_cmds.append(("BACKGROUND", (col_i, row_i), (col_i, row_i), colors.HexColor("#FEF08A")))

    tbl.setStyle(TableStyle(style_cmds))
    elements.append(tbl)
    doc.build(elements)
