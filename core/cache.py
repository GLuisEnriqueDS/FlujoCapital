"""Caché local en parquet (data/raw). El dashboard solo lee de aquí; nunca descarga."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from core.config import DATA_RAW


def ruta(nombre: str) -> Path:
    return DATA_RAW / f"{nombre}.parquet"


def guardar(df: pd.DataFrame, nombre: str) -> Path:
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    p = ruta(nombre)
    df.to_parquet(p)
    return p


def leer(nombre: str) -> pd.DataFrame | None:
    p = ruta(nombre)
    return pd.read_parquet(p) if p.exists() else None


def actualizado(nombre: str) -> datetime | None:
    p = ruta(nombre)
    return datetime.fromtimestamp(p.stat().st_mtime) if p.exists() else None
