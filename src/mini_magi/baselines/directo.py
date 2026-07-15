"""Baseline 1: Zero-shot / Directo.

El LLM conduce la entrevista sin conocimiento estructurado ni agentes separados.
Equivale al baseline KFP (Knowledge-Free Prompting) descrito en docs/02 §5.1.
"""

from __future__ import annotations

import json
import uuid

from ..grafo import GrafoConocimiento
from ..llm import ClienteLLM, ErrorLLM, Mensaje
from ..vsp import PerfilVSP
from .base_comun import ResultadoEntrevista, SistemaComparable

MAX_TURNOS_DIRECTO = 12


class BaselineDirecto:
    """Conduce una entrevista en modo zero-shot sin estructura externa."""

    nombre = "directo"

    def __init__(self, grafo: GrafoConocimiento, cliente: ClienteLLM) -> None:
        self.grafo = grafo
        self.cliente = cliente

    def ejecutar_entrevista_completa(self, vsp: PerfilVSP) -> ResultadoEntrevista:
        """Una sola conversacion multi-turno que termina con un diagnostico."""
        prompt = _PROMPT_DIRECTO.format(
            modulo=vsp.modulo,
            criterios=", ".join(vsp.vector_criterios.keys()),
        )
        mensajes = [Mensaje(rol="sistema", contenido=prompt)]
        # Bucle multi-turno corto: el LLM pregunta, el VSP responde, hasta MAX_TURNOS.
        for i in range(MAX_TURNOS_DIRECTO):
            try:
                r = self.cliente.generar(mensajes, temperatura=0.4)
            except ErrorLLM as exc:
                return ResultadoEntrevista(
                    sesion_id=str(uuid.uuid4()),
                    sistema=self.nombre,
                    modulo=vsp.modulo,
                    vsp_id=vsp.id,
                    vsp_ground_truth=vsp.ground_truth_diagnostico,
                    diagnostico_predicho=f"ERROR:{exc}",
                    nodos_visitados=[],
                    finalizado=False,
                )
            mensajes.append(Mensaje(rol="asistente", contenido=r.texto))
            if _es_cierre(r.texto):
                break
            respuesta_vsp = _respuesta_vsp_para_turno(vsp, i)
            mensajes.append(Mensaje(rol="usuario", contenido=respuesta_vsp))

        diagnostico = _extraer_diagnostico(mensajes[-1].contenido if mensajes else "")
        return ResultadoEntrevista(
            sesion_id=str(uuid.uuid4()),
            sistema=self.nombre,
            modulo=vsp.modulo,
            vsp_id=vsp.id,
            vsp_ground_truth=vsp.ground_truth_diagnostico,
            diagnostico_predicho=diagnostico,
            nodos_visitados=[],
            finalizado=True,
        )


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #


_PROMPT_DIRECTO = """Eres un entrevistador clinico que conduce una entrevista de
tamizaje psiquiatrico del modulo {modulo} ({criterios}).

Habla con el participante en espanol natural, sin terminos tecnicos. Tras
suficiente exploracion, emite tu conclusion como:

CONCLUSION: <positivo|negativo|parcial>

Al terminar, no continues la conversacion."""


def _es_cierre(texto: str) -> bool:
    return "CONCLUSION:" in texto.upper()


def _respuesta_vsp_para_turno(vsp: PerfilVSP, turno: int) -> str:
    """Devuelve la respuesta del VSP en cada turno, basada en sus narrativas.

    Para stubs: rotamos entre las narrativas. Para VSPs reales con muchas
    narrativas, se usaria una heuristica mas sofisticada.
    """
    nodos = list(vsp.narrativas_por_nodo.items())
    if not nodos:
        return "No sabria decir."
    nodo_id, narrativa = nodos[turno % len(nodos)]
    return narrativa


def _extraer_diagnostico(texto: str) -> str:
    upper = texto.upper()
    if "CONCLUSION: POSITIVO" in upper:
        return "positivo"
    if "CONCLUSION: NEGATIVO" in upper:
        return "negativo"
    if "CONCLUSION: PARCIAL" in upper:
        return "parcial"
    return "indeterminado"