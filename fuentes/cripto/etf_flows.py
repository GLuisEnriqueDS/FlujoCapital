"""Flujos diarios REALES de los ETFs spot de BTC y ETH (creaciones/redenciones), desde Farside.

Farside publica en millones de USD; los negativos vienen entre paréntesis: (329.7) = -329.7.
"""

from __future__ import annotations

import io

import httpx
import pandas as pd

URLS = {
    "btc": "https://farside.co.uk/bitcoin-etf-flow-all-data/",
    "eth": "https://farside.co.uk/ethereum-etf-flow-all-data/",
}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36",
    "Accept": "text/html",
}


def _numero(valor) -> float:
    if pd.isna(valor):
        return float("nan")
    t = str(valor).strip().replace(",", "")
    if t in {"", "-", "–"}:
        return 0.0
    negativo = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    try:
        n = float(t)
    except ValueError:
        return float("nan")
    return -n if negativo else n


def parsear_tabla(html: str) -> pd.DataFrame:
    """Devuelve DataFrame indexado por fecha con una columna por ETF y 'Total' ($M)."""
    tabla = max(pd.read_html(io.StringIO(html)), key=len)
    if isinstance(tabla.columns, pd.MultiIndex):
        tabla.columns = [str(c[0]) for c in tabla.columns]
    tabla = tabla.rename(columns={tabla.columns[0]: "fecha"})
    tabla["fecha"] = pd.to_datetime(tabla["fecha"], format="%d %b %Y", errors="coerce")
    tabla = tabla.dropna(subset=["fecha"]).set_index("fecha").sort_index()
    tabla = tabla.loc[:, [c for c in tabla.columns if not c.startswith("Unnamed")]]
    return tabla.map(_numero).astype(float)


def descargar(activo: str) -> pd.DataFrame:
    r = httpx.get(URLS[activo], headers=HEADERS, timeout=60, follow_redirects=True)
    r.raise_for_status()
    return parsear_tabla(r.text)
