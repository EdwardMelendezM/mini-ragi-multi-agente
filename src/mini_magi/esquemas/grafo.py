"""Esquema del grafo de conocimiento (DSM-5 / MINI en espanol)."""

from pydantic import BaseModel, ConfigDict, Field


class CalificadorTemporal(BaseModel):
    """Calificador temporal requerido por un criterio DSM-5."""

    model_config = ConfigDict(frozen=False, extra="forbid")

    duracion_minima_dias: int = Field(ge=0)
    frecuencia_requerida: str


class Transiciones(BaseModel):
    """Tabla de transiciones del nodo segun la AccionRA emitida.

    El destino debe ser el id de otro nodo o la constante sentinel "FIN".
    La integridad referencial la valida GrafoConocimiento en Paso 3.
    """

    model_config = ConfigDict(extra="forbid")

    CUMPLE: str
    NO_CUMPLE: str
    MAS_DETALLE: str
    CONTRADICCION: str


class NodoConocimiento(BaseModel):
    """Un nodo del grafo de conocimiento (un criterio diagnostico evaluable)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    modulo: str
    criterio_dsm5: str
    descripcion_clinica: str
    pregunta_base_es: str
    pregunta_aclaratoria_es: str
    calificador_temporal: CalificadorTemporal
    criterios_exclusion: list[str] = Field(default_factory=list)
    transiciones: Transiciones
