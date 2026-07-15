"""Tests para GrafoConocimiento (Paso 3)."""

import json
from pathlib import Path

import pytest

from mini_magi.grafo import GrafoConocimiento, IntegrityError

NODO_VALIDO = {
    "id": "DEP_A1",
    "modulo": "DEP",
    "criterio_dsm5": "A1",
    "descripcion_clinica": "x",
    "pregunta_base_es": "x",
    "pregunta_aclaratoria_es": "x",
    "calificador_temporal": {"duracion_minima_dias": 14, "frecuencia_requerida": "casi_diaria"},
    "criterios_exclusion": [],
    "transiciones": {
        "CUMPLE": "DEP_A2",
        "NO_CUMPLE": "DEP_A2",
        "MAS_DETALLE": "DEP_A1_ACLARACION",
        "CONTRADICCION": "DEP_A1_RECONCILIACION",
    },
}


def _grafo_minimo(tmp_path: Path, nodos: list[dict]) -> Path:
    ruta = tmp_path / "grafo.json"
    ruta.write_text(json.dumps({"modulo": "TEST", "nodos": nodos}), encoding="utf-8")
    return ruta


class TestCarga:
    def test_carga_grafo_stub_depresion(self):
        ruta = (
            Path(__file__).parents[2] / "src" / "mini_magi" / "grafo" / "datos" / "depresion.json"
        )
        g = GrafoConocimiento.desde_json(ruta)
        assert len(g) > 0
        assert "DEP_A1" in g
        assert "DEP_A1" in g.ids()

    def test_carga_grafo_stub_tag(self):
        ruta = Path(__file__).parents[2] / "src" / "mini_magi" / "grafo" / "datos" / "tag.json"
        g = GrafoConocimiento.desde_json(ruta)
        assert "TAG_A" in g

    def test_desde_modulo_built_in(self):
        g = GrafoConocimiento.desde_modulo("depresion")
        assert "DEP_A1" in g

    def test_archivo_inexistente(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            GrafoConocimiento.desde_json(tmp_path / "no_existe.json")


class TestIntegridad:
    def test_transicion_a_nodo_inexistente_falla(self, tmp_path):
        malo = {
            **NODO_VALIDO,
            "transiciones": {
                "CUMPLE": "NO_EXISTE",
                "NO_CUMPLE": "NO_EXISTE",
                "MAS_DETALLE": "NO_EXISTE",
                "CONTRADICCION": "NO_EXISTE",
            },
        }
        ruta = _grafo_minimo(tmp_path, [malo])
        with pytest.raises(IntegrityError):
            GrafoConocimiento.desde_json(ruta)

    def test_transicion_a_FIN_es_valida(self, tmp_path):
        fin = {
            **NODO_VALIDO,
            "id": "DEP_FIN",
            "transiciones": {
                "CUMPLE": "FIN",
                "NO_CUMPLE": "FIN",
                "MAS_DETALLE": "FIN",
                "CONTRADICCION": "FIN",
            },
        }
        ruta = _grafo_minimo(tmp_path, [fin])
        g = GrafoConocimiento.desde_json(ruta)
        assert "DEP_FIN" in g

    def test_ids_duplicados_fallan(self, tmp_path):
        a = {**NODO_VALIDO, "id": "DEP_X"}
        b = {**NODO_VALIDO, "id": "DEP_X"}
        ruta = _grafo_minimo(tmp_path, [a, b])
        with pytest.raises(IntegrityError):
            GrafoConocimiento.desde_json(ruta)

    def test_nodo_invalido_por_esquema_falla(self, tmp_path):
        malo = {**NODO_VALIDO}
        malo.pop("transiciones")
        ruta = _grafo_minimo(tmp_path, [malo])
        with pytest.raises((ValueError, Exception)):  # ValidationError o json
            GrafoConocimiento.desde_json(ruta)


class TestAcceso:
    def test_obtener_y_contains(self):
        g = GrafoConocimiento.desde_modulo("depresion")
        nodo = g.obtener("DEP_A1")
        assert nodo.id == "DEP_A1"
        assert "DEP_A1" in g
        assert "DEP_FANTASMA" not in g

    def test_obtener_inexistente_lanza_keyerror(self):
        g = GrafoConocimiento.desde_modulo("depresion")
        with pytest.raises(KeyError):
            g.obtener("DEP_FANTASMA")

    def test_iterar(self):
        g = GrafoConocimiento.desde_modulo("depresion")
        nodos = list(g)
        assert len(nodos) == len(g)
