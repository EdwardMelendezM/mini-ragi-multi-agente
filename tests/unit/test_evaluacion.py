"""Tests para el harness de evaluacion (Paso 14)."""

from mini_magi.baselines import ResultadoEntrevista
from mini_magi.evaluacion import (
    CN_R,
    DDX_ACC,
    nodo_critico_para_ground_truth,
    recall_nodos_criticos,
)


def _r(
    sistema: str,
    predicho: str,
    gt: str,
    nodos: list[str],
    modulo: str = "Episodio_Depresivo_Mayor",
) -> ResultadoEntrevista:
    return ResultadoEntrevista(
        sesion_id=f"s-{sistema}-{predicho}",
        sistema=sistema,
        modulo=modulo,
        vsp_id="v",
        vsp_ground_truth=gt,
        diagnostico_predicho=predicho,
        nodos_visitados=nodos,
        finalizado=True,
    )


class TestDDxACC:
    def test_todos_aciertan(self):
        rs = [
            _r("a", "positivo", "Episodio_Depresivo_Mayor_positivo", ["DEP_A1"]),
            _r("a", "negativo", "Episodio_Depresivo_Mayor_negativo", []),
        ]
        assert DDX_ACC(rs) == 1.0

    def test_ninguno_acierta(self):
        rs = [
            _r("a", "negativo", "Episodio_Depresivo_Mayor_positivo", ["DEP_A1"]),
            _r("a", "positivo", "Episodio_Depresivo_Mayor_negativo", []),
        ]
        assert DDX_ACC(rs) == 0.0

    def test_mezcla(self):
        rs = [
            _r("a", "positivo", "Episodio_Depresivo_Mayor_positivo", ["DEP_A1"]),
            _r("a", "negativo", "Episodio_Depresivo_Mayor_negativo", []),
            _r("a", "positivo", "Episodio_Depresivo_Mayor_negativo", []),  # falla
        ]
        assert abs(DDX_ACC(rs) - 2 / 3) < 1e-9

    def test_lista_vacia(self):
        assert DDX_ACC([]) == 0.0

    def test_prediccion_vacia_no_acierta(self):
        rs = [_r("a", "", "Episodio_Depresivo_Mayor_positivo", [])]
        assert DDX_ACC(rs) == 0.0


class TestCNR:
    def test_visito_todos_los_criticos(self):
        rs = [
            _r(
                "a",
                "positivo",
                "Episodio_Depresivo_Mayor_positivo",
                ["DEP_A1", "DEP_A2", "DEP_A3", "DEP_SINTESIS", "FIN"],
            )
        ]
        assert recall_nodos_criticos(rs[0]) == 1.0
        assert CN_R(rs) == 1.0

    def test_visito_algunos(self):
        rs = [_r("a", "positivo", "Episodio_Depresivo_Mayor_positivo", ["DEP_A1", "DEP_A2"])]
        assert abs(recall_nodos_criticos(rs[0]) - 2 / 3) < 1e-9

    def test_ground_truth_negativo_no_tiene_nodos_criticos(self):
        # Por convencion del harness, un negativo no exige recordar nodos
        # positivos. Pero el CN-R siempre divide por la cantidad esperada:
        # si la lista es vacia, devolvemos 0.0 (definicion defensiva).
        rs = [_r("a", "negativo", "Episodio_Depresivo_Mayor_negativo", [])]
        assert CN_R(rs) == 0.0

    def test_modulo_tag(self):
        rs = [
            _r(
                "a",
                "positivo",
                "Trastorno_Ansiedad_Generalizada_positivo",
                ["TAG_A", "TAG_B", "TAG_C"],
                modulo="Trastorno_Ansiedad_Generalizada",
            )
        ]
        assert recall_nodos_criticos(rs[0]) == 1.0

    def test_sin_nodos_visitados(self):
        rs = [_r("a", "positivo", "Episodio_Depresivo_Mayor_positivo", [])]
        assert recall_nodos_criticos(rs[0]) == 0.0


class TestNodosCriticosHelper:
    def test_depresion_positivo(self):
        assert nodo_critico_para_ground_truth(
            "Episodio_Depresivo_Mayor", "Episodio_Depresivo_Mayor_positivo"
        ) == ["DEP_A1", "DEP_A2", "DEP_A3"]

    def test_tag_positivo(self):
        assert nodo_critico_para_ground_truth(
            "Trastorno_Ansiedad_Generalizada",
            "Trastorno_Ansiedad_Generalizada_positivo",
        ) == ["TAG_A", "TAG_B", "TAG_C"]

    def test_negativo(self):
        assert nodo_critico_para_ground_truth("DEP", "DEP_negativo") == []


class TestComparabilidadSistemas:
    def test_ddx_acc_compara_dos_sistemas(self):
        rs_a = [
            _r("a", "positivo", "Episodio_Depresivo_Mayor_positivo", ["DEP_A1"]),
            _r("a", "positivo", "Episodio_Depresivo_Mayor_positivo", ["DEP_A1"]),
            _r("a", "negativo", "Episodio_Depresivo_Mayor_negativo", []),
        ]
        rs_b = [
            _r("b", "positivo", "Episodio_Depresivo_Mayor_positivo", ["DEP_A1"]),
            _r("b", "negativo", "Episodio_Depresivo_Mayor_positivo", ["DEP_A1"]),
            _r("b", "negativo", "Episodio_Depresivo_Mayor_negativo", []),
        ]
        # a: 3/3, b: 2/3
        assert DDX_ACC(rs_a) == 1.0
        assert abs(DDX_ACC(rs_b) - 2 / 3) < 1e-9
