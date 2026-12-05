"""Rotación temática: ¿el interés se mueve de un tema a otro (p. ej. cripto → IA)?"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analisis import indice_rotacion
from analisis.fuerza_relativa import ratio
from core.metricas import correlacion_movil
from ui.comun import cargar, estilo, nota_actualizacion, selector_periodo

st.set_page_config(page_title="Rotación · Flujo de Capital", page_icon="🔀", layout="wide")
st.title("Rotación temática")
st.caption("¿El capital especulativo se está moviendo de un tema a otro?")

ventana = st.sidebar.slider("Ventana (días hábiles)", 5, 60, 20, 5)
d = cargar(ventana)
nombres = {k: c.nombre for k, c in d.canastas.items()}
claves = list(d.indices.columns)

c1, c2 = st.columns(2)
origen = c1.selectbox("Desde", claves, index=claves.index("cripto"), format_func=nombres.get)
destino_def = "ia" if origen != "ia" else "cripto"
destino = c2.selectbox(
    "Hacia",
    [k for k in claves if k != origen],
    index=[k for k in claves if k != origen].index(destino_def),
    format_func=nombres.get,
)
desde = selector_periodo("periodo_rot")

comp = indice_rotacion.calcular(
    d.indices,
    d.presion,
    origen,
    destino,
    ventana,
    d.etf_cripto["total"] if not d.etf_cripto.empty else None,
)
actual = comp["indice"].dropna()
ultimo = comp.iloc[-1]
receptor = destino if ultimo["relativo"] >= 0 else origen

# --- Índice actual ------------------------------------------------------------------------
k1, k2, k3 = st.columns(3)
k1.metric(
    f"Índice {nombres[origen]} → {nombres[destino]}",
    f"{actual.iloc[-1]:+.0f}",
    f"{actual.iloc[-1] - actual.iloc[-6]:+.0f} vs hace 1 semana",
)
k1.caption(
    f"Relativo {ultimo['relativo']:+.0f} × confirmación {ultimo['confirmacion']:.0%}. "
    "El relativo solo dice quién le gana a quién."
)
k2.markdown(f"**Lectura**\n\n{indice_rotacion.lectura(actual.iloc[-1])}")
k2.markdown(
    f"**¿{nombres[receptor]} está absorbiendo capital?**\n\n"
    + "\n".join(
        f"- {'✅' if ultimo[c] == 1 else '❌'} {texto}"
        for c, texto in indice_rotacion.CONFIRMACIONES.items()
        if c in comp and pd.notna(ultimo[c])
    )
)
k3.markdown(
    "**Componentes del relativo (z-score)**\n\n"
    + "\n".join(
        f"- {texto}: {ultimo[c]:+.2f}"
        for c, texto in indice_rotacion.COMPONENTES.items()
        if c in comp and pd.notna(ultimo[c])
    )
)

st.subheader("Índice de rotación")
tramo = comp.loc[comp.index >= desde]
fig = go.Figure()
fig.add_scatter(
    x=tramo.index,
    y=tramo["relativo"],
    name="Relativo (sin confirmar)",
    line=dict(color="gray", dash="dot", width=1.5),
    hovertemplate="Relativo: %{y:+.0f}<extra></extra>",
)
fig.add_scatter(
    x=tramo.index,
    y=tramo["indice"],
    name="Índice confirmado",
    line_color="#257de0",
    hovertemplate="Índice: %{y:+.0f}<extra></extra>",
)
for y, op in ((0, 0.6), (50, 0.25), (-50, 0.25)):
    fig.add_hline(y=y, line_width=1, line_color="gray", opacity=op)
fig.update_yaxes(range=[-100, 100])
st.plotly_chart(
    estilo(fig, 360, f"← hacia {nombres[origen]} · hacia {nombres[destino]} →"), width="stretch"
)
st.caption(
    "Índice = relativo × confirmación. La confirmación es la fracción de chequeos que cumple el "
    "tema receptor: que suba en valor absoluto, que tenga presión compradora propia y que se "
    "desacople del otro tema. Si las dos canastas caen, la que cae menos no cuenta como destino. "
    "+50 o más: rotación fuerte hacia el destino; −50 o menos: hacia el origen. Es una señal de "
    "régimen; no prueba que el mismo dólar pasó de un tema al otro."
)

# --- Ratio y correlación ------------------------------------------------------------------
c1, c2 = st.columns(2)
with c1:
    st.subheader(f"Ratio {nombres[destino]} / {nombres[origen]}")
    r = ratio(d.indices, destino, origen)
    r = r.loc[r.index >= desde]
    r = 100 * r / r.iloc[0]
    fig = go.Figure(
        go.Scatter(
            x=r.index,
            y=r.values,
            name="Ratio",
            line_color=d.canastas[destino].color,
            hovertemplate="%{y:.1f}<extra></extra>",
        )
    )
    fig.add_hline(y=100, line_width=1, line_color="gray", opacity=0.5)
    st.plotly_chart(estilo(fig, 320, "Base 100"), width="stretch")
    st.caption(f"Sube = {nombres[destino]} le gana a {nombres[origen]}.")
with c2:
    st.subheader("Correlación móvil (60 días)")
    rets = d.indices.pct_change()
    corr = correlacion_movil(rets[origen], rets[destino], 60)
    corr = corr.loc[corr.index >= desde]
    fig = go.Figure(
        go.Scatter(
            x=corr.index,
            y=corr.values,
            name="Correlación",
            line_color="#6a4ce2",
            hovertemplate="%{y:+.2f}<extra></extra>",
        )
    )
    fig.add_hline(y=0, line_width=1, line_color="gray", opacity=0.5)
    fig.update_yaxes(range=[-1, 1])
    st.plotly_chart(estilo(fig, 320, "ρ"), width="stretch")
    st.caption(
        "Alta = se mueven juntos (mismo apetito de riesgo). Si cae mientras el ratio se "
        "dispara, los temas se están desacoplando: compiten por el capital."
    )

# --- Puente: mineras que pasan a IA ------------------------------------------------------
if "puente" in d.indices and "cripto" in d.indices:
    st.subheader("Termómetro puente: mineras de BTC que se reconvierten a IA")
    r = ratio(d.indices, "puente", "cripto")
    r = r.loc[r.index >= desde]
    r = 100 * r / r.iloc[0]
    fig = go.Figure(
        go.Scatter(
            x=r.index,
            y=r.values,
            name="Mineras / Cripto",
            line_color=d.canastas["puente"].color,
            hovertemplate="%{y:.1f}<extra></extra>",
        )
    )
    fig.add_hline(y=100, line_width=1, line_color="gray", opacity=0.5)
    st.plotly_chart(estilo(fig, 300, "Base 100"), width="stretch")
    st.caption(
        "Si las mineras le ganan a BTC, el mercado las está valorando como empresas de "
        "infraestructura de IA más que como apuestas a cripto."
    )

nota_actualizacion()
