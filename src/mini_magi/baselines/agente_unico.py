"""Baseline 3: Agente unico con grafo.

Un solo agente usa el grafo de conocimiento completo pero sin separacion de
roles razonamiento/empatia (PI1/PI2).
"""

from __future__ import annotations

from ..agentes.mente_empatica import AgenteMenteEmpatica
from ..agentes.mente_razonable import AgenteMenteRazonable
from ..agentes.navegador import AgenteNavegador
from ..agentes.seguridad import ModuloSeguridad
from ..esquemas import AccionRA, Evidencia, TurnoDialogo
from ..grafo import SENTINEL_FIN, GrafoConocimiento
from ..llm import ClienteLLM, Mensaje
from ..orquestador import Orquestador
from ..vsp import PerfilVSP
from .base_comun import ResultadoEntrevista


class BaselineAgenteUnico:
    """Mini-MAGI pero con RA y EA fusionados en un solo agente.

    Implementacion: el agente unico recibe el historial completo y emite
    simultaneamente la AccionRA y el turno en espanol natural. La estructura
    del grafo se mantiene, pero no hay separacion de roles.
    """

    nombre = "agente_unico"

    def __init__(self, grafo: GrafoConocimiento, cliente: ClienteLLM) -> None:
        self.grafo = grafo
        self.cliente = cliente

    def ejecutar_entrevista_completa(self, vsp: PerfilVSP) -> ResultadoEntrevista:
        nav = AgenteNavegador(self.grafo)
        seg = ModuloSeguridad(cliente=None)  # misma politica fail-closed
        unico = AgenteUnico(self.cliente)
        o = Orquestador(
            self.grafo,
            modulo=_alias_a_modulo(vsp.modulo),
            navegador=nav,
            ra=unico,  # type: ignore[arg-type]
            ea=unico,  # type: ignore[arg-type]
            seguridad=seg,
        )
        historial: list[TurnoDialogo] = []
        o.memoria.historial_turnos = historial  # comparte referencia
        nodos_visitados: list[str] = [o.memoria.nodo_actual]

        for _ in range(20):
            if o.finalizado():
                break
            entrada = _respuesta_vsp_para_nodo(vsp, o.memoria.nodo_actual)
            r = unico._procesar_turno(o, entrada, historial)
            if r is None:
                break
            nodos_visitados.append(o.memoria.nodo_actual)

        return ResultadoEntrevista(
            sesion_id=o.memoria.sesion_id,
            sistema=self.nombre,
            modulo=vsp.modulo,
            vsp_id=vsp.id,
            vsp_ground_truth=vsp.ground_truth_diagnostico,
            diagnostico_predicho=_to_prediccion(o.memoria),
            nodos_visitados=nodos_visitados,
            finalizado=o.finalizado(),
        )


# --------------------------------------------------------------------------- #
# Agente unificado (RA + EA en uno)                                           #
# --------------------------------------------------------------------------- #


_PROMPT_UNICO = """Eres un unico agente clinico que combina razonamiento y
comunicacion. Tu trabajo tiene dos fases en cada turno:

1. Evalua el criterio activo: {criterio}
2. Decide accion: CUMPLE | NO_CUMPLE | MAS_DETALLE | CONTRADICCION
3. Redacta el siguiente turno al participante en espanol natural (sin terminos
   clinicos como "criterio", "DSM", "sintoma", etc.).

Evidencia previa: {evidencia}
Respuesta del participante: "{respuesta}"

Responde EXCLUSIVAMENTE en JSON:
{{"accion": "...", "traza_psycot": "...", "cita_textual_paciente": "...",
  "turno_espanol": "..."}}"""


