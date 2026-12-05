"""Alinear series 24/7 (cripto) al calendario de bolsa (L-V) para compararlas sin sesgo."""

from __future__ import annotations

import pandas as pd


def alinear(df: pd.DataFrame | pd.Series, dias_bolsa: pd.DatetimeIndex):
    """Toma el último valor disponible de cada día hábil de bolsa (cierre cripto de ese día)."""
    return df.sort_index().reindex(dias_bolsa, method="ffill")


def acumular_a_dias_bolsa(s: pd.Series, dias_bolsa: pd.DatetimeIndex) -> pd.Series:
    """Para flujos (sumables): los flujos del fin de semana se suman al siguiente día hábil."""
    s = s.sort_index()
    destino = dias_bolsa.searchsorted(s.index, side="left")
    dentro = destino < len(dias_bolsa)
    agrupado = s[dentro].groupby(dias_bolsa[destino[dentro]]).sum()
    return agrupado.reindex(dias_bolsa, fill_value=0.0)
