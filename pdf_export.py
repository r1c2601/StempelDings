import calendar
import os
import subprocess
from datetime import datetime
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from database import count_workdays_in_month, format_hours_signed, format_minutes_as_hours

WEEKDAYS_DE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]

def _build_pdf_header_block(title_html: str, style, logo_path: str, total_width_mm: float):
    title_p = Paragraph(title_html, style)
    if logo_path and os.path.exists(logo_path):
        try:
            logo_img = RLImage(logo_path, width=32 * mm, height=12 * mm, kind="proportional")
            hdr_tbl = Table([[title_p, logo_img]], colWidths=[(total_width_mm - 34) * mm, 34 * mm])
            hdr_tbl.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]))
            return hdr_tbl
        except Exception:
            pass
    return title_p



def print_pdf_to_printer(pdf_path: str, printer_name: Optional[str] = None) -> tuple[bool, str]:
    if not os.path.exists(pdf_path):
        return False, f"PDF-Datei nicht gefunden: {pdf_path}"
    try:
        if os.name == "nt":
            if printer_name and printer_name.strip():
                ps_cmd = (
                    f"$p = '{pdf_path.replace(chr(39), chr(39)*2)}'; "
                    f"$pr = '{printer_name.replace(chr(39), chr(39)*2)}'; "
                    f"Start-Process -FilePath $p -Verb PrintTo -ArgumentList $pr -WindowStyle Hidden"
                )
                subprocess.Popen(["powershell", "-NoProfile", "-Command", ps_cmd], shell=False)
                return True, f"Druckauftrag an '{printer_name}' gesendet."
            else:
                os.startfile(pdf_path, "print")
                return True, "Druckauftrag gesendet."
        else:
            cmd = ["lp", "-d", printer_name, pdf_path] if printer_name else ["lp", pdf_path]
            subprocess.Popen(cmd, shell=False)
            return True, "Druckauftrag gesendet."
    except Exception as exc:
        return False, f"Fehler beim Senden an den Drucker: {exc}"


