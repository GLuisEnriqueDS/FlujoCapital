"""Índices de canasta, rendimiento relativo y ratios entre temas."""

from __future__ import annotations

import numpy as np
import pandas as pd

from core.config import Canasta
from core.fechas import alinear

VENTANAS = {"1 semana": 5, "1 mes": 21, "3 meses": 63, "6 meses": 126, "1 año": 252}


def dias_bolsa(precios: pd.DataFrame, referencia: str) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(
        precios.loc[precios["ticker"] == referencia].index.unique()
    ).sort_values()


def cierres(precios: pd.DataFrame, dias: pd.DatetimeIndex) -> pd.DataFrame:
    """Tabla ancha fecha × ticker, alineada a días hábiles de bolsa."""
    ancho = precios.pivot_table(index=precios.index, columns="ticker", values="close")
    return alinear(ancho, dias)


def indice_canasta(cierres_: pd.DataFrame, tickers: tuple[str, ...]) -> pd.Series:
    """Índice equiponderado base 100 (promedio de retornos diarios de los tickers disponibles)."""
    cols = [t for t in tickers if t in cierres_.columns]
    if not cols:
        return pd.Series(dtype=float)
    ret = cierres_[cols].pct_change(fill_method=None).mean(axis=1, skipna=True).fillna(0)
    return 100 * (1 + ret).cumprod()


def indices(cierres_: pd.DataFrame, canastas: dict[str, Canasta]) -> pd.DataFrame:
    out = {k: indice_canasta(cierres_, c.tickers) for k, c in canastas.items()}
    return pd.DataFrame({k: v for k, v in out.items() if not v.empty})


def retornos_ventanas(indices_: pd.DataFrame, ventanas: dict[str, int] = VENTANAS) -> pd.DataFrame:
    """Retorno (%) de cada canasta en cada ventana, terminando en el último día."""
    return pd.DataFrame(
        {
            nombre: (indices_.iloc[-1] / indices_.iloc[-1 - n] - 1) * 100
            for nombre, n in ventanas.items()
            if len(indices_) > n
        }
    )


def rebase(indices_: pd.DataFrame, desde: pd.Timestamp) -> pd.DataFrame:
    tramo = indices_.loc[indices_.index >= desde]
    return 100 * tramo / tramo.iloc[0]


def ratio(indices_: pd.DataFrame, a: str, b: str) -> pd.Series:
    """a / b. Si sube, a le gana a b."""
    return indices_[a] / indices_[b]


def retorno_relativo_log(indices_: pd.DataFrame, desde: str, hacia: str, n: int) -> pd.Series:
    """log-retorno de 'hacia' menos el de 'desde' en n días. Positivo = 'hacia' gana."""
    lr = np.log(indices_)
    return lr[hacia].diff(n) - lr[desde].diff(n)
