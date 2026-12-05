"""Radar de destinos v0: evalúa cada activo individual como posible destino del capital que
sale de un tema de origen."""

import numpy as np
import pandas as pd
import pytest

from analisis import fuerza_relativa, radar
from core.config import Canasta

N = 300
DIAS = pd.bdate_range("2025-06-02", periods=N)


def _ohlcv(cierre: np.ndarray, clv: float) -> pd.DataFrame:
    """OHLCV sintético donde el cierre cae en la posición `clv` del rango del día
    (−1 en el mínimo, +1 en el máximo): controla la presión compradora."""
    rango = cierre * 0.02
    low = cierre - (1 + clv) / 2 * rango
    return pd.DataFrame(
        {"open": cierre, "high": low + rango, "low": low, "close": cierre, "volume": 1e6},
        index=DIAS,
    )


def _serie(rng, final: float) -> np.ndarray:
    """Camino aleatorio con factor común que termina multiplicado por `final` en 20 días."""
    camino = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, N)))
    camino[-20:] *= np.linspace(1, final, 20)
    return camino


@pytest.fixture
def escenario():
    rng = np.random.default_rng(3)
    activos = {
        "O1": (_serie(rng, 0.6), -0.3),  # origen: cae 40% con presión vendedora
        "SUBE": (_serie(rng, 1.25), 0.6),  # sube con presión compradora
        "CAE_MENOS": (_serie(rng, 0.9), -0.4),  # cae menos que el origen
    }
    precios = pd.concat([_ohlcv(c, clv).assign(ticker=tk) for tk, (c, clv) in activos.items()])
    precios.index.name = "fecha"
    canastas = {
        "cripto": Canasta("cripto", "Cripto", "#000", ("O1",), ()),
        "ia": Canasta("ia", "IA", "#111", ("SUBE", "CAE_MENOS"), ()),
    }
    cierres = fuerza_relativa.cierres(precios, DIAS)
    indices = fuerza_relativa.indices(cierres, canastas)
    return precios, canastas, indices


def test_radar_distingue_destino_de_activo_que_cae_menos(escenario):
    precios, canastas, indices = escenario
    tabla = radar.evaluar(precios, indices, canastas, DIAS, "cripto", ventana=20)
    sube, cae = tabla.loc["SUBE"], tabla.loc["CAE_MENOS"]

    assert sube["conf_absoluto"] == 1.0 and sube["conf_presion"] == 1.0
    assert sube["veredicto"] == radar.DESTINO_PROBABLE

    assert cae["rel_origen_pct"] > 0  # le gana al origen…
    assert cae["conf_absoluto"] == 0.0  # …pero no sube
    assert cae["veredicto"] == radar.NO_ABSORBE


def test_radar_excluye_los_activos_del_origen(escenario):
    precios, canastas, indices = escenario
    tabla = radar.evaluar(precios, indices, canastas, DIAS, "cripto", ventana=20)
    assert "O1" not in tabla.index
    assert set(tabla["canasta"]) == {"ia"}


def test_radar_ordena_por_evidencia(escenario):
    precios, canastas, indices = escenario
    tabla = radar.evaluar(precios, indices, canastas, DIAS, "cripto", ventana=20)
    assert tabla.index[0] == "SUBE"


def test_radar_usa_flujo_real_como_nivel_1(escenario):
    precios, canastas, indices = escenario
    entradas = pd.Series(50.0, index=DIAS)  # +50 $M diarios
    tabla = radar.evaluar(
        precios, indices, canastas, DIAS, "cripto", ventana=20, flujos_reales={"SUBE": entradas}
    )
    sube = tabla.loc["SUBE"]
    assert sube["flujo_real_m"] == pytest.approx(1000.0)
    assert sube["conf_flujo"] == 1.0
    assert sube["nivel"] == 1
    assert np.isnan(tabla.loc["CAE_MENOS", "flujo_real_m"])
    assert tabla.loc["CAE_MENOS", "nivel"] == 3  # sin flujo ni presión: solo precio