def export_monthly_pdf(
    output_path: str,
    app_title: str,
    year: int,
    month: int,
    bereich_filter: str,
    rows: List[Dict[str, Any]],
    state: str = "Sachsen",
    logo_path: str = "",
) -> None:
    days_in_month = calendar.monthrange(year, month)[1]
    weekend_days = {
        d for d in range(1, days_in_month + 1) if datetime(year, month, d).weekday() >= 5
    }

    doc = SimpleDocTemplate(
        output_path,
        pagesize=landscape(A4),
        leftMargin=6 * mm,
        rightMargin=6 * mm,
        topMargin=9 * mm,
        bottomMargin=9 * mm,
    )
    styles = getSampleStyleSheet()
    elements = []

    elements.append(_build_pdf_header_block(f"<b>{app_title} – Monatsübersicht {month:02d}/{year} (Bereich: {bereich_filter})</b>", styles["Heading2"], logo_path, 285.0))
    elements.append(Spacer(1, 3 * mm))

    header = (
        ["PNr", "Name, Vorname", "Bereich"]
        + [f"{d:02d}" for d in range(1, days_in_month + 1)]
        + ["Ist", "Soll", "Diff"]
    )
    table_data = [header]

    yellow_cells = []
    holiday_cells = []
    clar_cells = []
    for r_idx, r in enumerate(rows, start=1):
        row_hols = set(r.get("holiday_days") or [])
        day_clar = r.get("day_clarification") or {}
        line = [
            r["pos_nr"],
            f"{r['nachname']}, {r['vorname']}",
            r["bereich"],
        ]
        for d in range(1, days_in_month + 1):
            val = r["days"].get(d, "")
            line.append(val)
            if day_clar.get(d, False):
                clar_cells.append((2 + d, r_idx))
            elif r["day_modified"].get(d, False):
                yellow_cells.append((2 + d, r_idx))
            elif d in row_hols:
                holiday_cells.append((2 + d, r_idx))
        line.append(r["total_hours_str"])
        line.append(r.get("soll_hours_str", "—"))
        line.append(r.get("diff_hours_str", "—"))
        table_data.append(line)

    col_widths = [13 * mm, 36 * mm, 14 * mm] + [5.8 * mm] * days_in_month + [13 * mm, 13 * mm, 13 * mm]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)

    style_cmds = [
        ("FONTSIZE", (0, 0), (-1, -1), 6.2),
        ("FONTSIZE", (0, 0), (-1, 0), 6.8),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF7")),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]

    for d in weekend_days:
        col_i = 2 + d
        style_cmds.append(("BACKGROUND", (col_i, 0), (col_i, len(rows)), colors.HexColor("#F1F5F9")))

    for col_i, row_i in holiday_cells:
        style_cmds.append(("BACKGROUND", (col_i, row_i), (col_i, row_i), colors.HexColor("#DBEAFE")))

    for col_i, row_i in yellow_cells:
        style_cmds.append(("BACKGROUND", (col_i, row_i), (col_i, row_i), colors.HexColor("#FEF08A")))

    for col_i, row_i in clar_cells:
        style_cmds.append(("BACKGROUND", (col_i, row_i), (col_i, row_i), colors.HexColor("#7F1D1D")))
        style_cmds.append(("TEXTCOLOR", (col_i, row_i), (col_i, row_i), colors.white))

    tbl.setStyle(TableStyle(style_cmds))
    elements.append(tbl)
    doc.build(elements)


def export_employee_pdf(
    output_path: str,
    app_title: str,
    emp: Dict[str, Any],
    year: int,
    month: int,
    entries: List[Dict[str, Any]],
    state: str = "Sachsen",
    logo_path: str = "",
) -> None:
    days_in_month = calendar.monthrange(year, month)[1]
    workdays = count_workdays_in_month(year, month, state=state)
    soll_hours = (float(emp["wochenstunden"]) / 5.0) * workdays

    by_day: Dict[int, List[Dict[str, Any]]] = {}
    total_minutes = 0
    for e in entries:
        d_num = int(e["work_date"].split("-")[2])
        by_day.setdefault(d_num, []).append(e)
        total_minutes += int(e["net_minutes"] or 0)

    ist_hours = total_minutes / 60.0
    diff_hours = ist_hours - soll_hours

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    elements = []

    elements.append(_build_pdf_header_block(f"<b>{app_title} – Arbeitszeitnachweis {month:02d}/{year}</b>", styles["Heading2"], logo_path, 182.0))
    elements.append(Spacer(1, 2 * mm))

    meta_data = [
        ["Mitarbeiter:", f"{emp['nachname']}, {emp['vorname']}", "Personal-Nr.:", emp["pos_nr"]],
        ["Standard-Bereich:", emp["default_bereich"], "Standort:", emp.get("location_name") or state],
    ]
    meta_tbl = Table(meta_data, colWidths=[32 * mm, 68 * mm, 32 * mm, 48 * mm])
    meta_tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elements.append(meta_tbl)
    elements.append(Spacer(1, 4 * mm))

    table_data = [["Datum", "Tag", "Bereich", "Arbeitszeit / Status", "Notiz", "Ist (HH:MM)"]]
    style_cmds = [
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF7")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("ALIGN", (0, 0), (2, -1), "CENTER"),
        ("ALIGN", (5, 0), (5, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
    ]

    for d in range(1, days_in_month + 1):
        dt = datetime(year, month, d)
        wd_idx = dt.weekday()
        wd_str = WEEKDAYS_DE[wd_idx]
        d_entries = by_day.get(d, [])

        if not d_entries:
            table_data.append([f"{d:02d}.{month:02d}.{year}", wd_str, "", "", "", ""])
            if wd_idx >= 5:
                style_cmds.append(("BACKGROUND", (0, d), (-1, d), colors.HexColor("#F1F5F9")))
        else:
            for x in d_entries:
                x_mins = int(x["net_minutes"] or 0)
                if x["entry_type"] == "ABSENCE":
                    desc = f"{x['absence_type']}"
                else:
                    g_txt = x["gehen"] if x["gehen"] else "offen"
                    p_txt = f" (P: {x['pause_min']}m)" if x["pause_min"] else ""
                    desc = f"{x['kommen']} - {g_txt}{p_txt}"
                    if int(x.get("needs_clarification") or 0) == 1:
                        desc += " [in Klärung]"
                table_data.append([
                    f"{d:02d}.{month:02d}.{year}",
                    wd_str,
                    x["bereich"],
                    desc,
                    x.get("note") or "",
                    format_minutes_as_hours(x_mins),
                ])

    col_widths = [22 * mm, 12 * mm, 22 * mm, 64 * mm, 42 * mm, 18 * mm]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle(style_cmds))
    elements.append(tbl)
    elements.append(Spacer(1, 5 * mm))

    sum_data = [[
        f"Gesamt Ist: {format_minutes_as_hours(total_minutes)}",
        f"Monats-Soll ({workdays} AT): {format_hours_signed(soll_hours).lstrip('+')}",
        f"Differenz: {format_hours_signed(diff_hours)}",
    ]]
    sum_tbl = Table(sum_data, colWidths=[60 * mm, 60 * mm, 60 * mm])
    sum_tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#94A3B8")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(sum_tbl)
    elements.append(Spacer(1, 14 * mm))

    sig_data = [
        ["____________________________________", "____________________________________"],
        ["Datum, Unterschrift Mitarbeiter", "Datum, Unterschrift Einsatzleitung"],
    ]
    sig_tbl = Table(sig_data, colWidths=[90 * mm, 90 * mm])
    sig_tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    elements.append(sig_tbl)

    doc.build(elements)
