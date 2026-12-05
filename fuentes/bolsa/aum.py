"""Foto diaria del AUM (activos bajo gestión) de los ETFs tradicionales.

No existe una fuente gratuita con el histórico de flujos de SPY/GLD/SMH…, así que cada
actualización guarda el AUM del día. Con dos fotos consecutivas se obtiene el flujo real:

    flujo_t = AUM_t − AUM_{t−1} × (precio_t / precio_{t−1})

(lo que creció el fondo por encima de lo que explica el movimiento del precio).
El histórico se va construyendo desde el día en que empiezas a correr la actualización.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import yfinance as yf


def foto_hoy(etfs: list[str]) -> pd.DataFrame:
    filas = []
    for tk in etfs:
        try:
            info = yf.Ticker(tk).info
        except Exception:  # noqa: BLE001 - un ETF caído no debe tumbar la foto completa
            continue
        if info.get("totalAssets"):
            filas.append(
                {
                    "fecha": pd.Timestamp(date.today()),
                    "ticker": tk,
                    "aum": float(info["totalAssets"]),
                    "precio": info.get("navPrice") or info.get("regularMarketPrice"),
                }
            )
    return pd.DataFrame(filas)


def anexar(historico: pd.DataFrame | None, nueva: pd.DataFrame) -> pd.DataFrame:
    if historico is None or historico.empty:
        return nueva.reset_index(drop=True)
    todo = pd.concat([historico, nueva], ignore_index=True)
    return (
        todo.drop_duplicates(subset=["fecha", "ticker"], keep="last")
        .sort_values(["ticker", "fecha"])
        .reset_index(drop=True)
    )


def flujos_implicitos(fotos: pd.DataFrame) -> pd.DataFrame:
    """Flujo implícito entre fotos consecutivas por ticker (USD). Si el AUM no cambió
    (Yahoo no lo actualizó ese día) el flujo queda NaN, no 0."""
    if fotos is None or fotos.empty:
        return pd.DataFrame(columns=["fecha", "ticker", "flujo"])
    f = fotos.sort_values(["ticker", "fecha"]).copy()
    g = f.groupby("ticker")
    aum_prev, precio_prev = g["aum"].shift(), g["precio"].shift()
    f["flujo"] = f["aum"] - aum_prev * (f["precio"] / precio_prev)
    f.loc[f["aum"] == aum_prev, "flujo"] = float("nan")
    return f.dropna(subset=["flujo"])[["fecha", "ticker", "flujo"]]
