"""Cargador y validador de integridad del grafo de conocimiento."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from ..esquemas import NodoConocimiento


class IntegrityError(ValueError):
    """Error de integridad del grafo (referencias rotas, ciclos, etc.)."""


SENTINEL_FIN = "FIN"


class GrafoConocimiento:
    """Estructura inmutable de nodos con validacion referencial."""

    def __init__(self, nodos: dict[str, NodoConocimiento]) -> None:
        self._nodos = dict(nodos)
        self._validar_integridad(self._nodos)

    # --------------------------------------------------------------------- #
    # Construccion                                                          #
    # --------------------------------------------------------------------- #

    @classmethod
    def desde_json(cls, ruta: Path) -> "GrafoConocimiento":
        """Carga y valida un grafo desde un archivo JSON.

        Formato esperado:
        {"modulo": "...", "nodos": [ {<NodoConocimiento>}, ... ]}
        """
        ruta = Path(ruta)
        if not ruta.exists():
            msg = f"Archivo de grafo no encontrado: {ruta}"
            raise FileNotFoundError(msg)
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        nodos_raw = datos.get("nodos", [])
        nodos: dict[str, NodoConocimiento] = {}
        for raw in nodos_raw:
            nodo = NodoConocimiento(**raw)
            if nodo.id in nodos:
                msg = f"ID de nodo duplicado en el grafo: {nodo.id}"
                raise IntegrityError(msg)
            nodos[nodo.id] = nodo
        return cls(nodos)

    @classmethod
    def desde_modulo(cls, modulo: str) -> "GrafoConocimiento":
        """Carga el grafo pre-empaquetado de un modulo built-in."""
        ruta = Path(__file__).parent / "datos" / f"{modulo}.json"
        return cls.desde_json(ruta)

    # --------------------------------------------------------------------- #
    # Validacion                                                            #
    # --------------------------------------------------------------------- #

    @staticmethod
    def _validar_integridad(nodos: dict[str, NodoConocimiento]) -> None:
        for origen_id, nodo in nodos.items():
            destinos = nodo.transiciones.model_dump().values()
            for destino in destinos:
                if destino == SENTINEL_FIN:
                    continue
                if destino not in nodos:
                    msg = (
                        f"Transicion invalida desde {origen_id}: destino "
                        f"inexistente {destino!r}"
                    )
                    raise IntegrityError(msg)

    # --------------------------------------------------------------------- #
    # Acceso                                                                #
    # --------------------------------------------------------------------- #

    def obtener(self, nodo_id: str) -> NodoConocimiento:
        """Devuelve el nodo por id. Lanza KeyError si no existe."""
        try:
            return self._nodos[nodo_id]
        except KeyError as exc:
            msg = f"Nodo no encontrado: {nodo_id}"
            raise KeyError(msg) from exc

    def ids(self) -> list[str]:
        return list(self._nodos.keys())

    def __contains__(self, nodo_id: object) -> bool:
        return nodo_id in self._nodos

    def __len__(self) -> int:
        return len(self._nodos)

    def __iter__(self) -> Iterator[NodoConocimiento]:
        return iter(self._nodos.values())