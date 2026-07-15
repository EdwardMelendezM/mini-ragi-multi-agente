"""Cargador y validador del grafo de conocimiento."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from ..esquemas import NodoConocimiento


class IntegrityError(ValueError):
    """Error de integridad del grafo (referencias rotas, ciclos, etc.)."""


SENTINEL_FIN = "FIN"


# Alias CLI -> nombre interno del modulo (campo `modulo` de cada nodo).
ALIAS_MODULO: dict[str, str] = {
    "depresion": "Episodio_Depresivo_Mayor",
    "tag": "Trastorno_Ansiedad_Generalizada",
}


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
        """Carga el grafo pre-empaquetado de un modulo built-in.

        Acepta el alias CLI ("depresion", "tag") o el nombre interno del modulo.
        """
        ruta = Path(__file__).parent / "datos" / f"{modulo}.json"
        if not ruta.exists():
            ruta = Path(__file__).parent / "datos" / f"{ALIAS_MODULO.get(modulo, modulo)}.json"
            if not ruta.exists():
                msg = f"Modulo desconocido: {modulo!r}. Conocidos: {sorted(ALIAS_MODULO)}"
                raise ValueError(msg)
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
        try:
            return self._nodos[nodo_id]
        except KeyError as exc:
            msg = f"Nodo no encontrado: {nodo_id}"
            raise KeyError(msg) from exc

    def ids(self) -> list[str]:
        return list(self._nodos.keys())

    def nodos_de_modulo(self, modulo: str) -> list[NodoConocimiento]:
        """Devuelve los nodos cuyo campo `modulo` coincide (acepta alias CLI)."""
        nombre_interno = ALIAS_MODULO.get(modulo, modulo)
        return [n for n in self._nodos.values() if n.modulo == nombre_interno]

    def primer_nodo_de_modulo(self, modulo: str) -> NodoConocimiento:
        nodos = self.nodos_de_modulo(modulo)
        if not nodos:
            msg = f"Modulo sin nodos: {modulo!r}"
            raise ValueError(msg)
        return min(nodos, key=lambda n: n.id)

    def __contains__(self, nodo_id: object) -> bool:
        return nodo_id in self._nodos

    def __len__(self) -> int:
        return len(self._nodos)

    def __iter__(self) -> Iterator[NodoConocimiento]:
        return iter(self._nodos.values())