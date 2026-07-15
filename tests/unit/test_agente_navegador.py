"""Tests para AgenteNavegador (Paso 5)."""

import pytest

from mini_magi.agentes.navegador import AgenteNavegador
from mini_magi.esquemas import AccionRA
from mini_magi.grafo import GrafoConocimiento


@pytest.fixture
def grafo() -> GrafoConocimiento:
    return GrafoConocimiento.desde_modulo("depresion")


@pytest.fixture
def navegador(grafo) -> AgenteNavegador:
    return AgenteNavegador(grafo)


class TestNavegador:
    @pytest.mark.parametrize(
        "nodo_origen,accion,siguiente_esperado",
        [
            ("DEP_A1", AccionRA.CUMPLE, "DEP_A2"),
            ("DEP_A1", AccionRA.NO_CUMPLE, "DEP_A2"),
            ("DEP_A1", AccionRA.MAS_DETALLE, "DEP_A1_ACLARACION"),
            ("DEP_A1", AccionRA.CONTRADICCION, "DEP_A1_RECONCILIACION"),
            ("DEP_A2", AccionRA.CUMPLE, "DEP_A3"),
            ("DEP_A3", AccionRA.CUMPLE, "DEP_SINTESIS"),
            ("DEP_SINTESIS", AccionRA.CUMPLE, "FIN"),
            ("DEP_SINTESIS", AccionRA.NO_CUMPLE, "FIN"),
        ],
    )
    def test_todas_las_acciones(self, navegador, nodo_origen, accion, siguiente_esperado):
        assert navegador.siguiente_nodo(nodo_origen, accion) == siguiente_esperado

    def test_camino_feliz_sin_llm(self, navegador):
        # Solo verifica que la secuencia es determinista y no llama a nada externo.
        # Si en el futuro se introduce fallback LLM, este test rompe y obliga a
        # actualizar el contrato.
        ruta = ["DEP_A1"]
        while ruta[-1] != "FIN":
            ruta.append(navegador.siguiente_nodo(ruta[-1], AccionRA.CUMPLE))
        assert ruta == ["DEP_A1", "DEP_A2", "DEP_A3", "DEP_SINTESIS", "FIN"]

    def test_nodo_inexistente_lanza_keyerror(self, navegador):
        with pytest.raises(KeyError):
            navegador.siguiente_nodo("DEP_FANTASMA", AccionRA.CUMPLE)

    def test_repr(self, navegador):
        r = repr(navegador)
        assert "AgenteNavegador" in r
        assert str(len(navegador.grafo)) in r
