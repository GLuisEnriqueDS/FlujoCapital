"""Radar de destinos: ¿qué activos concretos están recibiendo el capital que sale de un tema?"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analisis import radar
from ui.comun import AZUL_ENTRADA, ROJO_SALIDA, cargar, estilo, nota_actualizacion

st.set_page_config(page_title="Radar · Flujo de Capital", page_icon="🔀", layout="wide")
st.title("Radar de destinos: ¿a dónde va el dinero?")
st.caption(
    "Baja del nivel de mercado al de activo individual: qué acciones, ETFs o criptos muestran "
    "señales de estar recibiendo el capital que sale del tema de origen."
)

ventana = st.sidebar.slider("Ventana (días hábiles)", 5, 60, 20, 5)
d = cargar(ventana)
nombres = {k: c.nombre for k, c in d.canastas.items()}
claves = list(d.indices.columns)
defecto = claves.index("cripto") if "cripto" in claves else 0
origen = st.selectbox(
    "Tema de origen (de dónde sale el dinero)", claves, defecto, format_func=nombres.get
)

# Flujos reales por activo: solo fuentes confiables (Farside). El AUM de Yahoo aún no entra.
flujos_reales = {}
if not d.etf_cripto.empty:
    flujos_reales["BTC-USD"] = d.etf_cripto["btc"]
    if "eth" in d.etf_cripto:
        flujos_reales["ETH-USD"] = d.etf_cripto["eth"]

tabla = radar.evaluar(d.precios, d.indices, d.canastas, d.dias, origen, ventana, flujos_reales)

# --- ¿El origen está perdiendo capital? ---------------------------------------------------
idx = d.indices[origen]
ret_origen = (idx.iloc[-1] / idx.iloc[-1 - ventana] - 1) * 100
pres_origen = d.presion[origen].iloc[-1] if origen in d.presion else float("nan")
c1, c2, c3 = st.columns(3)
c1.metric(f"{nombres[origen]} · {ventana} días", f"{ret_origen:+.1f}%")
c2.metric("Presión del origen", f"{pres_origen:+.2f}" if pd.notna(pres_origen) else "Sin datos")
if origen == "cripto" and not d.etf_cripto.empty:
    c3.metric("ETFs spot BTC+ETH", f"${d.etf_cripto['total'].tail(ventana).sum():+,.0f}M")
pierde = ret_origen < 0 and (pd.isna(pres_origen) or pres_origen < 0)
if pierde:
    st.warning(
        f"**{nombres[origen]} está perdiendo capital** (cae con presión vendedora). Abajo, los "
        "activos que podrían estar recibiéndolo."
    )
else:
    st.info(
        f"{nombres[origen]} no muestra una salida clara de capital en esta ventana: el radar "
        "sigue mostrando quién sube con evidencia, pero no hay una salida que explicar."
    )

if tabla.empty:
    st.warning("No hay activos con datos suficientes fuera del origen.")
    st.stop()

conteo = tabla["veredicto"].value_counts()
st.markdown(
    f"**{conteo.get(radar.DESTINO_PROBABLE, 0)}** destinos probables · "
    f"**{conteo.get(radar.DEBIL, 0)}** débiles · "
    f"**{conteo.get(radar.NO_ABSORBE, 0)}** no absorben (caen) — de {len(tabla)} activos."
)

# --- Mapa: rendimiento vs presión ---------------------------------------------------------
ESTILO_VEREDICTO = {
    radar.DESTINO_PROBABLE: (AZUL_ENTRADA, "circle"),
    radar.DEBIL: ("#9aa0a6", "diamond"),
    radar.NO_ABSORBE: (ROJO_SALIDA, "x"),
}
st.subheader("Mapa de candidatos")
fig = go.Figure()
for veredicto, (color, simbolo) in ESTILO_VEREDICTO.items():
    t = tabla[tabla["veredicto"] == veredicto]
    if t.empty:
        continue
    fig.add_scatter(
        x=t["ret_pct"],
        y=t["presion"],
        mode="markers+text" if veredicto != radar.NO_ABSORBE else "markers",
        text=t.index,
        textposition="top center",
        name=veredicto,
        marker=dict(color=color, symbol=simbolo, size=11, line=dict(width=1, color="white")),
        customdata=t[["nombre_canasta", "confirmacion"]],
        hovertemplate="<b>%{text}</b> (%{customdata[0]})<br>Rendimiento: %{x:+.1f}%"
        "<br>Presión: %{y:+.2f}<br>Confirmación: %{customdata[1]:.0%}<extra></extra>",
    )
fig.add_vline(x=0, line_width=1, line_color="gray", opacity=0.6)
fig.add_hline(y=radar.UMBRAL_PRESION, line_width=1, line_dash="dot", line_color="gray")
fig.add_hline(y=0, line_width=1, line_color="gray", opacity=0.4)
fig.update_layout(hovermode="closest", xaxis_title=f"Rendimiento {ventana} días (%)")
st.plotly_chart(estilo(fig, 460, "Presión compradora"), width="stretch")
st.caption(
    "Arriba a la derecha = sube y cierra comprando (candidato fuerte). La línea punteada es el "
    f"umbral de presión (+{radar.UMBRAL_PRESION}). A la izquierda de cero el activo cae: aunque "
    "caiga menos que el origen, no está recibiendo dinero."
)

# --- Ranking ------------------------------------------------------------------------------
st.subheader("Ranking")
vista = tabla.assign(
    chequeos=tabla.apply(
        lambda r: " ".join(
            "✅" if r[c] == 1 else "❌" if r[c] == 0 else "·" for c in radar.CHEQUEOS
        ),
        axis=1,
    )
)[
    [
        "nombre_canasta",
        "veredicto",
        "nivel",
        "ret_pct",
        "rel_origen_pct",
        "presion",
        "corr_antes",
        "corr_hoy",
        "vol_rel",
        "flujo_real_m",
        "chequeos",
    ]
].rename(
    columns={
        "nombre_canasta": "Canasta",
        "veredicto": "Veredicto",
        "nivel": "Nivel",
        "ret_pct": "Rend. %",
        "rel_origen_pct": "vs origen (pp)",
        "presion": "Presión",
        "corr_antes": "ρ antes",
        "corr_hoy": "ρ hoy",
        "vol_rel": "Volumen ×",
        "flujo_real_m": "Flujo real $M",
        "chequeos": "Sube · Presión · Desacople · Flujo",
    }
)
st.dataframe(
    vista.style.format(
        {
            "Rend. %": "{:+.1f}",
            "vs origen (pp)": "{:+.1f}",
            "Presión": "{:+.2f}",
            "ρ antes": "{:+.2f}",
            "ρ hoy": "{:+.2f}",
            "Volumen ×": "{:.2f}",
            "Flujo real $M": "{:+,.0f}",
        },
        na_rep="—",
    ),
    width="stretch",
    height=min(38 * (len(vista) + 1), 600),
)
st.caption(
    "**Chequeos** (✅ cumple · ❌ no cumple · · sin dato): sube en valor absoluto; presión "
    f"compradora ≥ +{radar.UMBRAL_PRESION}; su correlación con el origen baja (ρ hoy < ρ antes, "
    "60 días); flujo real positivo en dólares (hoy solo BTC y ETH vía ETFs de Farside). "
    "**Destino probable** = sube y cumple al menos 2/3 de los chequeos disponibles. **Nivel** de "
    "evidencia: 1 flujo real, 2 presión, 3 solo precio. **Volumen ×** = volumen en dólares de la "
    "ventana frente a los 60 días previos (>1 = más actividad de lo normal)."
)
st.info(
    "Cómo leerlo: es una lista de **candidatos**, no una prueba de que el mismo dólar pasó del "
    "origen a ese activo. Los activos de efectivo (T-bills) suben casi siempre un poco y su "
    "presión es poco informativa: que aparezcan como destino es normal en un risk-off. Un "
    "destino es más creíble si varios activos de la misma canasta coinciden y si el volumen "
    "crece (Volumen × > 1)."
)

nota_actualizacion()
