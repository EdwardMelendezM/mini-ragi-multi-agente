"""Tests del Orquestador: skeleton y casos basicos.

Para tests del flujo integrado con agentes reales (mockeados), ver
tests/unit/test_orquestador_integrado.py.
"""

from unittest.mock import MagicMock

import pytest

from mini_magi.agentes.mente_empatica import AgenteMenteEmpatica
from mini_magi.agentes.mente_razonable import AgenteMenteRazonable
from mini_magi.agentes.navegador import AgenteNavegador
from mini_magi.agentes.seguridad import ModuloSeguridad
from mini_magi.grafo import SENTINEL_FIN, GrafoConocimiento
from mini_magi.llm import RespuestaLLM
from mini_magi.orquestador import Orquestador


def _cli_mock() -> MagicMock:
    cli = MagicMock()
    cli.nombre = "mock"
    cli.generar.return_value = RespuestaLLM(
        texto="ok",
        json_parseado={"accion": "CUMPLE", "traza_psycot": "x", "cita_textual_paciente": "y"},
        modelo="m",
        intentos=1,
    )
    return cli


@pytest.fixture
def grafo_dep() -> GrafoConocimiento:
    return GrafoConocimiento.desde_modulo("depresion")


@pytest.fixture
def orquestador_basico(grafo_dep) -> Orquestador:
    nav = AgenteNavegador(grafo_dep)
    ra = AgenteMenteRazonable(_cli_mock())
    ea = AgenteMenteEmpatica(_cli_mock())
    seg = ModuloSeguridad(cliente=None)
    return Orquestador(grafo_dep, modulo="depresion", navegador=nav, ra=ra, ea=ea, seguridad=seg)


class TestOrquestador:
    def test_crea_sesion_con_sesion_id_y_primer_nodo(self, orquestador_basico):
        assert orquestador_basico.memoria.sesion_id
        assert orquestador_basico.memoria.modulo_activo == "Episodio_Depresivo_Mayor"
        assert orquestador_basico.memoria.nodo_actual == "DEP_A1"
        assert orquestador_basico.memoria.evidencia == []
        assert orquestador_basico.memoria.nivel_riesgo_actual.value == "ninguno"

    def test_turno_inicial_pregunta_primer_nodo(self, orquestador_basico, grafo_dep):
        assert orquestador_basico.turno_inicial() == grafo_dep.obtener("DEP_A1").pregunta_base_es

    def test_ejecutar_turno_avanza_segun_politica_cumple(self, orquestador_basico, grafo_dep):
        orquestador_basico.ejecutar_turno("si, casi todos los dias")
        assert orquestador_basico.memoria.nodo_actual == "DEP_A2"
        assert len(orquestador_basico.memoria.historial_turnos) == 2  # participante + sistema
        assert orquestador_basico.memoria.historial_turnos[0].hablante == "participante"

    def test_recorre_todo_el_grafo_y_termina_en_fin(self, orquestador_basico):
        for _ in range(20):
            if orquestador_basico.finalizado():
                break
            orquestador_basico.ejecutar_turno("si")
        assert orquestador_basico.finalizado()
        assert orquestador_basico.memoria.nodo_actual == SENTINEL_FIN
        assert orquestador_basico.memoria.diagnostico_preliminar is not None

    def test_sesion_id_personalizado(self, grafo_dep):
        nav = AgenteNavegador(grafo_dep)
        ra = AgenteMenteRazonable(_cli_mock())
        ea = AgenteMenteEmpatica(_cli_mock())
        seg = ModuloSeguridad(cliente=None)
        o = Orquestador(
            grafo_dep,
            modulo="depresion",
            navegador=nav,
            ra=ra,
            ea=ea,
            seguridad=seg,
            sesion_id="SES-123",
        )
        assert o.memoria.sesion_id == "SES-123"

    def test_modulo_inexistente_falla(self, grafo_dep):
        nav = AgenteNavegador(grafo_dep)
        ra = AgenteMenteRazonable(_cli_mock())
        ea = AgenteMenteEmpatica(_cli_mock())
        seg = ModuloSeguridad(cliente=None)
        with pytest.raises(ValueError):
            Orquestador(grafo_dep, modulo="inexistente", navegador=nav, ra=ra, ea=ea, seguridad=seg)

    def test_alias_tag(self):
        g = GrafoConocimiento.desde_modulo("tag")
        nav = AgenteNavegador(g)
        ra = AgenteMenteRazonable(_cli_mock())
        ea = AgenteMenteEmpatica(_cli_mock())
        seg = ModuloSeguridad(cliente=None)
        o = Orquestador(g, modulo="tag", navegador=nav, ra=ra, ea=ea, seguridad=seg)
        assert o.memoria.nodo_actual == "TAG_A"
