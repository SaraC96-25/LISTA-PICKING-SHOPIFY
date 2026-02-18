import io
import re
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth


PAGE_W, PAGE_H = A4  # A4 portrait (595 x 842 pt)


def first_notna(s: pd.Series):
    s2 = s.dropna()
    return s2.iloc[0] if len(s2) else None


def parse_money_to_float(x: Any) -> float:
    """Parse strings like '12,34 EUR' / '€12.34' / numbers into float (EUR)."""
    if x is None:
        return 0.0
    if isinstance(x, (int, float)):
        return float(x) if not (isinstance(x, float) and np.isnan(x)) else 0.0

    s = str(x).strip()
    if not s:
        return 0.0

    s = s.replace("EUR", "").replace("€", "").strip()

    # Italian format "1.234,56" -> "1234.56"
    if re.search(r"\d+,\d+", s):
        s = s.replace(".", "").replace(",", ".")
    s = re.sub(r"[^\d\.]", "", s)

    try:
        return float(s) if s else 0.0
    except Exception:
        return 0.0


def _clean(x: Any) -> str:
    if x is None:
        return ""
    if isinstance(x, float) and np.isnan(x):
        return ""
    return str(x)


def ellipsize(text: Any, font: str, size: float, max_w: float) -> str:
    """Single-line ellipsis."""
    s = _clean(text)
    if not s:
        return ""
    if stringWidth(s, font, size) <= max_w:
        return s

    ell = "…"
    max_w2 = max_w - stringWidth(ell, font, size)
    if max_w2 <= 0:
        return ell

    lo, hi = 0, len(s)
    while lo < hi:
        mid = (lo + hi) // 2
        if stringWidth(s[:mid], font, size) <= max_w2:
            lo = mid + 1
        else:
            hi = mid
    return s[: max(lo - 1, 0)] + ell


def wrap_text(text: Any, font: str, size: float, max_w: float) -> List[str]:
    """Word-wrap using font metrics (ReportLab)."""
    s = _clean(text).replace("\n", " ").strip()
    if not s:
        return [""]

    words = s.split()
    lines: List[str] = []
    cur = ""

    def fits(t: str) -> bool:
        return stringWidth(t, font, size) <= max_w

    for w in words:
        test = (cur + " " + w).strip() if cur else w
        if fits(test):
            cur = test
            continue

        # flush current line
        if cur:
            lines.append(cur)
            cur = ""

        # word too long: hard-break
        if not fits(w):
            part = ""
            for ch in w:
                test2 = part + ch
                if fits(test2):
                    part = test2
                else:
                    if part:
                        lines.append(part)
                    part = ch
            cur = part
        else:
            cur = w

    if cur:
        lines.append(cur)

    return lines if lines else [""]


# ----------------------------
# Layout (come "Foglio1 (6).pdf")
# ----------------------------
MARGIN_L = 22
MARGIN_R = 22
MARGIN_T = 22
MARGIN_B = 22

CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R

# Header
Y_HEADER = PAGE_H - 38
Y_HEADER_LINE = PAGE_H - 52

# Order block (grey band)
BAND_H = 56
BAND_FILL = colors.HexColor("#BFBFBF")

# Inside band
BAND_PAD_X = 10
BAND_PAD_Y = 10

# Right stacked labels/values area
RIGHT_BLOCK_W = 170
X_RIGHT_VALUE = PAGE_W - MARGIN_R - 6
X_RIGHT_LABEL = X_RIGHT_VALUE - RIGHT_BLOCK_W

# Left area width (up to right block)
LEFT_W = (X_RIGHT_LABEL - (MARGIN_L + BAND_PAD_X) - 10)

# Items table
ITEM_HEADER_H = 16
ITEM_FONT = "Helvetica"
ITEM_SIZE = 9
ITEM_LINE_H = 12

X_QTY = MARGIN_L + 6
X_PRICE = MARGIN_L + 120
X_DETAIL = MARGIN_L + 220


def _draw_header(c: canvas.Canvas, list_no: int, carrier: str, date_str: str):
    c.setFillColor(colors.black)

    c.setFont("Helvetica-Oblique", 14)
    c.drawString(MARGIN_L, Y_HEADER, "Lista di Picking N°")

    c.setFont("Helvetica-Bold", 14)
    c.drawString(MARGIN_L + 190, Y_HEADER, str(list_no))

    c.setFont("Helvetica", 14)
    c.drawString(MARGIN_L + 245, Y_HEADER, "-")

    c.setFont("Helvetica-BoldOblique", 14)
    c.drawString(MARGIN_L + 285, Y_HEADER, carrier)

    c.setFont("Helvetica-Bold", 14)
    c.drawRightString(PAGE_W - MARGIN_R, Y_HEADER, date_str)

    c.setLineWidth(1)
    c.line(MARGIN_L, Y_HEADER_LINE, PAGE_W - MARGIN_R, Y_HEADER_LINE)


