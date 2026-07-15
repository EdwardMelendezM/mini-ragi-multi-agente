"""Tests para el walking skeleton del orquestador (Paso 4)."""

import pytest

from mini_magi.grafo import GrafoConocimiento, SENTINEL_FIN
from mini_magi.orquestador import Orquestador


@pytest.fixture
def grafo_dep() -> GrafoConocimiento:
    return GrafoConocimiento.desde_modulo("depresion")


class TestOrquestadorSkeleton:
    def test_crea_sesion_con_sesion_id_y_primer_nodo(self, grafo_dep):
        o = Orquestador(grafo_dep, modulo="depresion")
        assert o.memoria.sesion_id
        assert o.memoria.modulo_activo == "Episodio_Depresivo_Mayor"
        assert o.memoria.nodo_actual == "DEP_A1"
        assert o.memoria.evidencia == []
        assert o.memoria.nivel_riesgo_actual.value == "ninguno"

    def test_turno_inicial_pregunta_primer_nodo(self, grafo_dep):
        o = Orquestador(grafo_dep, modulo="depresion")
        assert o.turno_inicial() == grafo_dep.obtener("DEP_A1").pregunta_base_es

    def test_ejecutar_turno_avanza_segun_politica_cumple(self, grafo_dep):
        o = Orquestador(grafo_dep, modulo="depresion")
        respuesta = o.ejecutar_turno("si, casi todos los dias")
        assert o.memoria.nodo_actual == "DEP_A2"
        assert respuesta == grafo_dep.obtener("DEP_A2").pregunta_base_es
        assert len(o.memoria.historial_turnos) == 1
        assert o.memoria.historial_turnos[0].hablante == "participante"

    def test_recorre_todo_el_grafo_y_termina_en_fin(self, grafo_dep):
        o = Orquestador(grafo_dep, modulo="depresion")
        assert not o.finalizado()
        # Avanza deterministicamente siguiendo CUMPLE hasta FIN.
        for _ in range(20):
            if o.finalizado():
                break
            o.ejecutar_turno("si")
        assert o.finalizado()
        assert o.memoria.nodo_actual == SENTINEL_FIN
        assert o.memoria.diagnostico_preliminar is not None

    def test_sesion_id_personalizado(self, grafo_dep):
        o = Orquestador(grafo_dep, modulo="depresion", sesion_id="SES-123")
        assert o.memoria.sesion_id == "SES-123"

    def test_modulo_inexistente_falla(self, grafo_dep):
        with pytest.raises(ValueError):
            Orquestador(grafo_dep, modulo="inexistente")

    def test_alias_tag(self):
        g = GrafoConocimiento.desde_modulo("tag")
        o = Orquestador(g, modulo="tag")
        assert o.memoria.nodo_actual == "TAG_A"