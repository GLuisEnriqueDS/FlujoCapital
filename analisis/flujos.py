"""Flujos de capital: reales (ETFs cripto, stablecoins, AUM) y proxy (money flow por volumen).

Reales  = dólares que entraron/salieron de verdad de un vehículo.
Proxy   = presión compradora/vendedora inferida de dónde cierra el precio con su volumen.
          Sirve para comparar canastas que no tienen flujos reales gratuitos; NO son dólares.
"""

from __future__ import annotations

import pandas as pd

from core.config import Canasta
from core.fechas import acumular_a_dias_bolsa
from core.metricas import money_flow_diario


def etf_cripto(btc: pd.DataFrame | None, eth: pd.DataFrame | None) -> pd.DataFrame:
    """Flujo diario neto ($M) de ETFs spot: columnas btc, eth, total."""
    partes = {}
    if btc is not None:
        partes["btc"] = btc["Total"]
    if eth is not None:
        partes["eth"] = eth["Total"]
    df = pd.DataFrame(partes).fillna(0.0)
    df["total"] = df.sum(axis=1)
    return df


def stablecoins_cambio(s: pd.Series) -> pd.DataFrame:
    """Oferta ($B) y cambio diario ($M) de stablecoins."""
    return pd.DataFrame({"oferta_b": s / 1e9, "cambio_m": s.diff() / 1e6})


def presion(
    precios: pd.DataFrame, canastas: dict[str, Canasta], dias: pd.DatetimeIndex, ventana: int = 20
) -> pd.DataFrame:
    """Presión compradora por canasta en [-1, 1] (Chaikin Money Flow ponderado por volumen $).

    > 0: el dinero cierra comprando (precio cierra en la parte alta del rango con volumen).
    < 0: el dinero cierra vendiendo.
    """
    mf, dv = {}, {}
    for tk, d in precios.groupby("ticker"):
        diario = money_flow_diario(d)
        mf[tk] = acumular_a_dias_bolsa(diario["money_flow"], dias)
        dv[tk] = acumular_a_dias_bolsa(diario["dollar_volume"], dias)
    mf, dv = pd.DataFrame(mf), pd.DataFrame(dv)
    out = {}
    for k, c in canastas.items():
        cols = [t for t in c.tickers if t in mf.columns]
        if not cols:
            continue
        num = mf[cols].sum(axis=1).rolling(ventana).sum()
        den = dv[cols].sum(axis=1).rolling(ventana).sum()
        out[k] = num / den.where(den > 0)
    return pd.DataFrame(out)


def aum_por_canasta(flujos_aum: pd.DataFrame, canastas: dict[str, Canasta]) -> pd.DataFrame:
    """Suma de flujos implícitos de AUM ($M) por canasta y fecha."""
    if flujos_aum.empty:
        return pd.DataFrame()
    mapa = {tk: k for k, c in canastas.items() for tk in c.etfs}
    f = flujos_aum.assign(canasta=flujos_aum["ticker"].map(mapa)).dropna(subset=["canasta"])
    return f.pivot_table(index="fecha", columns="canasta", values="flujo", aggfunc="sum") / 1e6
