import io
import zipfile
from typing import Any, Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont
import qrcode


def generate_qr_label_image(
    emp: Dict[str, Any],
    tape_mm: int = 24,
) -> Tuple[bool, str, bytes]:
    pos_nr = (emp.get("pos_nr") or "").strip()
    nachname = (emp.get("nachname") or "").strip()
    vorname = (emp.get("vorname") or "").strip()
    payload = pos_nr if pos_nr else f"{nachname}_{vorname}".strip()
    if not payload:
        return False, "Keine Personalnummer oder Name für QR-Code vorhanden.", b""

    tape_mm = max(12, min(36, int(tape_mm or 24)))
    px_per_mm = 14
    strip_h = tape_mm * px_per_mm
    pad = max(8, int(strip_h * 0.10))
    qr_size = max(48, strip_h - 2 * pad)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=max(4, qr_size // 25),
        border=1,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    qr_img = qr_img.resize((qr_size, qr_size), Image.Resampling.NEAREST)

    title_line = f"PNr: {pos_nr}" if pos_nr else "ID"
    sub_line = f"{nachname}, {vorname}".strip(", ")
    text_block_w = max(180, int(strip_h * 1.45))
    total_w = pad + qr_size + pad + text_block_w + pad

    canvas = Image.new("RGB", (total_w, strip_h), "white")
    draw = ImageDraw.Draw(canvas)
    canvas.paste(qr_img, (pad, (strip_h - qr_size) // 2))

    font_big = ImageFont.load_default(size=max(18, int(strip_h * 0.28)))
    font_sm = ImageFont.load_default(size=max(14, int(strip_h * 0.20)))

    tx = pad + qr_size + pad
    ty_1 = max(pad, int(strip_h * 0.20))
    ty_2 = ty_1 + int(strip_h * 0.34)
    draw.text((tx, ty_1), title_line, fill="black", font=font_big)
    if sub_line:
        draw.text((tx, ty_2), sub_line[:26], fill="#334155", font=font_sm)

    buf = io.BytesIO()
    canvas.save(buf, format="PNG", dpi=(360, 360))
    return True, "OK", buf.getvalue()


def export_single_qr_png(emp: Dict[str, Any], out_path: str, tape_mm: int = 24) -> Tuple[bool, str]:
    ok, msg, png_bytes = generate_qr_label_image(emp, tape_mm=tape_mm)
    if not ok:
        return False, msg
    try:
        with open(out_path, "wb") as f:
            f.write(png_bytes)
        return True, f"QR-Etikett gespeichert unter:\n{out_path}"
    except Exception as exc:
        return False, f"Fehler beim Speichern des QR-Etiketts: {exc}"


def export_all_qr_zip(employees: List[Dict[str, Any]], zip_path: str, tape_mm: int = 24) -> Tuple[bool, str]:
    count = 0
    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for emp in employees:
                ok, _, png_bytes = generate_qr_label_image(emp, tape_mm=tape_mm)
                if not ok:
                    continue
                pnr = (emp.get("pos_nr") or str(emp.get("id", ""))).strip() or "MA"
                nm = f"{emp.get('nachname','')}_{emp.get('vorname','')}".strip("_") or "Mitarbeiter"
                safe = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in f"QR_{pnr}_{nm}")
                zf.writestr(f"{safe}.png", png_bytes)
                count += 1
        return True, f"{count} QR-Etikett(en) als ZIP gespeichert unter:\n{zip_path}"
    except Exception as exc:
        return False, f"Fehler beim Erstellen der ZIP-Datei: {exc}"
