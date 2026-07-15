"""Esquemas Pydantic v2 que cruzan fronteras entre componentes."""

from .acciones import AccionRA, NivelRiesgo
from .grafo import CalificadorTemporal, NodoConocimiento, Transiciones
from .memoria import EstadoMemoria, Evidencia, TurnoDialogo

__all__ = [
    "AccionRA",
    "CalificadorTemporal",
    "EstadoMemoria",
    "Evidencia",
    "NivelRiesgo",
    "NodoConocimiento",
    "Transiciones",
    "TurnoDialogo",
]
