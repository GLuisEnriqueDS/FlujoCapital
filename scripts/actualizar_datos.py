"""Descarga todas las fuentes y llena data/raw. Uso: .\\run.ps1 actualizar

Cada fuente es independiente: si una falla, las demás se guardan igual.
"""

from __future__ import annotations

import sys
import traceback

from analisis import flujos
from core import cache, config
from fuentes.bolsa import aum, precios
from fuentes.cripto import etf_flows, stablecoins


def _paso(nombre: str, funcion) -> bool:
    print(f"· {nombre}…", end=" ", flush=True)
    try:
        detalle = funcion()
        print(f"ok {detalle or ''}")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"FALLÓ: {type(e).__name__}: {e}")
        traceback.print_exc(limit=1, file=sys.stderr)
        return False


def _precios():
    tickers = config.todos_los_tickers()
    df = precios.descargar(tickers, config.inicio())
    cache.guardar(df, "precios")
    falt = precios.faltantes(df, tickers)
    return f"({df['ticker'].nunique()} tickers" + (f"; sin datos: {falt})" if falt else ")")


def _etf(activo: str):
    df = etf_flows.descargar(activo)
    cache.guardar(df, f"etf_flows_{activo}")
    return f"({len(df)} días, último {df.index.max():%d-%b-%Y})"


def _stables():
    s = stablecoins.descargar()
    cache.guardar(s.to_frame(), "stablecoins")
    return f"(${s.iloc[-1] / 1e9:,.0f}B)"


def _aum():
    nueva = aum.foto_hoy(config.todos_los_etfs())
    todo = aum.anexar(cache.leer("aum_fotos"), nueva)
    cache.guardar(todo, "aum_fotos")
    estado, _ = flujos.validar_aum(
        aum.flujos_implicitos(todo), cache.leer("etf_flows_btc"), cache.leer("etf_flows_eth")
    )
    return (
        f"({len(nueva)} ETFs hoy; {todo['fecha'].nunique()} días acumulados; "
        f"validación contra Farside: {estado})"
    )


def main() -> int:
    resultados = [
        _paso("Precios (Yahoo)", _precios),
        _paso("Flujos ETF BTC (Farside)", lambda: _etf("btc")),
        _paso("Flujos ETF ETH (Farside)", lambda: _etf("eth")),
        _paso("Stablecoins (DefiLlama)", _stables),
        _paso("Foto AUM ETFs (Yahoo)", _aum),
    ]
    print(f"\n{sum(resultados)}/{len(resultados)} fuentes actualizadas.")
    return 0 if all(resultados) else 1


if __name__ == "__main__":
    raise SystemExit(main())
