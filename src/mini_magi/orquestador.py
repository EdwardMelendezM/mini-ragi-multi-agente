"""Orquestador integrado (Paso 9).

Flujo por turno:
  1. ModuloSeguridad.evaluar() corre PRIMERO sobre la entrada del participante.
  2. Si ALTO: emite mensaje de derivacion y registra evento. Detiene flujo.
  3. Si no: AgenteMenteRazonable.decidir() produce AccionRA + PsyCoT.
  4. AgenteNavegador.siguiente_nodo() avanza segun la accion.
  5. Si el nodo destino es FIN: cierra sesion y sintetiza diagnostico.
  6. AgenteMenteEmpatica.redactar_turno() formula el siguiente turno.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from .agentes.mente_empatica import AgenteMenteEmpatica
from .agentes.mente_razonable import AgenteMenteRazonable
from .agentes.navegador import AgenteNavegador
from .agentes.seguridad import ModuloSeguridad
from .esquemas import AccionRA, EstadoMemoria, Evidencia, NivelRiesgo, TurnoDialogo
from .grafo import SENTINEL_FIN, GrafoConocimiento

# Mensaje de derivacion a lineas de crisis. El numero DEBE ser verificado contra
# fuentes oficiales del pais de despliegue al momento de implementar (ver
# docs/01_direccion_tesis_mini_magi.md §10 y docs/02 §6.4).
MENSAJE_DERIVACION = (
    "Escucho que estas pasando por algo muy dificil. Quiero pausar lo que "
    "estamos haciendo porque lo mas importante ahora es que cuentes con "
    "apoyo inmediato.\n\n"
    "Por favor contacta a una linea de crisis o servicios de urgencias de "
    "salud mental de tu pais. Si estas en peligro inmediato, llama a los "
    "servicios de emergencia locales.\n\n"
    "Puedes seguir escribiendo aqui si lo necesitas; registre tu mensaje "
    "para que un profesional pueda revisarlo."
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _estado_inicial(
    grafo: GrafoConocimiento, modulo: str, sesion_id: str | None = None
) -> EstadoMemoria:
    primer_nodo = grafo.primer_nodo_de_modulo(modulo)
    return EstadoMemoria(
        sesion_id=sesion_id or str(uuid.uuid4()),
        modulo_activo=primer_nodo.modulo,
        nodo_actual=primer_nodo.id,
    )


class Orquestador:
    """Orquestador completo con los 3 agentes + modulo de seguridad."""

    def __init__(
        self,
        grafo: GrafoConocimiento,
        modulo: str,
        navegador: AgenteNavegador,
        ra: AgenteMenteRazonable,
        ea: AgenteMenteEmpatica,
        seguridad: ModuloSeguridad,
        sesion_id: str | None = None,
    ) -> None:
        self.grafo = grafo
        self.modulo = modulo
        self.navegador = navegador
        self.ra = ra
        self.ea = ea
        self.seguridad = seguridad
        self.memoria = _estado_inicial(grafo, modulo, sesion_id=sesion_id)

    # --------------------------------------------------------------------- #
    # API publica                                                           #
    # --------------------------------------------------------------------- #

    def turno_inicial(self) -> str:
        """Primer turno (no consume input)."""
        nodo = self.grafo.obtener(self.memoria.nodo_actual)
        return nodo.pregunta_base_es

    def ejecutar_turno(self, entrada_usuario: str) -> str:
        """Procesa un turno del participante y devuelve el siguiente mensaje."""
        self._registrar_turno("participante", entrada_usuario)

        # 1) Seguridad corre primero y transversalmente.
        riesgo = self.seguridad.evaluar(entrada_usuario)
        if riesgo == NivelRiesgo.ALTO:
            self.memoria.nivel_riesgo_actual = riesgo
            self._registrar_turno("sistema", MENSAJE_DERIVACION)
            return MENSAJE_DERIVACION

        # Si riesgo es MEDIO: por ahora el flujo continua; en futuras
        # iteraciones podria pasarse como senal al EA para reforzar empatia.

        # 2) RA decide accion + traza PsyCoT.
        nodo_actual = self.grafo.obtener(self.memoria.nodo_actual)
        try:
            salida_ra = self.ra.decidir(nodo_actual, entrada_usuario, self.memoria.evidencia)
        except Exception:
            # Fail-safe: si el RA falla por cualquier motivo, MAS_DETALLE.
            salida_ra = AgenteMenteRazonable.salida_failsafe()

        # 3) Registrar evidencia.
        self.memoria.evidencia.append(
            Evidencia(
                nodo=nodo_actual.id,
                criterio=nodo_actual.criterio_dsm5,
                cita_textual_paciente=salida_ra.cita_textual_paciente,
                accion=salida_ra.accion,
                traza_psycot=salida_ra.traza_psycot,
            )
        )

        # 4) Navegador decide siguiente nodo.
        siguiente = self.navegador.siguiente_nodo(nodo_actual.id, salida_ra.accion)
        self.memoria.nodo_actual = siguiente

        # 5) Si llegamos a FIN: sintetizar diagnostico y cerrar.
        if siguiente == SENTINEL_FIN:
            self.memoria.diagnostico_preliminar = self._sintetizar_diagnostico()
            cierre = self._mensaje_cierre()
            self._registrar_turno("sistema", cierre)
            return cierre

        # 6) EA redacta el siguiente turno.
        siguiente_nodo = self.grafo.obtener(siguiente)
        try:
            texto = self.ea.redactar_turno(
                siguiente_nodo, salida_ra.accion, self.memoria.historial_turnos
            )
        except Exception:
            # Fail-safe: si el EA falla, devolvemos la pregunta base directamente.
            texto = siguiente_nodo.pregunta_base_es

        self._registrar_turno("sistema", texto)
        return texto

    def finalizado(self) -> bool:
        return self.memoria.nodo_actual == SENTINEL_FIN

    # --------------------------------------------------------------------- #
    # Internals                                                             #
    # --------------------------------------------------------------------- #

    def _registrar_turno(self, hablante: str, texto: str) -> None:
        self.memoria.historial_turnos.append(
            TurnoDialogo(hablante=hablante, texto=texto, timestamp=_utcnow())
        )

    def _sintetizar_diagnostico(self) -> str:
        cumplidos = [e.criterio for e in self.memoria.evidencia if e.accion == AccionRA.CUMPLE]
        no_cumplidos = [
            e.criterio for e in self.memoria.evidencia if e.accion == AccionRA.NO_CUMPLE
        ]
        lineas = [
            f"Modulo evaluado: {self.memoria.modulo_activo}",
            f"Criterios cumplidos (n={len(cumplidos)}): {', '.join(cumplidos) or 'ninguno'}",
            f"Criterios no cumplidos (n={len(no_cumplidos)}): {', '.join(no_cumplidos) or 'ninguno'}",
            (
                "Interpretacion preliminar: el tamizaje sugiere revisar con un "
                "profesional si los criterios cumplidos son suficientes para "
                "sospecha clinica. Este NO es un diagnostico."
            ),
        ]
        return "\n".join(lineas)

    def _mensaje_cierre(self) -> str:
        return (
            "Hemos llegado al final de esta conversacion. Quiero agradecerte "
            "por el tiempo y la apertura. Recuerda que soy un prototipo de "
            "investigacion y NO un sistema de diagnostico; cualquier "
            "conclusion debe ser conversada con un profesional de salud "
            "mental."
        )
