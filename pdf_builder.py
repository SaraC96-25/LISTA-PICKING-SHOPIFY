import io
import re
from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth


PAGE_W, PAGE_H = A4  # A4 portrait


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

    # If it looks like Italian format (comma decimals), convert.
    if re.search(r"\d+,\d+", s):
        s = s.replace(".", "").replace(",", ".")

    s = re.sub(r"[^\d\.]", "", s)
    try:
        return float(s) if s else 0.0
    except Exception:
        return 0.0


def ellipsize(text: Any, font: str, size: float, max_w: float) -> str:
    if text is None or (isinstance(text, float) and np.isnan(text)):
        return ""
    s = str(text)
    if stringWidth(s, font, size) <= max_w:
        return s

    ell = "..."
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


# ----------------------------
# Layout: "come il PDF allegato" (A4 portrait)
# ----------------------------
MARGIN_L = 18
MARGIN_R = 18
MARGIN_T = 18
MARGIN_B = 18

HEADER_Y = PAGE_H - 30
HEADER_LINE_Y = PAGE_H - 48

# Order band (grey)
BAND_H = 40
BAND_GAP_AFTER = 6

# Item rows
ITEM_ROW_H = 16

# Columns (items)
X_QTY = MARGIN_L
X_PRICE = MARGIN_L + 95
X_DETAIL = MARGIN_L + 185

# Columns (order details on 2nd line inside band)
X_NAME = MARGIN_L
W_NAME = 110
X_ADDR = MARGIN_L + 115
W_ADDR = 175
X_CITY = MARGIN_L + 295
W_CITY = 75
X_CAP = MARGIN_L + 375
W_CAP = 48
X_COUNTRY = MARGIN_L + 428
W_COUNTRY = 52

# Right-side block in band
X_RIGHT_LABEL = PAGE_W * 0.67
X_RIGHT_VALUE = PAGE_W - MARGIN_R

# Summary block (bottom-right)
SUMMARY_LABEL_RIGHT = PAGE_W - 165
SUMMARY_VALUE_X = PAGE_W - 155
SUMMARY_Y_ART = 170
SUMMARY_Y_ORD = 145
SUMMARY_Y_VAL = 120
SUMMARY_SAFE_H = 220  # reserved area from bottom for summary


def _draw_header(c: canvas.Canvas, list_no: int, carrier: str, date_str: str):
    c.setFillColor(colors.black)

    # Title line
    c.setFont("Helvetica-Oblique", 12)
    c.drawString(MARGIN_L, HEADER_Y, "Lista di Picking N°")

    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN_L + 150, HEADER_Y, str(list_no))

    c.setFont("Helvetica", 12)
    c.drawString(MARGIN_L + 190, HEADER_Y, "-")

    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN_L + 220, HEADER_Y, carrier)

    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(PAGE_W - MARGIN_R, HEADER_Y, date_str)

    c.setLineWidth(1)
    c.line(MARGIN_L, HEADER_LINE_Y, PAGE_W - MARGIN_R, HEADER_LINE_Y)


def _draw_order_band(c: canvas.Canvas, order: Dict[str, Any], y_top: float):
    """Draw the grey band with order summary. y_top is top edge (points)."""
    y0 = y_top - BAND_H

    c.setFillColor(colors.HexColor("#BFBFBF"))
    c.rect(MARGIN_L, y0, PAGE_W - MARGIN_L - MARGIN_R, BAND_H, stroke=0, fill=1)
    c.setFillColor(colors.black)

    oid = order.get("ID Ordine Marketplace", "")
    nome = order.get("Nome", "")
    indirizzo = order.get("Indirizzo", "")
    citta = order.get("Città", "")
    cap = order.get("Cap", "")
    paese = order.get("Paese", "")

    peso = order.get("Total Weight", "")
    tot_sped = order.get("Totale pagato dal cliente per la spedizione", "")
    vendite = order.get("Vendite Totali", "")

    # Line 1: order id
    c.setFont("Helvetica-Bold", 10)
    c.drawString(MARGIN_L + 8, y_top - 14, ellipsize(oid, "Helvetica-Bold", 10, PAGE_W - MARGIN_L - MARGIN_R - 16))

    # Line 2: address fields (compact)
    c.setFont("Helvetica-Bold", 7.6)
    base_y = y_top - 30
    c.drawString(X_NAME, base_y, ellipsize(nome, "Helvetica-Bold", 7.6, W_NAME))
    c.drawString(X_ADDR, base_y, ellipsize(indirizzo, "Helvetica-Bold", 7.6, W_ADDR))
    c.drawString(X_CITY, base_y, ellipsize(citta, "Helvetica-Bold", 7.6, W_CITY))
    c.drawString(X_CAP, base_y, ellipsize(cap, "Helvetica-Bold", 7.6, W_CAP))
    c.drawString(X_COUNTRY, base_y, ellipsize(paese, "Helvetica-Bold", 7.6, W_COUNTRY))

    # Right stacked labels + values
    label_font = 6.6
    value_font = 6.8

    labels = [
        ("Peso", peso),
        ("Totale pagato dal cliente per la spedizione", tot_sped),
        ("Vendite Totali", vendite),
    ]

    # 3 lines inside the band
    y_lines = [y_top - 16, y_top - 26, y_top - 36]

    for (lab, val), yy in zip(labels, y_lines):
        c.setFont("Helvetica", label_font)
        c.drawString(X_RIGHT_LABEL, yy, ellipsize(lab, "Helvetica", label_font, X_RIGHT_VALUE - X_RIGHT_LABEL - 60))
        c.setFont("Helvetica-Bold", value_font)
        c.drawRightString(X_RIGHT_VALUE, yy, ellipsize(val, "Helvetica-Bold", value_font, 58))


