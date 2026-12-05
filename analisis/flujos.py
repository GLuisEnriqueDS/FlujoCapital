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
    """Flujo diario neto ($M) de ETFs spot: columnas btc, eth, total. Sin datos de Farside
    devuelve una tabla vacía con índice de fechas, para que las páginas puedan filtrarla."""
    partes = {}
    if btc is not None:
        partes["btc"] = btc["Total"]
    if eth is not None:
        partes["eth"] = eth["Total"]
    if not partes:
        return pd.DataFrame(
            columns=["btc", "eth", "total"], index=pd.DatetimeIndex([]), dtype=float
        )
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


TOLERANCIA_ABS_M = 50.0  # $M: diferencias menores se consideran ruido de redondeo/horario
TOLERANCIA_REL = 0.25  # o hasta 25% del flujo real


def validar_aum(
    flujos_aum: pd.DataFrame, btc: pd.DataFrame | None, eth: pd.DataFrame | None
) -> tuple[str, pd.DataFrame]:
    """Compara el flujo implícito por AUM con el flujo real de Farside en los ETFs que tienen
    ambos datos (IBIT, FBTC, ETHA…), en el mismo tramo (fecha_previa, fecha].

    Devuelve (estado, tabla). Estado según el tramo más reciente con control:
      'validado'     todos los ETFs de control coinciden dentro de la tolerancia
      'no_validado'  alguno no coincide: los flujos de AUM no son confiables
      'sin_control'  no hay ETFs con ambos datos para comparar
    """
    columnas = ["fecha", "ticker", "implicito_m", "farside_m", "ok"]
    vacia = pd.DataFrame(columns=columnas)
    fuentes = [d for d in (btc, eth) if d is not None]
    if flujos_aum.empty or not fuentes or "fecha_previa" not in flujos_aum:
        return "sin_control", vacia
    farside = pd.concat(fuentes, axis=1)
    filas = []
    for r in flujos_aum.itertuples():
        if r.ticker not in farside.columns or r.ticker == "Total":
            continue
        tramo = farside.loc[(farside.index > r.fecha_previa) & (farside.index <= r.fecha), r.ticker]
        if tramo.empty:
            continue
        implicito, real = r.flujo / 1e6, float(tramo.sum())
        ok = abs(implicito - real) <= max(TOLERANCIA_ABS_M, TOLERANCIA_REL * abs(real))
        filas.append([r.fecha, r.ticker, round(implicito), round(real), ok])
    if not filas:
        return "sin_control", vacia
    tabla = pd.DataFrame(filas, columns=columnas).sort_values(["fecha", "ticker"])
    ultimo = tabla[tabla["fecha"] == tabla["fecha"].max()]
    return ("validado" if ultimo["ok"].all() else "no_validado"), tabla.reset_index(drop=True)


def aum_por_canasta(flujos_aum: pd.DataFrame, canastas: dict[str, Canasta]) -> pd.DataFrame:
    """Suma de flujos implícitos de AUM ($M) por canasta y fecha."""
    if flujos_aum.empty:
        return pd.DataFrame()
    mapa = {tk: k for k, c in canastas.items() for tk in c.etfs}
    f = flujos_aum.assign(canasta=flujos_aum["ticker"].map(mapa)).dropna(subset=["canasta"])
    return f.pivot_table(index="fecha", columns="canasta", values="flujo", aggfunc="sum") / 1e6
