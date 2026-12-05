"""Precios OHLCV diarios de Yahoo Finance (sirve para acciones, ETFs y cripto: BTC-USD)."""

from __future__ import annotations

import pandas as pd
import yfinance as yf


def descargar(tickers: list[str], inicio: str) -> pd.DataFrame:
    """Formato largo: index fecha, columnas ticker/open/high/low/close/volume (precio ajustado)."""
    crudo = yf.download(
        tickers, start=inicio, auto_adjust=True, progress=False, group_by="ticker", threads=True
    )
    partes = []
    for tk in tickers:
        if tk not in crudo.columns.get_level_values(0):
            continue
        d = crudo[tk].dropna(subset=["Close"]).copy()
        if d.empty:
            continue
        d.columns = [c.lower() for c in d.columns]
        d["ticker"] = tk
        partes.append(d[["ticker", "open", "high", "low", "close", "volume"]])
    if not partes:
        raise RuntimeError("Yahoo Finance no devolvió precios")
    out = pd.concat(partes)
    out.index = pd.to_datetime(out.index).tz_localize(None).normalize()
    out.index.name = "fecha"
    return out


def faltantes(precios: pd.DataFrame, tickers: list[str]) -> list[str]:
    return sorted(set(tickers) - set(precios["ticker"].unique()))
