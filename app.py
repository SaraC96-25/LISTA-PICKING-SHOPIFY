import io
import os
import re
import datetime as dt

import pandas as pd
import streamlit as st

from pdf_builder import build_picking_pdf


st.set_page_config(page_title="Picking List Builder", layout="wide")

st.title("Picking List Builder (template stampa)")

with st.sidebar:
    st.subheader("Impostazioni PDF")
    list_no = st.number_input("Numero lista", min_value=1, value=1, step=1)
    carrier = st.text_input("Corriere (testo in testata)", value="BRT")
    date_val = st.date_input("Data in testata", value=dt.date.today())
    date_str = date_val.strftime("%d/%m/%Y")
    st.caption("Suggerimento: l'output replica il layout del template. Se vuoi ridurre le pagine, aggiungiamo una modalità 'compatta'.")

uploaded = st.file_uploader("Carica il file ordini (XLS/XLSX) esportato da ShippyPro", type=["xls", "xlsx"])
if not uploaded:
    st.info("Carica un file .xls o .xlsx per generare il PDF.")
    st.stop()

# ---- Lettura Excel robusta (alcuni .xls sono leggermente corrotti ma leggibili) ----
name = uploaded.name.lower()
try:
    if name.endswith(".xls"):
        df = pd.read_excel(uploaded, engine="xlrd", engine_kwargs={"ignore_workbook_corruption": True})
    else:
        df = pd.read_excel(uploaded, engine="openpyxl")
except Exception as e:
    st.error("Non riesco a leggere il file Excel. Prova a riesportarlo come .xlsx da ShippyPro oppure da Excel/Google Sheets.")
    st.exception(e)
    st.stop()

required_cols = [
    "ID Ordine Marketplace", "Nome", "Indirizzo", "Città", "Cap", "Paese",
    "Dettaglio Articoli", "Item Price", "Quantità Articolo",
    "Total Weight", "Vendite Totali", "Totale pagato dal cliente per la spedizione",
]
missing = [c for c in required_cols if c not in df.columns]
if missing:
    st.error("Mancano alcune colonne attese nel file. Colonne mancanti: " + ", ".join(missing))
    st.stop()

# ---- Pulizia: in certi export l'ID ordine appare solo sulla prima riga del gruppo ----
df["ID Ordine Marketplace"] = df["ID Ordine Marketplace"].ffill()

# Teniamo solo righe con un prodotto/articolo
df = df[df["Dettaglio Articoli"].notna()].copy()

# Quantità numerica
df["Quantità Articolo"] = pd.to_numeric(df["Quantità Articolo"], errors="coerce").fillna(0)

# ---- Generazione PDF ----
pdf_bytes, stats = build_picking_pdf(
    df_items=df,
    carrier=carrier,
    list_no=int(list_no),
    date_str=date_str,
)

st.success(f"PDF pronto! Ordini: {stats['orders']} • Articoli: {stats['items']} • Valore totale: {stats['total_value_str']}")

st.download_button(
    "Scarica PDF (pronto per la stampa)",
    data=pdf_bytes,
    file_name=f"picking_list_{date_str.replace('/','-')}.pdf",
    mime="application/pdf",
)

with st.expander("Anteprima dati (prime 50 righe)"):
    st.dataframe(df.head(50), use_container_width=True)
