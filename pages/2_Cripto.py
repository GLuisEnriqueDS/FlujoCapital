"""Cripto: ¿sale dinero real o se queda esperando en stablecoins?"""

import plotly.graph_objects as go
import streamlit as st

from ui.comun import barras_flujo, cargar, estilo, nota_actualizacion, selector_periodo

st.set_page_config(page_title="Cripto · Flujo de Capital", page_icon="🔀", layout="wide")
st.title("Cripto: ¿sale dinero real?")
d = cargar()

ventana = st.sidebar.slider("Ventana de análisis (días)", 5, 60, 20, 5)
desde = selector_periodo("periodo_cripto")

etf = d.etf_cripto
st_ = d.stables

# --- Lectura -----------------------------------------------------------------------------
hay_etf = not etf.empty
flujo_v = etf["total"].tail(ventana).sum() if hay_etf else None
# stablecoins es 24/7: la ventana en días hábiles equivale a ~7/5 días calendario
dias_cal = round(ventana * 7 / 5)
cambio_st = (
    (st_["oferta_b"].iloc[-1] - st_["oferta_b"].iloc[-1 - dias_cal]) * 1e3
    if st_ is not None and len(st_) > dias_cal
    else None
)
btc = d.precios.loc[d.precios["ticker"] == "BTC-USD", "close"]

c1, c2, c3 = st.columns(3)
if len(btc) > dias_cal:
    ret_btc = (btc.iloc[-1] / btc.iloc[-1 - dias_cal] - 1) * 100
    c1.metric(f"BTC {ventana} días", f"${btc.iloc[-1]:,.0f}", f"{ret_btc:+.1f}%")
else:
    c1.metric(f"BTC {ventana} días", "Sin datos")
c2.metric(
    f"ETFs spot BTC+ETH {ventana} días",
    f"${flujo_v:+,.0f}M" if hay_etf else "Sin datos",
    help="Suma de creaciones/redenciones diarias (Farside). Últimos días hábiles.",
)
c3.metric(
    f"Stablecoins {ventana} días",
    f"${cambio_st:+,.0f}M" if cambio_st is not None else "Sin datos",
    help="Cambio en la oferta total de stablecoins en USD (DefiLlama).",
)

if flujo_v is None or cambio_st is None:
    faltan = [
        n
        for n, v in (("flujos de ETFs (Farside)", flujo_v), ("stablecoins (DefiLlama)", cambio_st))
        if v is None
    ]
    st.warning(
        f"Sin lectura automática: faltan datos de {' y '.join(faltan)}. "
        "Corre `.\\run.ps1 actualizar`; si la fuente sigue fallando, usa los gráficos "
        "disponibles abajo."
    )
elif flujo_v < 0 and cambio_st > 0:
    st.info(
        "**Salida de ETFs pero las stablecoins crecen**: parte del capital se queda dentro "
        "de cripto esperando. Más parecido a toma de ganancias/rotación interna que a huida."
    )
elif flujo_v < 0:
    st.info(
        "**Salida de ETFs y stablecoins estancadas o cayendo**: dinero real saliendo del "
        "ecosistema (risk-off cripto). Revisa *Panorama* para ver qué canastas lo reciben."
    )
elif cambio_st > 0:
    st.info("**Entra dinero por ambos lados**: acumulación; capital nuevo llegando a cripto.")
else:
    st.info(
        "**ETFs con entradas, stablecoins sin crecer**: rotación desde stablecoins/cripto "
        "nativo hacia BTC vía ETFs o compras institucionales."
    )

# --- Flujos ETF ---------------------------------------------------------------------------
st.subheader("Flujos diarios de ETFs spot (BTC + ETH)")
if not hay_etf:
    st.info("No hay flujos de ETFs en la caché (Farside no respondió en la última actualización).")
else:
    agrupar = st.segmented_control("Agrupar", ["Diario", "Semanal"], default="Semanal", key="agr")
    serie = etf.loc[etf.index >= desde, "total"]
    if agrupar == "Semanal":
        serie = serie.resample("W-FRI").sum()
    st.plotly_chart(barras_flujo(serie, "Flujo neto"), width="stretch")

c1, c2 = st.columns(2)
with c1:
    st.subheader("Flujo acumulado")
    if hay_etf:
        acum = etf.loc[etf.index >= desde, ["btc", "eth"]].cumsum()
        fig = go.Figure()
        fig.add_scatter(x=acum.index, y=acum["btc"], name="ETFs BTC", line_color="#f47230")
        if "eth" in acum:
            fig.add_scatter(x=acum.index, y=acum["eth"], name="ETFs ETH", line_color="#6a4ce2")
        fig.update_traces(hovertemplate="%{y:,.0f} $M")
        st.plotly_chart(estilo(fig, 340, "$M acumulados en el periodo"), width="stretch")
    else:
        st.caption("Sin datos de Farside.")
with c2:
    st.subheader("Precio BTC (contexto)")
    b = btc.loc[btc.index >= desde]
    fig = go.Figure(
        go.Scatter(
            x=b.index,
            y=b.values,
            name="BTC",
            line_color="#f47230",
            hovertemplate="$%{y:,.0f}<extra></extra>",
        )
    )
    st.plotly_chart(estilo(fig, 340, "USD"), width="stretch")

# --- Stablecoins --------------------------------------------------------------------------
if st_ is not None:
    st.subheader("Stablecoins: el capital que espera dentro de cripto")
    c1, c2 = st.columns(2)
    s = st_.loc[st_.index >= desde]
    with c1:
        fig = go.Figure(
            go.Scatter(
                x=s.index,
                y=s["oferta_b"],
                name="Oferta",
                line_color="#00b894",
                hovertemplate="$%{y:,.1f}B<extra></extra>",
            )
        )
        st.plotly_chart(estilo(fig, 320, "$B"), width="stretch")
    with c2:
        semanal = s["cambio_m"].resample("W-FRI").sum()
        st.plotly_chart(barras_flujo(semanal, "Cambio semanal"), width="stretch")
    st.caption(
        "Crece = se emiten stablecoins (entra dólar fiat a cripto o se vende cripto por "
        "stablecoin). Decrece = se redimen a fiat (el dinero sale del ecosistema)."
    )

# --- Detalle por ETF ----------------------------------------------------------------------
with st.expander("Detalle por ETF (últimos 15 días, $M)"):
    for nombre, df in (("BTC", d.etf_btc), ("ETH", d.etf_eth)):
        if df is not None:
            st.markdown(f"**{nombre}**")
            st.dataframe(
                df.tail(15).sort_index(ascending=False).style.format("{:+,.1f}"), width="stretch"
            )

nota_actualizacion()
st.caption("Fuentes: Farside Investors (flujos ETF), DefiLlama (stablecoins), Yahoo Finance.")
