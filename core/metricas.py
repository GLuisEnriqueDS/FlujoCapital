"""Métricas genéricas: z-score, correlación móvil, money flow (proxy de presión compradora)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def zscore(s: pd.Series, ventana: int = 252, minimo: int = 60) -> pd.Series:
    """Z-score móvil: cuántas desviaciones estándar está el valor de su media reciente."""
    media = s.rolling(ventana, min_periods=minimo).mean()
    desv = s.rolling(ventana, min_periods=minimo).std()
    return (s - media) / desv.replace(0, np.nan)


def correlacion_movil(a: pd.Series, b: pd.Series, ventana: int = 60) -> pd.Series:
    return a.rolling(ventana, min_periods=ventana // 2).corr(b)


def money_flow_diario(ohlcv: pd.DataFrame) -> pd.DataFrame:
    """Money flow tipo Chaikin por fila.

    CLV = ((close-low) - (high-close)) / (high-low), en [-1, 1]:
    +1 si cierra en el máximo del día (compradores mandan), -1 si cierra en el mínimo.
    money_flow = CLV × volumen en dólares.
    Requiere columnas open/high/low/close/volume. Devuelve dollar_volume y money_flow.
    """
    rango = (ohlcv["high"] - ohlcv["low"]).replace(0, np.nan)
    clv = ((ohlcv["close"] - ohlcv["low"]) - (ohlcv["high"] - ohlcv["close"])) / rango
    dv = ohlcv["close"] * ohlcv["volume"]
    return pd.DataFrame({"dollar_volume": dv, "money_flow": clv.fillna(0) * dv}, index=ohlcv.index)
