"""Índice de rotación entre dos temas (v1), de -100 a +100.

    +100 → el capital/interés se mueve con fuerza HACIA el tema destino
    -100 → se mueve con fuerza hacia el tema origen
       0 → sin rotación clara

Componentes (cada uno como z-score frente a su propio último año, para que sean comparables):
  1. Rendimiento relativo: log-retorno destino − origen en la ventana.
  2. Presión relativa: money flow (proxy) destino − origen.
  3. Flujo real de ETFs cripto (solo si una de las dos canastas es 'cripto'):
     salidas de ETFs cripto empujan hacia el destino; entradas, hacia cripto.

Índice = 100 × tanh(promedio de z / 2). Es una señal de régimen, no una prueba de que
el mismo dólar pasó de un tema al otro.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analisis.fuerza_relativa import retorno_relativo_log
from core.fechas import acumular_a_dias_bolsa
from core.metricas import zscore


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
    if desde in presion_ and hacia in presion_:
        comp["presion"] = zscore((presion_[hacia] - presion_[desde]).reindex(comp.index))
    if etf_cripto_total is not None and "cripto" in (desde, hacia):
        diario = acumular_a_dias_bolsa(etf_cripto_total, comp.index)
        diario[diario.index < etf_cripto_total.index.min()] = np.nan  # antes de los ETFs: sin dato
        flujo = diario.rolling(ventana).sum()
        signo = -1 if desde == "cripto" else 1
        comp["etf_cripto"] = zscore(signo * flujo)
    comp["indice"] = 100 * np.tanh(comp.mean(axis=1, skipna=True) / 2)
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
