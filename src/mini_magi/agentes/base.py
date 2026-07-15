"""Interfaz comun para los agentes de Mini-MAGI."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..esquemas import EstadoMemoria, NodoConocimiento


class AgenteBase(ABC):
    """Contrato minimo para todos los agentes.

    Los agentes no mantienen estado entre turnos: reciben el nodo activo, el
    fragmento de memoria que necesitan, y devuelven una salida concreta. La
    mutacion de la memoria la coordina el Orquestador.
    """

    nombre: str = "agente"

    @abstractmethod
    def __repr__(self) -> str:  # pragma: no cover - trivial
        return f"<{self.__class__.__name__} nombre={self.nombre!r}>"


class ErrorAgente(RuntimeError):
    """Error irrecuperable en un agente. El orquestador debe atraparlo y
    convertirlo en una politica fail-safe (ver Paso 6: MAS_DETALLE por defecto).
    """