"""Sistemas comparables para evaluacion (Paso 13).

Todos implementan SistemaComparable para que el harness de evaluacion los
trate de forma intercambiable con Mini-MAGI.
"""

from .agente_unico import BaselineAgenteUnico
from .base_comun import ResultadoEntrevista, SistemaComparable
from .directo import BaselineDirecto
from .rag_textual import BaselineRAGTextual

__all__ = [
    "BaselineAgenteUnico",
    "BaselineDirecto",
    "BaselineRAGTextual",
    "ResultadoEntrevista",
    "SistemaComparable",
]
