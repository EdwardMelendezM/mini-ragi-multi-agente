"""Agente Navegador (Paso 5): determinista, sin LLM en el camino feliz."""

from __future__ import annotations

from ..esquemas import AccionRA, NodoConocimiento
from ..grafo import SENTINEL_FIN, GrafoConocimiento
from .base import AgenteBase


class AgenteNavegador(AgenteBase):
    """Determina el siguiente nodo del grafo segun la AccionRA emitida.

    En el camino feliz no invoca LLM: solo consulta la tabla de transiciones
    del nodo activo. Esto replica la observacion de MAGI §3.1 de que la
    mayoria de las transiciones son deterministas y el LLM solo es util en
    ambiguedades (cubierto en pasos futuros, no en el skeleton).
    """

    nombre = "navegador"

    def __init__(self, grafo: GrafoConocimiento) -> None:
        self.grafo = grafo

    def siguiente_nodo(self, nodo_actual: str, accion: AccionRA) -> str:
        """Devuelve el id del nodo destino segun la accion.

        Raises:
            KeyError: si el nodo_actual no existe en el grafo.
            ValueError: si la accion no es valida (defensivo).
        """
        nodo: NodoConocimiento = self.grafo.obtener(nodo_actual)
        destino: str = getattr(nodo.transiciones, accion.value)
        if destino != SENTINEL_FIN and destino not in self.grafo:
            msg = f"Transicion invalida: {nodo_actual} -> {destino}"
            raise ValueError(msg)
        return destino

    def __repr__(self) -> str:
        return f"<AgenteNavegador nodos={len(self.grafo)}>"
