"""Índice de rotación entre dos temas (v2), de -100 a +100.

    +100 → el capital/interés se mueve con fuerza HACIA el tema destino
    -100 → se mueve con fuerza hacia el tema origen
       0 → sin rotación clara

Se calcula en dos etapas.

1. Índice relativo (era el índice v1). Componentes, cada uno como z-score frente a su propio
   último año para que sean comparables:
     - Rendimiento relativo: log-retorno destino − origen en la ventana.
     - Presión relativa: money flow (proxy) destino − origen.
     - Flujo real de ETFs cripto (solo si una de las dos canastas es 'cripto'):
       salidas de ETFs cripto empujan hacia el destino; entradas, hacia cripto.
   Relativo = 100 × tanh(promedio de z / 2).

2. Confirmación absoluta. El relativo solo dice quién gana a quién: si las dos canastas caen,
   la que cae menos aparece como "destino" aunque no reciba dinero. Por eso se verifica que
   el tema RECEPTOR (el destino si el relativo es positivo, el origen si es negativo) esté
   absorbiendo capital por sí mismo:
     - conf_absoluto:  su log-retorno en la ventana es positivo (sube, no solo cae menos).
     - conf_presion:   su presión propia es ≥ UMBRAL_PRESION (compradora notable).
     - conf_desacople: la correlación móvil entre ambos temas bajó frente a hace una ventana
                       (compiten por el capital en vez de moverse juntos).
   Confirmación = fracción de chequeos cumplidos (entre los que tienen dato), de 0 a 1.

Índice = Relativo × Confirmación. Es una señal de régimen, no una prueba de que el mismo dólar
pasó de un tema al otro.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analisis.fuerza_relativa import retorno_relativo_log
from core.fechas import acumular_a_dias_bolsa
from core.metricas import correlacion_movil, zscore

UMBRAL_PRESION = 0.1
VENTANA_CORRELACION = 60

COMPONENTES = {
    "rendimiento": "Rendimiento relativo",
    "presion": "Presión relativa",
    "etf_cripto": "Flujo ETFs cripto",
}
CONFIRMACIONES = {
    "conf_absoluto": "Sube en valor absoluto",
    "conf_presion": f"Presión compradora propia ≥ {UMBRAL_PRESION:+.1f}",
    "conf_desacople": "Correlación con el otro tema a la baja",
}


def _chequeo(condicion: pd.Series, *insumos: pd.Series) -> pd.Series:
    """1.0 si se cumple, 0.0 si no, NaN si falta algún insumo."""
    falta = pd.concat(insumos, axis=1).isna().any(axis=1)
    return condicion.astype(float).mask(falta)


def calcular(
    indices_: pd.DataFrame,
    presion_: pd.DataFrame,
    desde: str,
    hacia: str,
    ventana: int = 20,
    etf_cripto_total: pd.Series | None = None,
) -> pd.DataFrame:
    comp = pd.DataFrame(index=indices_.index)
    comp["rendimiento"] = zscore(retorno_relativo_log(indices_, desde, hacia, ventana))
    hay_presion = desde in presion_ and hacia in presion_
    if hay_presion:
        comp["presion"] = zscore((presion_[hacia] - presion_[desde]).reindex(comp.index))
    if etf_cripto_total is not None and "cripto" in (desde, hacia):
        diario = acumular_a_dias_bolsa(etf_cripto_total, comp.index)
        diario[diario.index < etf_cripto_total.index.min()] = np.nan  # antes de los ETFs: sin dato
        flujo = diario.rolling(ventana).sum()
        signo = -1 if desde == "cripto" else 1
        comp["etf_cripto"] = zscore(signo * flujo)
    comp["relativo"] = 100 * np.tanh(comp[list(comp.columns)].mean(axis=1, skipna=True) / 2)

    # --- Confirmación absoluta sobre el tema receptor --------------------------------------
    hacia_destino = comp["relativo"] >= 0
    lr = np.log(indices_)
    ret_receptor = lr[hacia].diff(ventana).where(hacia_destino, lr[desde].diff(ventana))
    comp["conf_absoluto"] = _chequeo(ret_receptor > 0, ret_receptor)
    if hay_presion:
        p_dest = presion_[hacia].reindex(comp.index)
        p_orig = presion_[desde].reindex(comp.index)
        p_receptor = p_dest.where(hacia_destino, p_orig)
        comp["conf_presion"] = _chequeo(p_receptor >= UMBRAL_PRESION, p_receptor)
    rets = indices_.pct_change(fill_method=None)
    corr = correlacion_movil(rets[desde], rets[hacia], VENTANA_CORRELACION)
    corr_antes = corr.shift(ventana)
    comp["conf_desacople"] = _chequeo(corr < corr_antes, corr, corr_antes)

    checks = [c for c in CONFIRMACIONES if c in comp]
    comp["confirmacion"] = comp[checks].mean(axis=1, skipna=True)
    comp["indice"] = comp["relativo"] * comp["confirmacion"].fillna(0)
    return comp.dropna(subset=["rendimiento"])


def lectura(valor: float) -> str:
    if valor >= 50:
        return "Rotación fuerte hacia el destino"
    if valor >= 20:
        return "Rotación moderada hacia el destino"
    if valor > -20:
        return "Sin rotación clara"
    if valor > -50:
        return "Rotación moderada hacia el origen"
    return "Rotación fuerte hacia el origen"
