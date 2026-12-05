"""Radar de destinos (v0): baja del nivel de canasta al de activo individual.

Pregunta: si sale capital de un tema de origen (p. ej. cripto), ¿qué activos concretos lo
están absorbiendo? Para cada activo fuera del origen se aplican los mismos chequeos que en el
índice de rotación, pero a nivel individual:

  conf_absoluto   sube en la ventana (ganarle a un origen que se hunde no basta)
  conf_presion    presión compradora propia ≥ UMBRAL_PRESION (cierra arriba con volumen)
  conf_desacople  su correlación con el origen baja (deja de moverse como él)
  conf_flujo      flujo real positivo en dólares (solo si hay dato: Farside, AUM validado)

confirmacion = fracción de chequeos cumplidos entre los disponibles.
veredicto:
  'No absorbe (cae)'   no sube: puede caer menos que el origen, pero no recibe dinero
  'Destino probable'   sube y confirmacion ≥ 2/3
  'Débil'              sube, pero con poca confirmación
nivel de evidencia: 1 si hay flujo real positivo, 2 si la presión confirma, 3 solo precio.

Es una lista de candidatos, no una prueba: con datos públicos no se puede seguir un dólar
concreto de un activo a otro.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analisis import fuerza_relativa
from analisis.flujos import presion_por_ticker
from analisis.indice_rotacion import UMBRAL_PRESION, VENTANA_CORRELACION
from core.config import Canasta

DESTINO_PROBABLE = "Destino probable"
DEBIL = "Débil"
NO_ABSORBE = "No absorbe (cae)"
ORDEN_VEREDICTO = {DESTINO_PROBABLE: 0, DEBIL: 1, NO_ABSORBE: 2}
MIN_CONFIRMACION = 2 / 3
VENTANA_VOLUMEN = 60  # días previos contra los que se compara el volumen reciente

CHEQUEOS = {
    "conf_absoluto": "Sube en valor absoluto",
    "conf_presion": f"Presión compradora ≥ +{UMBRAL_PRESION}",
    "conf_desacople": "Correlación con el origen a la baja",
    "conf_flujo": "Flujo real positivo (dólares)",
}


def _chequeo(condicion: bool, *insumos: float) -> float:
    """1.0 si se cumple, 0.0 si no, NaN si falta algún insumo."""
    if any(pd.isna(x) for x in insumos):
        return np.nan
    return float(bool(condicion))


def _flujo_ventana(serie: pd.Series, dias: pd.DatetimeIndex, ventana: int) -> float:
    """Suma del flujo real ($M) en el mismo tramo de la ventana: (dias[-1-ventana], dias[-1]]."""
    tramo = serie[(serie.index > dias[-1 - ventana]) & (serie.index <= dias[-1])]
    return float(tramo.sum()) if not tramo.empty else np.nan


def evaluar(
    precios: pd.DataFrame,
    indices_: pd.DataFrame,
    canastas: dict[str, Canasta],
    dias: pd.DatetimeIndex,
    origen: str,
    ventana: int = 20,
    flujos_reales: dict[str, pd.Series] | None = None,
) -> pd.DataFrame:
    """Tabla por activo (índice = ticker) ordenada de más a menos evidencia de ser destino.

    flujos_reales: ticker → serie diaria de flujo real en $M (p. ej. BTC-USD ← total de ETFs
    spot de BTC según Farside). Solo debe incluir fuentes confiables.
    """
    flujos_reales = flujos_reales or {}
    cierres_ = fuerza_relativa.cierres(precios, dias)
    pres, dv = presion_por_ticker(precios, dias, ventana)
    ret_origen = indices_[origen].pct_change(fill_method=None)
    r_origen_pct = (indices_[origen].iloc[-1] / indices_[origen].iloc[-1 - ventana] - 1) * 100

    del_origen = set(canastas[origen].tickers)
    filas = []
    for clave, canasta in canastas.items():
        if clave == origen:
            continue
        for tk in canasta.tickers:
            if tk in del_origen or tk not in cierres_.columns:
                continue
            c = cierres_[tk].dropna()
            if len(c) <= ventana:
                continue
            ret_pct = (c.iloc[-1] / c.iloc[-1 - ventana] - 1) * 100
            p = pres[tk].iloc[-1] if tk in pres.columns else np.nan
            corr = (
                cierres_[tk]
                .pct_change(fill_method=None)
                .rolling(VENTANA_CORRELACION, min_periods=VENTANA_CORRELACION // 2)
                .corr(ret_origen)
            )
            corr_hoy = corr.iloc[-1]
            corr_antes = corr.iloc[-1 - ventana] if len(corr) > ventana else np.nan
            vol = dv[tk] if tk in dv.columns else pd.Series(dtype=float)
            reciente = vol.iloc[-ventana:].mean()
            previo = vol.iloc[-ventana - VENTANA_VOLUMEN : -ventana].mean()
            flujo = (
                _flujo_ventana(flujos_reales[tk], dias, ventana) if tk in flujos_reales else np.nan
            )
            filas.append(
                {
                    "ticker": tk,
                    "canasta": clave,
                    "nombre_canasta": canasta.nombre,
                    "ret_pct": ret_pct,
                    "rel_origen_pct": ret_pct - r_origen_pct,
                    "presion": p,
                    "corr_hoy": corr_hoy,
                    "corr_antes": corr_antes,
                    "vol_rel": reciente / previo if previo and previo > 0 else np.nan,
                    "flujo_real_m": flujo,
                    "conf_absoluto": _chequeo(ret_pct > 0, ret_pct),
                    "conf_presion": _chequeo(p >= UMBRAL_PRESION, p),
                    "conf_desacople": _chequeo(corr_hoy < corr_antes, corr_hoy, corr_antes),
                    "conf_flujo": _chequeo(flujo > 0, flujo),
                }
            )

    columnas_chequeo = list(CHEQUEOS)
    if not filas:
        return pd.DataFrame(
            columns=["canasta", "nombre_canasta", *columnas_chequeo, "veredicto", "nivel"]
        )
    tabla = pd.DataFrame(filas).set_index("ticker")
    tabla["confirmacion"] = tabla[columnas_chequeo].mean(axis=1, skipna=True)
    tabla["veredicto"] = np.select(
        [tabla["conf_absoluto"] != 1.0, tabla["confirmacion"] >= MIN_CONFIRMACION - 1e-9],
        [NO_ABSORBE, DESTINO_PROBABLE],
        default=DEBIL,
    )
    tabla["nivel"] = np.select(
        [tabla["conf_flujo"] == 1.0, tabla["conf_presion"] == 1.0], [1, 2], default=3
    )
    return tabla.sort_values(
        ["veredicto", "confirmacion", "ret_pct"],
        ascending=[True, False, False],
        key=lambda s: s.map(ORDEN_VEREDICTO) if s.name == "veredicto" else s,
    )
