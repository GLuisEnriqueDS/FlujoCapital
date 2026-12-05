"""Panorama: qué canastas suben y cuáles reciben presión compradora."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analisis.fuerza_relativa import rebase, retornos_ventanas
from ui.comun import AZUL_ENTRADA, ROJO_SALIDA, cargar, estilo, nota_actualizacion, selector_periodo

st.set_page_config(page_title="Panorama · Flujo de Capital", page_icon="🔀", layout="wide")
st.title("Panorama")
st.caption("¿Qué canastas ganan y hacia cuáles se inclina la presión compradora?")

ventana = st.sidebar.slider("Ventana de presión (días hábiles)", 5, 60, 20, 5)
d = cargar(ventana)
nombres = {k: c.nombre for k, c in d.canastas.items()}
colores = {k: c.color for k, c in d.canastas.items()}

# --- Tabla resumen ------------------------------------------------------------------------
tabla = retornos_ventanas(d.indices)
tabla[f"Presión {ventana}d"] = d.presion.iloc[-1].reindex(tabla.index)
tabla.index = [nombres[k] for k in tabla.index]
tabla = tabla.sort_values("1 mes", ascending=False)
st.subheader("Rendimiento por canasta (%) y presión actual")
st.dataframe(
    tabla.style.format("{:+.1f}", subset=[c for c in tabla.columns if "Presión" not in c])
    .format("{:+.2f}", subset=[f"Presión {ventana}d"])
    .background_gradient(
        cmap="RdBu", vmin=-15, vmax=15, subset=[c for c in tabla.columns if "Presión" not in c]
    )
    .background_gradient(cmap="RdBu", vmin=-0.3, vmax=0.3, subset=[f"Presión {ventana}d"]),
    width="stretch",
)
st.caption(
    "Presión: de −1 (todo el volumen cierra vendiendo) a +1 (cierra comprando). "
    "Sobre ±0.1 ya es notable."
)

# --- Evolución --------------------------------------------------------------------------
st.subheader("Evolución relativa (base 100)")
sel = st.multiselect(
    "Canastas", list(nombres), default=["cripto", "ia", "oro", "cash"], format_func=nombres.get
)
desde = selector_periodo("periodo_panorama")
if sel:
    base = rebase(d.indices[sel], max(desde, d.indices.index[0]))
    fig = go.Figure()
    for k in sel:
        fig.add_scatter(
            x=base.index,
            y=base[k],
            name=nombres[k],
            line_color=colores[k],
            hovertemplate=f"{nombres[k]}: %{{y:.1f}}<extra></extra>",
        )
    fig.add_hline(y=100, line_width=1, line_color="gray", opacity=0.5)
    st.plotly_chart(estilo(fig, 420, "Índice (100 = inicio)"), width="stretch")

# --- Presión en el tiempo ---------------------------------------------------------------
c1, c2 = st.columns([1, 2])
with c1:
    st.subheader("Presión actual")
    p = d.presion.iloc[-1].dropna().sort_values()
    fig = go.Figure(
        go.Bar(
            x=p.values,
            y=[nombres[k] for k in p.index],
            orientation="h",
            marker_color=[AZUL_ENTRADA if v >= 0 else ROJO_SALIDA for v in p.values],
            hovertemplate="%{y}: %{x:+.2f}<extra></extra>",
        )
    )
    fig.add_vline(x=0, line_width=1, line_color="gray")
    st.plotly_chart(estilo(fig, 360), width="stretch")
with c2:
    st.subheader("Presión en el tiempo")
    pp = d.presion.loc[d.presion.index >= desde, sel] if sel else pd.DataFrame()
    fig = go.Figure()
    for k in pp.columns:
        fig.add_scatter(
            x=pp.index,
            y=pp[k],
            name=nombres[k],
            line_color=colores[k],
            hovertemplate=f"{nombres[k]}: %{{y:+.2f}}<extra></extra>",
        )
    fig.add_hline(y=0, line_width=1, line_color="gray", opacity=0.5)
    st.plotly_chart(estilo(fig, 360, f"Presión {ventana}d"), width="stretch")

# --- Flujos reales por AUM --------------------------------------------------------------
st.subheader("Flujos reales en ETFs tradicionales (AUM)")
if d.aum_canasta.empty:
    st.info(
        "El histórico de AUM se construye desde hoy: cada `.\\run.ps1 actualizar` guarda "
        "una foto diaria. A partir de la segunda foto aparecerán aquí los flujos reales "
        "(en $M) de oro, bonos, cash, IA y acciones."
    )
else:
    t = d.aum_canasta.rename(columns=nombres).sort_index(ascending=False)
    tabla_aum = t.style.format("{:+,.0f}")
    validacion = d.aum_validacion.rename(
        columns={
            "fecha": "Fecha",
            "ticker": "ETF",
            "implicito_m": "Implícito por AUM ($M)",
            "farside_m": "Real Farside ($M)",
            "ok": "Coincide",
        }
    )
    if d.aum_estado == "validado":
        st.dataframe(tabla_aum, width="stretch")
        st.caption(
            "Validado: en el último tramo, el flujo implícito de los ETFs cripto coincide con "
            "el flujo real de Farside."
        )
    else:
        if d.aum_estado == "no_validado":
            st.warning(
                "**Flujos de AUM no validados.** En los ETFs que se pueden contrastar con "
                "Farside, el flujo implícito no coincide con el real. El AUM de Yahoo "
                "(`totalAssets`) llega con días de atraso y la fórmula convierte ese atraso en "
                "flujos falsos. No uses estas cifras para sacar conclusiones."
            )
        else:
            st.info(
                "**Flujos de AUM sin validar.** Todavía no hay un tramo con ETFs cripto en el "
                "que se pueda comparar el flujo implícito con el real de Farside."
            )
        if not validacion.empty:
            st.dataframe(validacion.set_index(["Fecha", "ETF"]), width="stretch")
        with st.expander("Ver los flujos por canasta de todas formas (no confiables)"):
            st.dataframe(tabla_aum, width="stretch")

nota_actualizacion()
