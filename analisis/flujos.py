"""Flujos de capital: reales (ETFs cripto, stablecoins, AUM) y proxy (money flow por volumen).

Reales  = dólares que entraron/salieron de verdad de un vehículo.
Proxy   = presión compradora/vendedora inferida de dónde cierra el precio con su volumen.
          Sirve para comparar canastas que no tienen flujos reales gratuitos; NO son dólares.
"""

from __future__ import annotations

from dataclasses import dataclass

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


def _mf_dv(precios: pd.DataFrame, dias: pd.DatetimeIndex) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Money flow y volumen en dólares diarios por ticker (fecha × ticker), con lo operado en
    fin de semana (cripto) sumado al siguiente día de bolsa."""
    mf, dv = {}, {}
    for tk, d in precios.groupby("ticker"):
        diario = money_flow_diario(d)
        mf[tk] = acumular_a_dias_bolsa(diario["money_flow"], dias)
        dv[tk] = acumular_a_dias_bolsa(diario["dollar_volume"], dias)
    return pd.DataFrame(mf), pd.DataFrame(dv)


def presion_por_ticker(
    precios: pd.DataFrame, dias: pd.DatetimeIndex, ventana: int = 20
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Presión compradora móvil por activo individual en [-1, 1] y su volumen diario en
    dólares (ambos fecha × ticker)."""
    mf, dv = _mf_dv(precios, dias)
    den = dv.rolling(ventana).sum()
    return mf.rolling(ventana).sum() / den.where(den > 0), dv


def presion(
    precios: pd.DataFrame, canastas: dict[str, Canasta], dias: pd.DatetimeIndex, ventana: int = 20
) -> pd.DataFrame:
    """Presión compradora por canasta en [-1, 1] (Chaikin Money Flow ponderado por volumen $).

    > 0: el dinero cierra comprando (precio cierra en la parte alta del rango con volumen).
    < 0: el dinero cierra vendiendo.
    """
    mf, dv = _mf_dv(precios, dias)
    out = {}
    for k, c in canastas.items():
        cols = [t for t in c.tickers if t in mf.columns]
        if not cols:
            continue
        num = mf[cols].sum(axis=1).rolling(ventana).sum()
        den = dv[cols].sum(axis=1).rolling(ventana).sum()
        out[k] = num / den.where(den > 0)
    return pd.DataFrame(out)


UMBRAL_ETF_M_POR_DIA = 25.0  # $M por día hábil: flujos de ETFs menores son ruido
UMBRAL_STABLES_REL = 0.005  # 0.5% de la oferta de stablecoins en la ventana

_LECTURAS_CRIPTO = {
    ("sale", "crece"): "**Salida de ETFs pero las stablecoins crecen**: parte del capital se "
    "queda dentro de cripto esperando. Más parecido a toma de ganancias o rotación interna que "
    "a huida.",
    ("sale", "estable"): "**Salida de ETFs con stablecoins estables**: sale dinero institucional; "
    "el lado cripto nativo no se mueve. Vigila si las stablecoins empiezan a caer.",
    ("sale", "cae"): "**Salida de ETFs y stablecoins cayendo**: dinero real saliendo del "
    "ecosistema por ambos lados (risk-off cripto). Revisa *Panorama* para ver qué canastas lo "
    "reciben.",
    ("neutral", "crece"): "**Stablecoins crecen sin movimiento en ETFs**: llega capital por el "
    "lado cripto nativo, todavía sin desplegarse.",
    ("neutral", "estable"): "**Sin señal**: flujos de ETFs y stablecoins dentro del rango normal.",
    ("neutral", "cae"): "**Stablecoins se redimen sin movimiento en ETFs**: sale dinero por el "
    "lado cripto nativo, no por el institucional.",
    ("entra", "crece"): "**Entra dinero por ambos lados**: acumulación; capital nuevo llegando "
    "a cripto.",
    ("entra", "estable"): "**Entradas en ETFs con stablecoins estables**: compras "
    "institucionales; el lado cripto nativo no se mueve.",
    ("entra", "cae"): "**ETFs con entradas, stablecoins cayendo**: rotación desde stablecoins o "
    "cripto nativo hacia BTC/ETH vía ETFs.",
}


@dataclass(frozen=True)
class LecturaCripto:
    etf: str  # sale / neutral / entra
    stablecoins: str  # cae / estable / crece
    mensaje: str
    umbral_etf_m: float
    umbral_stables_m: float


def clasificar_cripto(
    flujo_etf_m: float, cambio_st_m: float, oferta_st_m: float, ventana: int
) -> LecturaCripto:
    """Lectura automática de la página Cripto con umbrales mínimos, para que un cambio
    trivial no cuente igual que uno grande.

    ETFs: 'sale' / 'entra' solo si |flujo| supera UMBRAL_ETF_M_POR_DIA × ventana.
    Stablecoins: 'cae' / 'crece' solo si |cambio| supera UMBRAL_STABLES_REL × oferta.
    """
    u_etf = UMBRAL_ETF_M_POR_DIA * ventana
    u_st = UMBRAL_STABLES_REL * oferta_st_m
    etf = "sale" if flujo_etf_m < -u_etf else "entra" if flujo_etf_m > u_etf else "neutral"
    st_ = "cae" if cambio_st_m < -u_st else "crece" if cambio_st_m > u_st else "estable"
    return LecturaCripto(etf, st_, _LECTURAS_CRIPTO[(etf, st_)], u_etf, u_st)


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