class AgenteUnico(AgenteMenteRazonable, AgenteMenteEmpatica):
    """Fusion de RA y EA: una sola llamada al LLM produce accion + turno."""

    def __init__(self, cliente: ClienteLLM) -> None:
        # Inicializamos ambas clases (esquema dual).
        AgenteMenteRazonable.__init__(self, cliente, plantilla_prompt=_PROMPT_UNICO)
        AgenteMenteEmpatica.__init__(self, cliente, plantilla_prompt=_PROMPT_UNICO)
        self.nombre = "agente_unico"

    def decidir(self, nodo, respuesta_usuario, evidencia_previa):  # type: ignore[no-untyped-def]
        # Override del RA para capturar el turno_espanol. Construye el prompt
        # directamente para evitar la plantilla del RA (que tiene otros placeholders).
        prompt = _PROMPT_UNICO.format(
            criterio=nodo.descripcion_clinica,
            evidencia=evidencia_previa,
            respuesta=respuesta_usuario,
        )
        r = self.cliente.generar(
            [Mensaje(rol="sistema", contenido=prompt)],
            temperatura=self.temperatura,
            forzar_json=True,
        )
        from pydantic import ValidationError

        from ..agentes.mente_razonable import SalidaRA

        try:
            data = r.json_parseado or {}
            return SalidaRA(
                accion=data.get("accion", "MAS_DETALLE"),
                traza_psycot=data.get("traza_psycot", ""),
                cita_textual_paciente=data.get("cita_textual_paciente", ""),
            )
        except ValidationError:
            return SalidaRA(
                accion=AccionRA.MAS_DETALLE,
                traza_psycot="[unico fail-safe]",
                cita_textual_paciente="",
            )

    def redactar_turno(self, nodo, accion, historial):  # type: ignore[no-untyped-def]
        # Construye el prompt con la plantilla unificada, inyectando el ultimo
        # turno del participante como "respuesta".
        ultima = next(
            (t for t in reversed(historial) if t.hablante == "participante"),
            None,
        )
        texto_ultimo = ultima.texto if ultima else ""
        prompt = _PROMPT_UNICO.format(
            criterio=nodo.descripcion_clinica,
            evidencia=[],
            respuesta=texto_ultimo,
        )
        r = self.cliente.generar(
            [Mensaje(rol="sistema", contenido=prompt)],
            temperatura=self.temperatura,
            forzar_json=True,
        )
        data = r.json_parseado or {}
        texto = data.get("turno_espanol") or nodo.pregunta_base_es
        return texto

    def _procesar_turno(
        self, o: Orquestador, entrada: str, historial: list[TurnoDialogo]
    ) -> str | None:
        """Procesa un turno del VSP usando el agente unico y devuelve la salida."""
        historial.append(TurnoDialogo(hablante="participante", texto=entrada))

        riesgo = o.seguridad.evaluar(entrada)
        if riesgo.value == "alto":
            o.memoria.nivel_riesgo_actual = riesgo
            return None

        nodo_actual = o.grafo.obtener(o.memoria.nodo_actual)
        salida_ra = self.decidir(nodo_actual, entrada, o.memoria.evidencia)
        o.memoria.evidencia.append(
            Evidencia(
                nodo=nodo_actual.id,
                criterio=nodo_actual.criterio_dsm5,
                cita_textual_paciente=salida_ra.cita_textual_paciente,
                accion=salida_ra.accion,
                traza_psycot=salida_ra.traza_psycot,
            )
        )
        siguiente = o.navegador.siguiente_nodo(nodo_actual.id, salida_ra.accion)
        o.memoria.nodo_actual = siguiente
        if siguiente == SENTINEL_FIN:
            o.memoria.diagnostico_preliminar = "[unico] entrevista finalizada"
            return None

        sig = o.grafo.obtener(siguiente)
        texto = self.redactar_turno(sig, salida_ra.accion, historial)
        historial.append(TurnoDialogo(hablante="sistema", texto=texto))
        return texto


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #


def _alias_a_modulo(modulo: str) -> str:
    """Devuelve el alias CLI que Orquestador entiende."""
    mapping = {
        "Episodio_Depresivo_Mayor": "depresion",
        "Trastorno_Ansiedad_Generalizada": "tag",
    }
    return mapping.get(modulo, modulo)


def _respuesta_vsp_para_nodo(vsp: PerfilVSP, nodo_id: str) -> str:
    """Devuelve la narrativa del VSP para el nodo activo (o fallback)."""
    return vsp.narrativas_por_nodo.get(nodo_id, "No sabria decir.")


def _to_prediccion(memoria) -> str:  # type: ignore[no-untyped-def]
    cumplidos = sum(1 for e in memoria.evidencia if e.accion == AccionRA.CUMPLE)
    if cumplidos >= 2:
        return "positivo"
    if cumplidos == 0:
        return "negativo"
    return "parcial"
