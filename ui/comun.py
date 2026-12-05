"""Carga cacheada de datos y estilo común de gráficos para las páginas de Streamlit."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analisis import flujos, fuerza_relativa
from core import cache, config
from fuentes.bolsa import aum

# Diverging: entradas azul / salidas rojo (polos de la paleta de referencia)
AZUL_ENTRADA = "#257de0"
ROJO_SALIDA = "#ec4647"


@dataclass
class Datos:
    canastas: dict
    precios: pd.DataFrame
    dias: pd.DatetimeIndex
    indices: pd.DataFrame
    presion: pd.DataFrame
    etf_btc: pd.DataFrame | None
    etf_eth: pd.DataFrame | None
    etf_cripto: pd.DataFrame
    stables: pd.DataFrame | None
    aum_canasta: pd.DataFrame
    aum_estado: str  # validado / no_validado / sin_control (ver flujos.validar_aum)
    aum_validacion: pd.DataFrame


def _firma() -> tuple:
    """Cambia cuando cambia cualquier archivo de data/raw → invalida la caché."""
    return tuple(sorted((p.name, p.stat().st_mtime) for p in config.DATA_RAW.glob("*.parquet")))


@st.cache_data(show_spinner="Calculando…")
def _cargar(_firma_: tuple, ventana_presion: int) -> Datos | None:
    precios = cache.leer("precios")
    if precios is None:
        return None
    canastas = config.canastas()
    dias = fuerza_relativa.dias_bolsa(precios, config.referencia_calendario())
    cierres = fuerza_relativa.cierres(precios, dias)
    btc, eth = cache.leer("etf_flows_btc"), cache.leer("etf_flows_eth")
    st_raw = cache.leer("stablecoins")
    flujos_aum = aum.flujos_implicitos(cache.leer("aum_fotos"))
    aum_estado, aum_validacion = flujos.validar_aum(flujos_aum, btc, eth)
    return Datos(
        canastas=canastas,
        precios=precios,
        dias=dias,
        indices=fuerza_relativa.indices(cierres, canastas),
        presion=flujos.presion(precios, canastas, dias, ventana_presion),
        etf_btc=btc,
        etf_eth=eth,
        etf_cripto=flujos.etf_cripto(btc, eth),
        stables=None if st_raw is None else flujos.stablecoins_cambio(st_raw["stablecoins_usd"]),
        aum_canasta=flujos.aum_por_canasta(flujos_aum, canastas),
        aum_estado=aum_estado,
        aum_validacion=aum_validacion,
    )


def cargar(ventana_presion: int = 20) -> Datos:
    d = _cargar(_firma(), ventana_presion)
    if d is None:
        st.error(
            "No hay datos todavía. Ejecuta `.\\run.ps1 actualizar` en la carpeta del proyecto."
        )
        st.stop()
    return d


def estilo(fig: go.Figure, alto: int = 380, titulo_y: str | None = None) -> go.Figure:
    fig.update_layout(
        height=alto,
        margin=dict(l=8, r=8, t=36, b=8),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        yaxis_title=titulo_y,
    )
    fig.update_traces(selector=dict(type="scatter"), line_width=2)
    fig.update_xaxes(showgrid=False)
    return fig


def barras_flujo(serie: pd.Series, nombre: str, unidad: str = "$M") -> go.Figure:
    colores = [AZUL_ENTRADA if v >= 0 else ROJO_SALIDA for v in serie.fillna(0)]
    fig = go.Figure(
        go.Bar(
            x=serie.index,
            y=serie.values,
            marker_color=colores,
            name=nombre,
            hovertemplate=f"%{{x|%d %b %Y}}<br>{nombre}: %{{y:,.0f}} {unidad}<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.15)
    return estilo(fig, titulo_y=unidad)


def selector_periodo(clave: str, defecto: str = "1 año") -> pd.Timestamp:
    opciones = {"3 meses": 63, "6 meses": 126, "1 año": 252, "2 años": 504, "Todo": None}
    elegido = st.segmented_control("Periodo", list(opciones), default=defecto, key=clave)
    n = opciones.get(elegido or defecto)
    hoy = pd.Timestamp.today().normalize()
    return pd.Timestamp("1900-01-01") if n is None else hoy - pd.tseries.offsets.BDay(n)


def nota_actualizacion() -> None:
    fecha = cache.actualizado("precios")
    if fecha:
        st.caption(
            f"Datos actualizados: {fecha:%d-%b-%Y %H:%M}. Para refrescar: `.\\run.ps1 actualizar`."
        )
