"""Rotación temática: ¿el interés se mueve de un tema a otro (p. ej. cripto → IA)?"""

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

# --- Índice actual ------------------------------------------------------------------------
k1, k2, k3 = st.columns(3)
k1.metric(
    f"Índice {nombres[origen]} → {nombres[destino]}",
    f"{actual.iloc[-1]:+.0f}",
    f"{actual.iloc[-1] - actual.iloc[-6]:+.0f} vs hace 1 semana",
)
k2.markdown(f"**Lectura**\n\n{indice_rotacion.lectura(actual.iloc[-1])}")
ultimos = comp.drop(columns="indice").iloc[-1].dropna()
etiquetas = {
    "rendimiento": "Rendimiento relativo",
    "presion": "Presión relativa",
    "etf_cripto": "Flujo ETFs cripto",
}
k3.markdown(
    "**Componentes (z-score)**\n\n"
    + "\n".join(f"- {etiquetas.get(k, k)}: {v:+.2f}" for k, v in ultimos.items())
)

st.subheader("Índice de rotación")
serie = actual.loc[actual.index >= desde]
fig = go.Figure(
    go.Scatter(
        x=serie.index,
        y=serie.values,
        name="Índice",
        line_color="#257de0",
        hovertemplate="%{y:+.0f}<extra></extra>",
    )
)
for y, op in ((0, 0.6), (50, 0.25), (-50, 0.25)):
    fig.add_hline(y=y, line_width=1, line_color="gray", opacity=op)
fig.update_yaxes(range=[-100, 100])
st.plotly_chart(
    estilo(fig, 360, f"← hacia {nombres[origen]} · hacia {nombres[destino]} →"), width="stretch"
)
st.caption(
    "+50 o más: rotación fuerte hacia el destino. −50 o menos: hacia el origen. "
    "Es una señal de régimen; no prueba que el mismo dólar pasó de un tema al otro."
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
