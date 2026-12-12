"""Digitador de calibres: sube el Excel y los audios, y descarga el Excel lleno.
Ejecutar:  streamlit run app.py
"""
import io
import os
import re
import tempfile

import pandas as pd
import streamlit as st
from openpyxl import load_workbook

from parser_calibres import interpretar, buscar_hoja
from ia import interpretar_ia

FILA0, N_FRUTOS, COLS = 7, 30, ["C", "D", "E", "F", "G"]

st.set_page_config(page_title="Digitador de calibres", page_icon="🍊", layout="wide")
st.title("🍊 Digitador de calibres")
st.caption("Sube la planilla y los audios. Cada audio debe decir el huerto, la planta, y fruto por fruto la medida.")


@st.cache_resource(show_spinner="Cargando modelo de voz (la primera vez se descarga)…")
def modelo(tam):
    from faster_whisper import WhisperModel
    return WhisperModel(tam, device="cpu", compute_type="int8")


def hojas_medicion(wb):
    return {ws.title: ws["C3"].value for ws in wb.worksheets
            if str(ws["B7"].value or "").replace(" ", "").upper() == "F1"}


with st.sidebar:
    tam = st.selectbox("Precisión del reconocimiento", ["small", "medium", "base"], index=0,
                       help="small: buena y rápida. medium: más precisa, más lenta. base: la más rápida.")
    api_key = st.text_input("Clave API de Claude (IA)", value=os.environ.get("ANTHROPIC_API_KEY", ""), type="password",
                            help="Con la clave, la IA entiende correcciones y frases desordenadas. Sin clave se usan reglas.")
    st.write("🧠 Modo: **IA (Claude)**" if api_key else "📏 Modo: **reglas** (sin IA)")
    st.markdown("**Cómo dictar**\n\n> Huerto Potrerillo. Planta uno. Fruto uno, diecinueve coma dos. Fruto dos, dieciocho coma cuatro…")

xlsx = st.file_uploader("1. Planilla Excel", type=["xlsx"])
audios = st.file_uploader("2. Audios (uno por planta o varios)", type=["ogg", "opus", "mp3", "m4a", "wav", "aac", "mp4"],
                          accept_multiple_files=True)

if not xlsx:
    st.stop()

xbytes = xlsx.getvalue()
wb0 = load_workbook(io.BytesIO(xbytes))
hojas = hojas_medicion(wb0)
if not hojas:
    st.error('No encontré hojas de medición (con "F 1" en la celda B7).')
    st.stop()
nombres = list(hojas)
vacia = next((h for h in nombres if wb0[h]["C7"].value is None), nombres[0])
hoja_def = st.selectbox("Huerto si el audio no lo dice", nombres, index=nombres.index(vacia))

if "grillas" not in st.session_state:
    st.session_state.grillas, st.session_state.resultados = {}, []

if audios and st.button("3. Transcribir audios", type="primary"):
    m = modelo(tam)
    prompt = ("Huerto " + ", ".join(str(v or k).strip() for k, v in hojas.items()) +
              ". Planta uno. Fruto uno, 19,2. Fruto dos, 18,4. Fruto tres, 20,7.")
    grillas, resultados = {}, []
    barra = st.progress(0.0)
    for n, a in enumerate(audios, 1):
        suf = os.path.splitext(a.name)[1] or ".ogg"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suf) as f:
            f.write(a.getvalue())
            ruta = f.name
        try:
            segs, _ = m.transcribe(ruta, language="es", initial_prompt=prompt, vad_filter=True)
            texto = " ".join(s.text.strip() for s in segs)
        finally:
            os.unlink(ruta)
        r = None
        if api_key:
            try:
                r = interpretar_ia(texto, api_key, [str(v or k).strip() for k, v in hojas.items()], len(COLS), N_FRUTOS)
            except Exception as e:  # sin internet, clave mala, etc.
                st.warning(f"{a.name}: la IA falló ({e}). Usé reglas.")
        if r is None:
            r = interpretar(texto, N_FRUTOS)
        hoja = buscar_hoja(r["huerto"], hojas) or hoja_def
        if None in r["plantas"]:  # medidas sin "planta N": usar el número del nombre del archivo o el orden
            num = re.findall(r"(?:planta|p)\s*_?(\d)", a.name.lower())
            p = int(num[0]) if num else n
            r["plantas"].setdefault(p, {}).update(r["plantas"].pop(None))
            r["avisos"].append(f"El audio no dijo la planta; usé la planta {p}")
        g = grillas.setdefault(hoja, {})
        for p, frutos in r["plantas"].items():
            g.setdefault(p, {}).update(frutos)
        resultados.append({"archivo": a.name, "hoja": hoja, "texto": texto, **r})
        barra.progress(n / len(audios))
    st.session_state.grillas, st.session_state.resultados = grillas, resultados

for r in st.session_state.resultados:
    ok = not r["avisos"]
    with st.expander(f"{'✅' if ok else '⚠️'} {r['archivo']} → {r['hoja']} · plantas {', '.join(map(str, sorted(r['plantas'])))}"):
        for c in r.get("correcciones", []):
            st.info("✏️ Corrección aplicada: " + c)
        for av in r["avisos"]:
            st.warning(av)
        st.text_area("Transcripción", r["texto"], height=120, key="t_" + r["archivo"])

editadas = {}
for hoja, g in st.session_state.grillas.items():
    st.subheader(f"Huerto: {hoja}")
    ws = wb0[hoja]
    data = {}
    for c, col in enumerate(COLS, 1):
        if c in g:
            data[f"P {c}"] = [g[c].get(f) for f in range(1, N_FRUTOS + 1)]
        else:  # conservar lo que ya tenía la planilla
            data[f"P {c}"] = [ws[f"{col}{FILA0 + i}"].value for i in range(N_FRUTOS)]
    df = pd.DataFrame(data, index=[f"F {i}" for i in range(1, N_FRUTOS + 1)], dtype="float")
    editadas[hoja] = st.data_editor(df, key="ed_" + hoja, use_container_width=True, height=1100)
    st.caption("Promedios: " + " · ".join(f"{k}: {v:.2f}" for k, v in editadas[hoja].mean().items() if pd.notna(v)))

if editadas:
    wb = load_workbook(io.BytesIO(xbytes))
    for hoja, df in editadas.items():
        ws = wb[hoja]
        for c, col in enumerate(COLS):
            for i in range(N_FRUTOS):
                v = df.iat[i, c]
                ws[f"{col}{FILA0 + i}"].value = None if pd.isna(v) else float(v)
    wb.calculation.fullCalcOnLoad = True
    out = io.BytesIO()
    wb.save(out)
    st.download_button("4. Descargar Excel lleno", out.getvalue(), file_name=xlsx.name, type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
