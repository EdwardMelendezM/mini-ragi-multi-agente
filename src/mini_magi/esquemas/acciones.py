"""Acciones discretas del Agente Mente Razonable y niveles de riesgo del Modulo de Seguridad."""

from enum import Enum


class _StrEnum(str, Enum):
    """Mixin str+Enum compatible con Python 3.10 (StrEnum aparece en 3.11)."""

    pass


class AccionRA(_StrEnum):
    """Accion que el Agente Mente Razonable decide sobre el criterio activo.

    Inspirado en el espacio de acciones discreto de WiseMind (RA agent).
    """

    CUMPLE = "CUMPLE"
    NO_CUMPLE = "NO_CUMPLE"
    MAS_DETALLE = "MAS_DETALLE"
    CONTRADICCION = "CONTRADICCION"


class NivelRiesgo(_StrEnum):
    """Nivel de riesgo reportado por el Modulo de Seguridad."""

    NINGUNO = "ninguno"
    MEDIO = "medio"
    ALTO = "alto"
