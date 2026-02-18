import io
import re
import numpy as np
import pandas as pd

from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth


PAGE_W, PAGE_H = landscape(A4)

# ---- Layout "agganciato" al template PNG (A4 landscape) ----
# Il template di riferimento ha dimensione 1755x1240 px; questa scala mappa in punti.
TEMPLATE_W_PX = 1755
SCALE = TEMPLATE_W_PX / PAGE_W  # px per point

def x_pt(px: float) -> float:
    return px / SCALE

def y_pt_from_top(py: float) -> float:
    return PAGE_H - py / SCALE

def ellipsize(text, font: str, size: float, max_w_pt: float) -> str:
    if text is None or (isinstance(text, float) and np.isnan(text)):
        return ""
    s = str(text)
    if stringWidth(s, font, size) <= max_w_pt:
        return s
    ell = "..."
    max_w2 = max_w_pt - stringWidth(ell, font, size)
    if max_w2 <= 0:
        return ell
    lo, hi = 0, len(s)
    while lo < hi:
        mid = (lo + hi) // 2
        if stringWidth(s[:mid], font, size) <= max_w2:
            lo = mid + 1
        else:
            hi = mid
    cut = max(lo - 1, 0)
    return s[:cut] + ell

def first_notna(series: pd.Series):
    s = series.dropna()
    return s.iloc[0] if len(s) else None

def fmt_cap(cap):
    if cap is None or (isinstance(cap, float) and np.isnan(cap)):
        return ""
    try:
        i = int(float(cap))
        return f"{i:05d}"
    except Exception:
        return str(cap)

