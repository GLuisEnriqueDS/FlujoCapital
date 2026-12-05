"""Las páginas deben cargar aunque falte alguna fuente (Farside o DefiLlama caídos).

Se arma una caché sintética en un directorio temporal con solo los precios y se ejecutan las
páginas con streamlit.testing (sin servidor ni red).
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from core import cache, config

RAIZ = Path(__file__).resolve().parent.parent
PAGINAS = [
    "app.py",
    "pages/1_Panorama.py",
    "pages/2_Cripto.py",
    "pages/3_Rotacion_Tematica.py",
    "pages/4_Radar_Destinos.py",
]


def _precios_sinteticos() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    partes = []
    for tk in config.todos_los_tickers():
        cripto = tk.endswith("-USD")
        fechas = pd.date_range("2025-01-01", "2026-12-04", freq="D" if cripto else "B")
        cierre = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(fechas))))
        partes.append(
            pd.DataFrame(
                {
                    "ticker": tk,
                    "open": cierre,
                    "high": cierre * 1.01,
                    "low": cierre * 0.99,
                    "close": cierre,
                    "volume": 1e6,
                },
                index=pd.DatetimeIndex(fechas, name="fecha"),
            )
        )
    return pd.concat(partes)


@pytest.fixture
def solo_precios(tmp_path, monkeypatch):
    """Caché con precios y sin flujos ETF, stablecoins ni fotos de AUM."""
    monkeypatch.setattr(config, "DATA_RAW", tmp_path)
    monkeypatch.setattr(cache, "DATA_RAW", tmp_path)
    cache.guardar(_precios_sinteticos(), "precios")
    return tmp_path


@pytest.mark.parametrize("pagina", PAGINAS)
def test_pagina_carga_sin_farside_ni_stablecoins(solo_precios, pagina):
    at = AppTest.from_file(str(RAIZ / pagina), default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