def _draw_items(c: canvas.Canvas, items_df: pd.DataFrame, y_start: float) -> float:
    """Draw item rows starting at y_start (top baseline area). Returns y after items."""
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 9)

    y = y_start
    max_detail_w = PAGE_W - MARGIN_R - X_DETAIL

    for _, r in items_df.iterrows():
        qty = int(float(r.get("Quantità Articolo", 0) or 0))
        price = r.get("Item Price", "")
        desc = r.get("Dettaglio Articoli", "")

        c.drawString(X_QTY, y, ellipsize(qty, "Helvetica", 9, X_PRICE - X_QTY - 10))
        c.drawString(X_PRICE, y, ellipsize(price, "Helvetica", 9, X_DETAIL - X_PRICE - 10))
        c.drawString(X_DETAIL, y, ellipsize(desc, "Helvetica", 9, max_detail_w))

        y -= ITEM_ROW_H

    return y


def build_picking_pdf(df_items: pd.DataFrame, carrier: str, list_no: int, date_str: str) -> Tuple[bytes, Dict[str, Any]]:
    """Build the picking PDF in the new A4 portrait style."""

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

    total_items = int(pd.to_numeric(df_items["Quantità Articolo"], errors="coerce").fillna(0).sum())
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

    y = HEADER_LINE_Y - 14  # start below header line

    for oid in order_ids:
        items = grouped.get_group(oid)
        n_items = len(items)

        needed_h = BAND_H + BAND_GAP_AFTER + (n_items * ITEM_ROW_H) + 8

        # keep room for summary on the last page
        if y - needed_h < (MARGIN_B + SUMMARY_SAFE_H):
            new_page()
            y = HEADER_LINE_Y - 14

        order_row = {"ID Ordine Marketplace": oid, **orders_map.get(oid, {})}
        _draw_order_band(c, order_row, y_top=y)
        y = y - BAND_H - BAND_GAP_AFTER

        y = _draw_items(c, items, y_start=y - 2)
        y -= 6

    # Ensure summary fits; otherwise new page
    if y < (MARGIN_B + SUMMARY_SAFE_H):
        new_page()

    # Summary block
    c.setFillColor(colors.black)

    c.setFont("Helvetica", 16)
    c.drawRightString(SUMMARY_LABEL_RIGHT, SUMMARY_Y_ART, "Articoli:")
    c.drawRightString(SUMMARY_LABEL_RIGHT, SUMMARY_Y_ORD, "Ordini:")
    c.drawRightString(SUMMARY_LABEL_RIGHT, SUMMARY_Y_VAL, "Valore Totale:")

    c.setFont("Helvetica", 10)
    c.drawString(SUMMARY_VALUE_X, SUMMARY_Y_ART, f"{total_items}")
    c.drawString(SUMMARY_VALUE_X, SUMMARY_Y_ORD, f"{total_orders}")
    c.drawString(SUMMARY_VALUE_X, SUMMARY_Y_VAL, total_value_str)

    c.save()

    stats = {"items": total_items, "orders": total_orders, "total_value_str": total_value_str}
    return buf.getvalue(), stats