def fmt_money(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return ""
    if isinstance(x, (int, float, np.number)):
        return f"{float(x):.2f}"
    return str(x)

def parse_money_to_float(x) -> float:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return 0.0
    s = str(x)
    s = s.replace("EUR", "").replace("€", "").strip()
    s = s.replace(".", "").replace(",", ".") if re.search(r"\d+,\d+", s) else s
    s = re.sub(r"[^\d\.]", "", s)
    return float(s) if s else 0.0

# ---- Coordinate in pixel (derivate dal template) ----
HEADER_TEXT_Y = 153
HEADER_LINE_Y = 162

X_L = 153
X_R = 1600

BLOCK_TOP_START = 193
BLOCK_H = 193

DY_ORDERID = 32
DY_ROW1 = 67
DY_TOTPAG = 150
DY_VEND = 181

ITEMS_HEADER_OFFSET = 207
ITEM_FIRST_OFFSET = 246
ITEM_STEP = 33
ORDER_GAP = 18

X_ID = 161
X_NOME = 161
X_INDIR = 385
X_CITTA = 527
X_CAP = 598
X_PAESE = 670

X_LABELS = 984
X_PESO_MID = 985
X_VALS = 1395

X_QTY = 161
X_PRICE = 385
X_DETAIL = 670

# Larghezze cella (px)
W_NOME = (X_INDIR - 20) - X_NOME
W_INDIR = (X_CITTA - 20) - X_INDIR
W_CITTA = (X_CAP - 10) - X_CITTA
W_CAP = (X_PAESE - 10) - X_CAP
W_PAESE = (X_LABELS - 20) - X_PAESE

W_RIGHT = (X_R - 10) - X_VALS
W_DETAIL = (X_R - 10) - X_DETAIL
W_QTY = (X_PRICE - 20) - X_QTY
W_PRICE = (X_DETAIL - 20) - X_PRICE

# Riepilogo (px)
SUM_LABEL_RIGHT = 1380
SUM_VALUE_X = 1395
SUM_Y_ART = 1032
SUM_Y_ORD = 1074
SUM_Y_VAL = 1117

def _draw_header(c: canvas.Canvas, list_no: int, carrier: str, date_str: str):
    c.setFont("Helvetica-Oblique", 12)
    c.drawString(x_pt(161), y_pt_from_top(HEADER_TEXT_Y), f"Lista di Picking N°   {list_no}")
    c.setFont("Helvetica-BoldOblique", 12)
    c.drawString(x_pt(385), y_pt_from_top(HEADER_TEXT_Y), "-")
    c.drawString(x_pt(604), y_pt_from_top(HEADER_TEXT_Y), carrier)
    c.drawRightString(x_pt(X_R), y_pt_from_top(HEADER_TEXT_Y), date_str)

    c.setLineWidth(1)
    c.setStrokeColor(colors.black)
    yline = y_pt_from_top(HEADER_LINE_Y)
    c.line(x_pt(X_L), yline, x_pt(X_R), yline)

def _order_height_px(n_items: int) -> int:
    return ITEM_FIRST_OFFSET + max(n_items - 1, 0) * ITEM_STEP + ORDER_GAP

def _draw_order_block(c: canvas.Canvas, order_row: dict, items_df: pd.DataFrame, y_top_px: int):
    # background gray
    x = x_pt(X_L)
    y_bottom = y_pt_from_top(y_top_px + BLOCK_H)
    w = x_pt(X_R - X_L)
    h = BLOCK_H / SCALE
    c.setFillColor(colors.HexColor("#bfbfbf"))
    c.rect(x, y_bottom, w, h, stroke=0, fill=1)
    c.setFillColor(colors.black)

    # order id
    c.setFont("Helvetica-Bold", 14)
    c.drawString(x_pt(X_ID), y_pt_from_top(y_top_px + DY_ORDERID), str(order_row.get("ID Ordine Marketplace", "")))

    # row1 fields
    c.setFont("Helvetica-Bold", 10)
    y1 = y_pt_from_top(y_top_px + DY_ROW1)

    nome = ellipsize(order_row.get("Nome", ""), "Helvetica-Bold", 10, x_pt(W_NOME))
    indir = ellipsize(order_row.get("Indirizzo", ""), "Helvetica-Bold", 10, x_pt(W_INDIR))
    citta = ellipsize(order_row.get("Città", ""), "Helvetica-Bold", 10, x_pt(W_CITTA))
    cap = ellipsize(fmt_cap(order_row.get("Cap")), "Helvetica-Bold", 10, x_pt(W_CAP))
    paese = ellipsize(order_row.get("Paese", ""), "Helvetica-Bold", 10, x_pt(W_PAESE))

    c.drawString(x_pt(X_NOME), y1, nome)
    c.drawString(x_pt(X_INDIR), y1, indir)
    c.drawString(x_pt(X_CITTA), y1, citta)
    c.drawString(x_pt(X_CAP), y1, cap)
    c.drawString(x_pt(X_PAESE), y1, paese)

    # peso label + value
    c.setFont("Helvetica", 10)
    c.drawString(x_pt(X_PESO_MID), y1, "Peso")

    c.setFont("Helvetica-Bold", 10)
    peso = fmt_money(order_row.get("Total Weight"))
    c.drawString(x_pt(X_VALS), y1, ellipsize(peso, "Helvetica-Bold", 10, x_pt(W_RIGHT)))

    # right labels
    c.setFont("Helvetica", 10)
    c.drawString(x_pt(X_LABELS), y_pt_from_top(y_top_px + DY_TOTPAG), "Totale pagato dal cliente per la spedizione")
    c.drawString(x_pt(X_LABELS), y_pt_from_top(y_top_px + DY_VEND), "Vendite Totali")

    # right values
    c.setFont("Helvetica-Bold", 10)
    ship = fmt_money(order_row.get("Totale pagato dal cliente per la spedizione"))
    vend = str(order_row.get("Vendite Totali") or "")
    c.drawString(x_pt(X_VALS), y_pt_from_top(y_top_px + DY_TOTPAG), ellipsize(ship, "Helvetica-Bold", 10, x_pt(W_RIGHT)))
    c.drawString(x_pt(X_VALS), y_pt_from_top(y_top_px + DY_VEND), ellipsize(vend, "Helvetica-Bold", 10, x_pt(W_RIGHT)))

    # items header
    c.setFont("Helvetica", 10)
    yh = y_pt_from_top(y_top_px + ITEMS_HEADER_OFFSET)
    c.drawString(x_pt(X_QTY), yh, "Quantità Articolo")
    c.drawString(x_pt(X_PRICE), yh, "Item Price")
    c.drawString(x_pt(X_DETAIL), yh, "Dettaglio Articoli")

    # item rows
    c.setFont("Helvetica", 10)
    for i, (_, r) in enumerate(items_df.iterrows()):
        yrow = y_pt_from_top(y_top_px + ITEM_FIRST_OFFSET + i * ITEM_STEP)
        qty = int(float(r.get("Quantità Articolo", 0) or 0))
        price = r.get("Item Price", "")
        desc = str(r.get("Dettaglio Articoli", "") or "")

        c.drawString(x_pt(X_QTY), yrow, ellipsize(qty, "Helvetica", 10, x_pt(W_QTY)))
        c.drawString(x_pt(X_PRICE), yrow, ellipsize(price, "Helvetica", 10, x_pt(W_PRICE)))
        c.drawString(x_pt(X_DETAIL), yrow, ellipsize(desc, "Helvetica", 10, x_pt(W_DETAIL)))

def build_picking_pdf(df_items: pd.DataFrame, carrier: str, list_no: int, date_str: str):
    # Aggrega per ordine (primo valore non vuoto)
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

    total_items = int(df_items["Quantità Articolo"].sum())
    total_orders = int(orders["ID Ordine Marketplace"].nunique())
    total_value = float(orders["Vendite Totali"].apply(parse_money_to_float).sum())
    total_value_str = f"{total_value:,.2f} EUR".replace(",", "X").replace(".", ",").replace("X", ".")

    # Simula l'ordine degli ordini come nel file (prima occorrenza)
    order_ids = list(dict.fromkeys(df_items["ID Ordine Marketplace"].tolist()))
    grouped = df_items.groupby("ID Ordine Marketplace", sort=False)
    orders_map = orders.set_index("ID Ordine Marketplace").to_dict(orient="index")

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4))

    _draw_header(c, list_no=list_no, carrier=carrier, date_str=date_str)

    y_top = BLOCK_TOP_START
    last_y_end = 0
    Hpx = 1240  # altezza template (px)

    for oid in order_ids:
        items = grouped.get_group(oid)
        n = len(items)
        needed = _order_height_px(n)

        if y_top + needed > Hpx - 40:
            c.showPage()
            _draw_header(c, list_no=list_no, carrier=carrier, date_str=date_str)
            y_top = BLOCK_TOP_START

        order_row = {"ID Ordine Marketplace": oid, **orders_map.get(oid, {})}
        _draw_order_block(c, order_row, items, int(y_top))

        last_y_end = y_top + needed
        y_top += needed

    # Se l'ultimo contenuto "mangia" la zona riepilogo, vai a nuova pagina
    SUMMARY_SAFE_TOP = 980
    if last_y_end > SUMMARY_SAFE_TOP:
        c.showPage()
        _draw_header(c, list_no=list_no, carrier=carrier, date_str=date_str)

    # Riepilogo
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 20)
    c.drawRightString(x_pt(SUM_LABEL_RIGHT), y_pt_from_top(SUM_Y_ART), "Articoli:")
    c.drawRightString(x_pt(SUM_LABEL_RIGHT), y_pt_from_top(SUM_Y_ORD), "Ordini:")
    c.drawRightString(x_pt(SUM_LABEL_RIGHT), y_pt_from_top(SUM_Y_VAL), "Valore Totale:")

    c.setFont("Helvetica", 12)
    c.drawString(x_pt(SUM_VALUE_X), y_pt_from_top(SUM_Y_ART), f"{total_items}")
    c.drawString(x_pt(SUM_VALUE_X), y_pt_from_top(SUM_Y_ORD), f"{total_orders}")
    c.drawString(x_pt(SUM_VALUE_X), y_pt_from_top(SUM_Y_VAL), total_value_str)

    c.save()

    stats = {"items": total_items, "orders": total_orders, "total_value_str": total_value_str}
    return buf.getvalue(), stats
