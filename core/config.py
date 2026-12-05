"""Rutas del proyecto y lectura de las canastas temáticas."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
DATA_RAW = RAIZ / "data" / "raw"
CANASTAS_YAML = RAIZ / "temas" / "canastas.yaml"


@dataclass(frozen=True)
class Canasta:
    clave: str
    nombre: str
    color: str
    tickers: tuple[str, ...]
    etfs: tuple[str, ...]


@cache
def _yaml() -> dict:
    return yaml.safe_load(CANASTAS_YAML.read_text(encoding="utf-8"))


def canastas() -> dict[str, Canasta]:
    return {
        clave: Canasta(
            clave=clave,
            nombre=c["nombre"],
            color=c["color"],
            tickers=tuple(c.get("tickers", [])),
            etfs=tuple(c.get("etfs", [])),
        )
        for clave, c in _yaml()["canastas"].items()
    }


def referencia_calendario() -> str:
    return _yaml().get("referencia_calendario", "SPY")


def inicio() -> str:
    return str(_yaml().get("inicio", "2023-01-01"))


def todos_los_tickers() -> list[str]:
    vistos: dict[str, None] = {referencia_calendario(): None}
    for c in canastas().values():
        vistos.update(dict.fromkeys(c.tickers))
    return list(vistos)


def todos_los_etfs() -> list[str]:
    vistos: dict[str, None] = {}
    for c in canastas().values():
        vistos.update(dict.fromkeys(c.etfs))
    return list(vistos)