def _draw_order_band(c: canvas.Canvas, order: Dict[str, Any], y_top: float):
    """Grey band with order summary. y_top is top edge of the band."""
    y0 = y_top - BAND_H
    c.setFillColor(BAND_FILL)
    c.rect(MARGIN_L, y0, CONTENT_W, BAND_H, stroke=0, fill=1)
    c.setFillColor(colors.black)

    oid = _clean(order.get("ID Ordine Marketplace", ""))
    nome = _clean(order.get("Nome", ""))
    indirizzo = _clean(order.get("Indirizzo", ""))
    citta = _clean(order.get("Città", ""))
    cap = _clean(order.get("Cap", ""))
    paese = _clean(order.get("Paese", ""))

    peso = _clean(order.get("Total Weight", ""))
    tot_sped = _clean(order.get("Totale pagato dal cliente per la spedizione", ""))
    vendite = _clean(order.get("Vendite Totali", ""))

    # Left: Order ID
    c.setFont("Helvetica-Bold", 11)
    c.drawString(MARGIN_L + BAND_PAD_X, y_top - 18, ellipsize(oid, "Helvetica-Bold", 11, LEFT_W))

    # Left: address line (single compact line with commas)
    addr_line = ", ".join([x for x in [nome, indirizzo, citta, cap, paese] if x])
    c.setFont("Helvetica-Bold", 8.2)
    c.drawString(MARGIN_L + BAND_PAD_X, y_top - 36, ellipsize(addr_line, "Helvetica-Bold", 8.2, LEFT_W))

    # Right: stacked labels + values (3 rows)
    labels = [("Peso", peso), ("Totale Spedizione", tot_sped), ("Vendite Totali", vendite)]
    y_rows = [y_top - 20, y_top - 34, y_top - 48]

    for (lab, val), yy in zip(labels, y_rows):
        c.setFont("Helvetica-Bold", 8.2)
        c.drawString(X_RIGHT_LABEL, yy, lab)
        c.setFont("Helvetica-Bold", 8.2)
        c.drawRightString(X_RIGHT_VALUE, yy, ellipsize(val, "Helvetica-Bold", 8.2, RIGHT_BLOCK_W))


def _draw_items_header(c: canvas.Canvas, y_top: float) -> float:
    """Draw per-order items header row; returns new y (below header)."""
    c.setFillColor(colors.black)
    c.setFont("Helvetica-BoldOblique", 9)
    c.drawString(X_QTY, y_top - 11, "Quantità Articolo")
    c.drawString(X_PRICE, y_top - 11, "Item Price")
    c.drawString(X_DETAIL, y_top - 11, "Dettaglio Articoli")
    return y_top - ITEM_HEADER_H


def _calc_items_height(items_df: pd.DataFrame) -> int:
    max_detail_w = PAGE_W - MARGIN_R - X_DETAIL
    total = 0
    for _, r in items_df.iterrows():
        desc = r.get("Dettaglio Articoli", "")
        lines = wrap_text(desc, ITEM_FONT, ITEM_SIZE, max_detail_w)
        total += max(1, len(lines)) * ITEM_LINE_H
    return total


def _draw_items(c: canvas.Canvas, items_df: pd.DataFrame, y_top: float) -> float:
    """Draw item rows; returns y after items."""
    max_detail_w = PAGE_W - MARGIN_R - X_DETAIL
    c.setFillColor(colors.black)
    c.setFont(ITEM_FONT, ITEM_SIZE)

    y = y_top
    for _, r in items_df.iterrows():
        qty = r.get("Quantità Articolo", 0)
        try:
            qty_i = int(float(qty or 0))
        except Exception:
            qty_i = 0

        price = _clean(r.get("Item Price", ""))
        desc = r.get("Dettaglio Articoli", "")

        lines = wrap_text(desc, ITEM_FONT, ITEM_SIZE, max_detail_w)
        # first line with qty + price + detail
        c.drawString(X_QTY, y - 10, str(qty_i))
        c.drawString(X_PRICE, y - 10, ellipsize(price, ITEM_FONT, ITEM_SIZE, X_DETAIL - X_PRICE - 10))
        c.drawString(X_DETAIL, y - 10, lines[0])

        # continuation lines for detail only
        yy = y - ITEM_LINE_H
        for ln in lines[1:]:
            c.drawString(X_DETAIL, yy - 10, ln)
            yy -= ITEM_LINE_H

        y -= max(1, len(lines)) * ITEM_LINE_H

    return y


