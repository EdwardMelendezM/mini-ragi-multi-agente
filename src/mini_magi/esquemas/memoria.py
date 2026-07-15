"""Memoria compartida entre agentes (estado de la sesion de entrevista)."""

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field

from .acciones import AccionRA, NivelRiesgo


def _utcnow() -> datetime:
    """Timestamp UTC. Encapsulado para tests y consistencia de serializacion."""

    return datetime.now(timezone.utc)


class Evidencia(BaseModel):
    """Una pieza de evidencia clinica registrada en memoria.

    Vincula la respuesta literal del participante con el nodo evaluado,
    la accion del RA, y la traza PsyCoT (sintoma -> criterio -> conclusion).
    """

    model_config = ConfigDict(extra="forbid")

    nodo: str
    criterio: str
    cita_textual_paciente: str
    accion: AccionRA
    traza_psycot: str
    timestamp: datetime = Field(default_factory=_utcnow)


class TurnoDialogo(BaseModel):
    """Un turno del dialogo (sistema o participante)."""

    model_config = ConfigDict(extra="forbid")

    hablante: str  # "sistema" | "participante"
    texto: str
    timestamp: datetime = Field(default_factory=_utcnow)


class EstadoMemoria(BaseModel):
    """Estado completo de la sesion de entrevista en curso.

    Se persiste como JSONL tras cada turno (Paso 11) y es la unica fuente
    de verdad post-sesion para auditoria y evaluacion diferida.
    """

    model_config = ConfigDict(extra="forbid")

    sesion_id: str
    modulo_activo: str
    nodo_actual: str
    evidencia: list[Evidencia] = Field(default_factory=list)
    nivel_riesgo_actual: NivelRiesgo = NivelRiesgo.NINGUNO
    historial_turnos: list[TurnoDialogo] = Field(default_factory=list)
    diagnostico_preliminar: str | None = None
