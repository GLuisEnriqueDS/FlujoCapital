"""Oferta total de stablecoins en USD (DefiLlama). Si crece mientras BTC cae, el capital
sigue dentro de cripto "esperando"; si decrece, se está redimiendo a fiat (sale de cripto)."""

from __future__ import annotations

import httpx
import pandas as pd

URL = "https://stablecoins.llama.fi/stablecoincharts/all"


def parsear(datos: list[dict]) -> pd.Series:
    fechas = pd.to_datetime([int(d["date"]) for d in datos], unit="s").normalize()
    valores = [
        d.get("totalCirculatingUSD", d.get("totalCirculating", {})).get("peggedUSD") for d in datos
    ]
    s = pd.Series(valores, index=fechas, name="stablecoins_usd", dtype=float).dropna()
    return s[~s.index.duplicated(keep="last")].sort_index()


def descargar() -> pd.Series:
    r = httpx.get(URL, timeout=60)
    r.raise_for_status()
    return parsear(r.json())
