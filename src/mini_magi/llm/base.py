"""Protocol ClienteLLM + tipos compartidos."""

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field


class ErrorLLM(Exception):
    """Error irrecuperable despues de agotar reintentos."""


class Mensaje(BaseModel):
    """Un mensaje del chat. Multi-turno se construye como lista de Mensaje."""

    model_config = ConfigDict(extra="forbid")

    rol: str  # "sistema" | "usuario" | "asistente"
    contenido: str


class RespuestaLLM(BaseModel):
    """Respuesta normalizada del proveedor."""

    model_config = ConfigDict(extra="forbid")

    texto: str
    json_parseado: dict | None = None
    modelo: str
    intentos: int = 1


@runtime_checkable
class ClienteLLM(Protocol):
    """Contrato que todo proveedor concreto debe cumplir."""

    nombre: str

    def generar(
        self,
        mensajes: list[Mensaje],
        *,
        temperatura: float = 0.3,
        forzar_json: bool = False,
        max_tokens: int | None = None,
    ) -> RespuestaLLM: ...


def _configuracion_defecto(**overrides: object) -> dict[str, object]:
    """Defaults seguros para los parametros de generacion."""
    cfg: dict[str, object] = {"temperatura": 0.3}
    cfg.update(overrides)
    return cfg


__all__ = [
    "ClienteLLM",
    "ErrorLLM",
    "Mensaje",
    "RespuestaLLM",
    "_configuracion_defecto",
]  # noqa: F401