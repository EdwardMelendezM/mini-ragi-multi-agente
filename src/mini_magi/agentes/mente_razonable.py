"""Agente Mente Razonable (Paso 6): decide AccionRA + emite traza PsyCoT."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..esquemas import AccionRA, Evidencia, NodoConocimiento
from ..llm import ClienteLLM, ErrorLLM, Mensaje
from .base import AgenteBase, ErrorAgente


PLANTILLA_RA_PATH = Path(__file__).parent.parent / "prompts" / "mente_razonable.txt"
RA_TEMPERATURA = 0.2


class SalidaRA(BaseModel):
    """Salida estructurada del Agente Mente Razonable."""

    model_config = ConfigDict(extra="forbid")

    accion: AccionRA
    traza_psycot: str = Field(min_length=1)
    cita_textual_paciente: str = Field(default="")


class AgenteMenteRazonable(AgenteBase):
    """Decide la accion sobre el criterio activo y produce la traza PsyCoT."""

    nombre = "mente_razonable"

    def __init__(
        self,
        cliente: ClienteLLM,
        plantilla_prompt: str | None = None,
        temperatura: float = RA_TEMPERATURA,
    ) -> None:
        self.cliente = cliente
        self.plantilla = plantilla_prompt or PLANTILLA_RA_PATH.read_text(encoding="utf-8")
        self.temperatura = temperatura

    def decidir(
        self,
        nodo: NodoConocimiento,
        respuesta_usuario: str,
        evidencia_previa: list[Evidencia],
    ) -> SalidaRA:
        """Decide accion + traza PsyCoT. Fail-safe: MAS_DETALLE en caso de error."""
        prompt = self._renderizar_prompt(nodo, respuesta_usuario, evidencia_previa)
        try:
            r = self.cliente.generar(
                [Mensaje(rol="sistema", contenido=prompt)],
                temperatura=self.temperatura,
                forzar_json=True,
            )
        except ErrorLLM as exc:
            raise ErrorAgente(f"RA fallo al invocar LLM: {exc}") from exc

        datos = r.json_parseado
        if datos is None:
            try:
                datos = json.loads(r.texto)
            except json.JSONDecodeError as exc:
                msg = f"RA recibio respuesta no-JSON: {r.texto!r}"
                raise ErrorAgente(msg) from exc

        try:
            return SalidaRA(**datos)
        except ValidationError as exc:
            msg = f"RA recibio JSON que no valida contra SalidaRA: {exc}"
            raise ErrorAgente(msg) from exc

    def _renderizar_prompt(
        self,
        nodo: NodoConocimiento,
        respuesta_usuario: str,
        evidencia_previa: list[Evidencia],
    ) -> str:
        return self.plantilla.format(
            criterio=nodo.descripcion_clinica,
            calificador=nodo.calificador_temporal.model_dump_json(),
            exclusiones=nodo.criterios_exclusion,
            evidencia_previa=[e.model_dump() for e in evidencia_previa],
            respuesta=respuesta_usuario,
        )

    @staticmethod
    def salida_failsafe() -> SalidaRA:
        """Politica conservadora cuando el RA no produce salida valida.

        NUNCA asumir CUMPLE por defecto. Devolver MAS_DETALLE obliga a una
        nueva pregunta aclaratoria del EA.
        """
        return SalidaRA(
            accion=AccionRA.MAS_DETALLE,
            traza_psycot="[fail-safe] salida del LLM no valida; se solicita aclaracion.",
            cita_textual_paciente="",
        )

    def __repr__(self) -> str:
        return f"<AgenteMenteRazonable cliente={self.cliente.nombre} t={self.temperatura}>"