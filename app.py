"""Flujo de Capital: portada. Ejecutar con: .\\run.ps1 dash"""

import streamlit as st

from ui.comun import cargar, nota_actualizacion

st.set_page_config(page_title="Flujo de Capital", page_icon="🔀", layout="wide")

st.title("Flujo de Capital")
st.markdown(
    "¿Hacia dónde rota el capital y el interés del mercado? "
    "Cripto, IA, acciones, oro, bonos y cash."
)

d = cargar()

# --- Resumen rápido -------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
etf = d.etf_cripto["total"]
if etf.empty:
    c1.metric("ETFs cripto: último día", "Sin datos", help="No hay flujos de Farside en la caché.")
    c2.metric("ETFs cripto: últimos 20 días", "Sin datos")
else:
    c1.metric("ETFs cripto: último día", f"${etf.iloc[-1]:,.0f}M", help=f"{etf.index[-1]:%d-%b-%Y}")
    c2.metric("ETFs cripto: últimos 20 días", f"${etf.tail(20).sum():,.0f}M")
if d.stables is None:
    c3.metric("Stablecoins: oferta", "Sin datos", help="No hay datos de DefiLlama en la caché.")
else:
    s = d.stables["oferta_b"]
    c3.metric(
        "Stablecoins: oferta",
        f"${s.iloc[-1]:,.0f}B",
        f"{s.iloc[-1] - s.iloc[-31]:+,.1f}B en 30 días",
    )
ret_mes = (d.indices.iloc[-1] / d.indices.iloc[-22] - 1) * 100
lider = ret_mes.idxmax()
c4.metric("Canasta líder del mes", d.canastas[lider].nombre, f"{ret_mes[lider]:+.1f}%")

nota_actualizacion()

st.divider()
st.subheader("Cómo leer este dashboard")
st.markdown(
    """
**La capitalización no es dinero.** Cuando BTC cae, la mayor parte de la capitalización
perdida no "se va" a otro mercado: desaparece (es una revaluación). Lo único que puede
rotar es el **flujo neto real**: los dólares que salieron de verdad. Por eso aquí se miden
tres cosas:

| Pregunta | Dónde verlo |
|---|---|
| ¿Salió dinero **real** de cripto o se quedó esperando en stablecoins? | **Cripto** |
| ¿Qué canastas suben y cuáles reciben presión compradora? | **Panorama** |
| ¿El interés se está moviendo de un tema a otro (p. ej. cripto → IA)? | **Rotación temática** |

**Flujos reales vs. proxy**
- *Reales*: creaciones/redenciones de ETFs spot de BTC/ETH (Farside), oferta de stablecoins
  (DefiLlama) y, desde que empezaste a actualizar, el AUM diario de los ETFs tradicionales
  (este último se contrasta con Farside y solo se muestra como confiable si coincide).
- *Proxy (presión)*: money flow tipo Chaikin. Mide si el precio cierra en la parte alta o
  baja del día con su volumen. Sirve para comparar canastas sin datos de flujo gratuitos,
  **pero no son dólares**.

Todo indica **rotación probable**, no rastreo literal del mismo dólar.
"""
)
