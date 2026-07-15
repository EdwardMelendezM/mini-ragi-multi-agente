"""Baseline 2: RAG textual.

El LLM recibe fragmentos de texto del DSM-5 recuperados por similitud
semantica (sin estructura de grafo).
"""

from __future__ import annotations

import uuid
from typing import Iterable

from ..grafo import GrafoConocimiento
from ..llm import ClienteLLM, ErrorLLM, Mensaje
from ..vsp import PerfilVSP
from .base_comun import ResultadoEntrevista, SistemaComparable
from .directo import _es_cierre, _extraer_diagnostico, _respuesta_vsp_para_turno

MAX_TURNOS_RAG = 12
TOPK_FRAGMENTOS = 3


class BaselineRAGTextual:
    """Recupera k fragmentos de texto del DSM-5 por turno y los inyecta al LLM."""

    nombre = "rag_textual"

    def __init__(
        self,
        grafo: GrafoConocimiento,
        cliente: ClienteLLM,
        embeddings: list[str] | None = None,
    ) -> None:
        """`embeddings` opcional: textos fuente. Por defecto se serializan los nodos."""
        self.grafo = grafo
        self.cliente = cliente
        self.fragmentos = embeddings if embeddings is not None else self._fragmentos_por_defecto()

    def ejecutar_entrevista_completa(self, vsp: PerfilVSP) -> ResultadoEntrevista:
        prompt_base = _PROMPT_RAG.format(
            modulo=vsp.modulo,
            fragmentos="\n---\n".join(self.fragmentos[:TOPK_FRAGMENTOS]),
        )
        mensajes = [Mensaje(rol="sistema", contenido=prompt_base)]
        for i in range(MAX_TURNOS_RAG):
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
            mensajes.append(Mensaje(rol="usuario", contenido=_respuesta_vsp_para_turno(vsp, i)))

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

    def _fragmentos_por_defecto(self) -> list[str]:
        """Serializa cada nodo como un fragmento textual."""
        return [
            f"Modulo {n.modulo}, criterio {n.criterio_dsm5}: {n.descripcion_clinica}"
            for n in self.grafo
        ]


# --------------------------------------------------------------------------- #
# Prompt                                                                      #
# --------------------------------------------------------------------------- #


_PROMPT_RAG = """Eres un entrevistador clinico que conduce una entrevista de
tamizaje psiquiatrico del modulo {modulo}.

Tienes acceso a los siguientes fragmentos de referencia del DSM-5:

{fragmentos}

Usa esa informacion para guiar la entrevista. Tras suficiente exploracion,
emite tu conclusion como:

CONCLUSION: <positivo|negativo|parcial>

Al terminar, no continues la conversacion."""