def build_picking_pdf(
    df_items: pd.DataFrame,
    carrier: str,
    list_no: int,
    date_str: str
) -> Tuple[bytes, Dict[str, Any]]:
    """
    Build the picking PDF in the compact "Foglio1 (6)" style (A4 portrait).
    Expects df_items to already contain one row per item line, with ID Order filled.
    """

    # Aggregate one row per order (first non-empty value)
    orders = (df_items.groupby("ID Ordine Marketplace", as_index=False)
              .agg({
                  "Nome": first_notna,
                  "Indirizzo": first_notna,
                  "Città": first_notna,
                  "Cap": first_notna,
                  "Paese": first_notna,
                  "Total Weight": first_notna,
                  "Totale pagato dal cliente per la spedizione": first_notna,
                  "Vendite Totali": first_notna,
              }))

    total_items = int(pd.to_numeric(df_items.get("Quantità Articolo", 0), errors="coerce").fillna(0).sum())
    total_orders = int(orders["ID Ordine Marketplace"].nunique())
    total_value = float(orders["Vendite Totali"].apply(parse_money_to_float).sum())
    total_value_str = f"{total_value:,.2f} EUR".replace(",", "X").replace(".", ",").replace("X", ".")

    # Keep original order appearance
    order_ids = list(dict.fromkeys(df_items["ID Ordine Marketplace"].tolist()))
    grouped = df_items.groupby("ID Ordine Marketplace", sort=False)
    orders_map = orders.set_index("ID Ordine Marketplace").to_dict(orient="index")

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)

    def new_page():
        c.showPage()
        _draw_header(c, list_no=list_no, carrier=carrier, date_str=date_str)

    _draw_header(c, list_no=list_no, carrier=carrier, date_str=date_str)

    # Start below header line
    y = Y_HEADER_LINE - 10

    GAP_AFTER_ORDER = 10

    for oid in order_ids:
        items = grouped.get_group(oid)
        items_h = _calc_items_height(items)

        needed_h = BAND_H + ITEM_HEADER_H + items_h + GAP_AFTER_ORDER

        # New page if needed
        if y - needed_h < (MARGIN_B + 120):  # keep some breathing room
            new_page()
            y = Y_HEADER_LINE - 10

        order_row = {"ID Ordine Marketplace": oid, **orders_map.get(oid, {})}
        _draw_order_band(c, order_row, y_top=y)
        y -= BAND_H

        y = _draw_items_header(c, y_top=y)
        y = _draw_items(c, items, y_top=y)
        y -= GAP_AFTER_ORDER

    # Summary box (bottom-right). If it doesn't fit, add a page.
    BOX_W = 245
    BOX_H = 78
    BOX_X = PAGE_W - MARGIN_R - BOX_W
    BOX_Y = MARGIN_B + 14

    if y < (BOX_Y + BOX_H + 10):
        new_page()

    c.setLineWidth(1.5)
    c.setStrokeColor(colors.black)
    c.rect(BOX_X, BOX_Y, BOX_W, BOX_H, stroke=1, fill=0)

    # Labels left, values right within the box
    pad = 10
    x_lab_r = BOX_X + 120
    x_val_r = BOX_X + BOX_W - pad

    c.setFillColor(colors.black)
    c.setFont("Helvetica", 16)
    c.drawRightString(x_lab_r, BOX_Y + BOX_H - 24, "Articoli:")
    c.drawRightString(x_lab_r, BOX_Y + BOX_H - 48, "Ordini:")
    c.drawRightString(x_lab_r, BOX_Y + 18, "Valore Totale:")

    c.setFont("Helvetica", 10)
    c.drawRightString(x_val_r, BOX_Y + BOX_H - 24, f"{total_items}")
    c.drawRightString(x_val_r, BOX_Y + BOX_H - 48, f"{total_orders}")
    c.drawRightString(x_val_r, BOX_Y + 18, total_value_str)

    c.save()

    stats = {"items": total_items, "orders": total_orders, "total_value_str": total_value_str}
    return buf.getvalue(), stats
