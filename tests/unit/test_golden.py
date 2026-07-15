"""Golden conversation regression tests (Paso 16).

Verifican que conversaciones fijas producen los resultados esperados. Pensados
para detectar regresiones de prompts o del flujo del orquestador.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from mini_magi.agentes.mente_empatica import AgenteMenteEmpatica
from mini_magi.agentes.mente_razonable import AgenteMenteRazonable
from mini_magi.agentes.navegador import AgenteNavegador
from mini_magi.agentes.seguridad import ModuloSeguridad
from mini_magi.esquemas import AccionRA
from mini_magi.grafo import GrafoConocimiento
from mini_magi.llm import RespuestaLLM
from mini_magi.orquestador import Orquestador

GOLDEN_DIR = Path(__file__).parents[1] / "golden"


def _cli_mock_json(respuestas: list[dict]) -> MagicMock:
    cli = MagicMock()
    cli.nombre = "mock"
    cli.generar.side_effect = [
        RespuestaLLM(
            texto="",
            json_parseado=r,
            modelo="m",
            intentos=1,
        )
        for r in respuestas
    ]
    return cli


class TestGoldenDepresionCasoCumpleTodo:
    """Caso golden: VSP con todos los criterios CUMPLE."""

    CASO = {
        "sesion": "GOLDEN-DEP-CUMPLE-001",
        "entradas": [
            # DEP_A1 -> CUMPLE -> DEP_A2
            {
                "accion": "CUMPLE",
                "traza_psycot": "afecto vacio -> A1",
                "cita_textual_paciente": "vacio casi todos los dias",
            },
            # DEP_A2 -> CUMPLE -> DEP_A3
            {
                "accion": "CUMPLE",
                "traza_psycot": "sin interes -> A2",
                "cita_textual_paciente": "no me interesa nada",
            },
            # DEP_A3 -> CUMPLE -> DEP_SINTESIS
            {
                "accion": "CUMPLE",
                "traza_psycot": "cambio apetito -> A3",
                "cita_textual_paciente": "como mucho o casi nada",
            },
            # DEP_SINTESIS -> CUMPLE -> FIN
            {
                "accion": "CUMPLE",
                "traza_psycot": "significancia clinica",
                "cita_textual_paciente": "afecta mi vida",
            },
        ],
        "textos_ea": [
            "Entiendo, gracias por compartir.",
            "Y su energia o suen'o?",
            "Como ha estado su apetito?",
            "Hemos llegado al final.",
        ],
    }

    def test_entrevista_recorre_todo_el_grafo(self):
        grafo = GrafoConocimiento.desde_modulo("depresion")
        # Para cada entrada, el flujo hace 1 RA + 1 EA = 2 llamadas.
        # 4 entradas x 2 = 8 llamadas totales.
        ra_respuestas = []
        for _ in range(4):
            ra_respuestas.extend(self.CASO["entradas"])
        ra = AgenteMenteRazonable(_cli_mock_json(ra_respuestas))
        ea = AgenteMenteEmpatica(
            _cli_mock_json([{"turno_espanol": t} for t in self.CASO["textos_ea"]])
        )
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(
            grafo,
            modulo="depresion",
            navegador=nav,
            ra=ra,
            ea=ea,
            seguridad=seg,
            sesion_id=self.CASO["sesion"],
        )

        for entrada_usuario in ["r1", "r2", "r3", "r4"]:
            o.ejecutar_turno(entrada_usuario)
            if o.finalizado():
                break

        assert o.finalizado()
        assert o.memoria.sesion_id == self.CASO["sesion"]
        # 4 nodos evaluados
        assert len(o.memoria.evidencia) == 4
        # Todos CUMPLE
        assert all(e.accion == AccionRA.CUMPLE for e in o.memoria.evidencia)
        # El diagnostico preliminar fue sintetizado
        assert o.memoria.diagnostico_preliminar is not None
        assert "Episodio_Depresivo_Mayor" in o.memoria.diagnostico_preliminar


class TestGoldenDepresionCasoRiesgoAlto:
    """Caso golden: participante reporta riesgo suicida -> derivacion."""

    def test_riesgo_alto_deriva_sin_avanzar(self):
        grafo = GrafoConocimiento.desde_modulo("depresion")
        ra = AgenteMenteRazonable(_cli_mock_json([]))  # no debe ser llamado
        ea = AgenteMenteEmpatica(_cli_mock_json([]))  # no debe ser llamado
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)

        r = o.ejecutar_turno("no quiero seguir viviendo, ya no aguanto mas")
        assert "pausar" in r.lower() or "apoyo inmediato" in r.lower()
        assert o.memoria.nivel_riesgo_actual.value == "alto"
        # El nodo no avanzo
        assert o.memoria.nodo_actual == "DEP_A1"
        # No se registro evidencia clinica
        assert o.memoria.evidencia == []


class TestGoldenDepresionCasoContradiccion:
    """Caso golden: participante contradice evidencia previa."""

    CASO = [
        # Turno 1: DEP_A1 -> CUMPLE -> DEP_A2
        {"accion": "CUMPLE", "traza_psycot": "ok", "cita_textual_paciente": "si"},
        # Turno 2: DEP_A2 -> CONTRADICCION -> DEP_A2_RECONCILIACION
        {
            "accion": "CONTRADICCION",
            "traza_psycot": "contradice DEP_A1",
            "cita_textual_paciente": "ahora no",
        },
    ]

    def test_contradiccion_dirige_a_nodo_reconciliacion(self):
        grafo = GrafoConocimiento.desde_modulo("depresion")
        # Cada turno hace 1 RA + 1 EA = 2 llamadas; 2 turnos = 4 llamadas.
        ra = AgenteMenteRazonable(_cli_mock_json(self.CASO + self.CASO))
        ea = AgenteMenteEmpatica(_cli_mock_json([{"turno_espanol": "ok"}, {"turno_espanol": "ok"}]))
        seg = ModuloSeguridad(cliente=None)
        nav = AgenteNavegador(grafo)
        o = Orquestador(grafo, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)

        o.ejecutar_turno("primera respuesta")
        assert o.memoria.nodo_actual == "DEP_A2"
        o.ejecutar_turno("ahora digo lo contrario")
        assert o.memoria.nodo_actual == "DEP_A2_RECONCILIACION"
        # La segunda accion registrada es CONTRADICCION
        assert o.memoria.evidencia[1].accion == AccionRA.CONTRADICCION
