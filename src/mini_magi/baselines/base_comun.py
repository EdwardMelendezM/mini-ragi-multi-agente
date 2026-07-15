"""Protocol comun a los baselines y al Mini-MAGI completo."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict

from ..vsp import PerfilVSP


class ResultadoEntrevista(BaseModel):
    """Resultado normalizado de una sesion de entrevista (cualquier sistema)."""

    model_config = ConfigDict(extra="forbid")

    sesion_id: str
    sistema: str
    modulo: str
    vsp_id: str
    vsp_ground_truth: str
    diagnostico_predicho: str
    nodos_visitados: list[str]
    finalizado: bool


@runtime_checkable
class SistemaComparable(Protocol):
    """Interfaz que cualquier baseline (o Mini-MAGI) debe cumplir."""

    nombre: str

    def ejecutar_entrevista_completa(self, vsp: PerfilVSP) -> ResultadoEntrevista: ...


# Sentinel para finales de modulo en todos los baselines.
FIN = "FIN"
