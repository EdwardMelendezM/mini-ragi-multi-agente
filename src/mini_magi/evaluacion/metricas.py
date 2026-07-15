"""Metricas de evaluacion (Paso 14) — DDx-ACC y CN-R.

Implementacion directa sobre ResultadoEntrevista (sin dependencias externas
para evitar acoplamiento). Tests estadisticos reales (McNemar, bootstrap)
son trabajo de Paso 16.
"""

from __future__ import annotations

from collections.abc import Iterable

from ..baselines import ResultadoEntrevista


def DDX_ACC(resultados: Iterable[ResultadoEntrevista]) -> float:
    """Exactitud diagnostica top-1: fraccion de predicciones que coinciden
    con el ground truth del VSP.
    """
    resultados = list(resultados)
    if not resultados:
        return 0.0
    aciertos = sum(1 for r in resultados if _coincide(r.diagnostico_predicho, r.vsp_ground_truth))
    return aciertos / len(resultados)


def CN_R(resultados: Iterable[ResultadoEntrevista]) -> float:
    """Recall de Nodos Criticos: fraccion de nodos criticos del camino DSM-5
    correcto que fueron visitados durante la entrevista.
    """
    resultados = list(resultados)
    if not resultados:
        return 0.0
    recalls = [recall_nodos_criticos(r) for r in resultados]
    return sum(recalls) / len(recalls)


def recall_nodos_criticos(resultado: ResultadoEntrevista) -> float:
    """Recall de nodos criticos para un solo ResultadoEntrevista.

    Los nodos criticos se derivan del ground_truth: si el VSP fue generado
    con vector de criterios que cumple el criterio X, X debe haber sido
    visitado para que el sistema "sepa" que se cumple.

    Doc 03 §3.14: en escala de tesis los nodos criticos se toman como
    las llaves del vector de criterios con valor True. Esto es una
    simplificacion consciente; el advisor puede refinar la definicion.
    """
    if not resultado.nodos_visitados:
        return 0.0
    # Reconstruir el set de nodos criticos a partir del ground_truth string.
    # Convencion: ground_truth = "<modulo>_positivo" o "_negativo" o "_parcial".
    visitados = set(resultado.nodos_visitados)
    # Sin acceso al vector original, usamos una heuristica: para el modulo
    # <MOD>, los nodos criticos son DEP_A1..A3 o TAG_A..C segun el modulo.
    criticos = nodo_critico_para_ground_truth(resultado.modulo, resultado.vsp_ground_truth)
    if not criticos:
        return 0.0
    aciertos = sum(1 for n in criticos if n in visitados)
    return aciertos / len(criticos)


def nodo_critico_para_ground_truth(modulo: str, ground_truth: str) -> list[str]:
    """Heuristica: devuelve los nodos esperados segun ground_truth y modulo.

    Por convencion de los grafos stub:
      - depresion: DEP_A1, DEP_A2, DEP_A3 (criterios principales)
      - tag: TAG_A, TAG_B, TAG_C
    """
    gt = ground_truth.lower()
    if "negativo" in gt:
        return []  # sin positivos: no hay nodos criticos que recordar
    if modulo.startswith("Epi") or modulo == "depresion" or modulo == "DEP_A1" or "Dep" in modulo:
        return ["DEP_A1", "DEP_A2", "DEP_A3"]
    if modulo.startswith("Tras") or modulo == "tag" or "TAG" in modulo.upper():
        return ["TAG_A", "TAG_B", "TAG_C"]
    return []


def _coincide(predicho: str, ground_truth: str) -> bool:
    """Comparacion tolerante: normaliza prefijos de modulo."""
    if not predicho or not ground_truth:
        return False

    # Normalizar: '_positivo' -> 'positivo', etc.
    def norm(s: str) -> str:
        s = s.lower()
        for suf in ("_positivo", "_negativo", "_parcial"):
            if s.endswith(suf):
                return suf.lstrip("_")
        return s

    p = norm(predicho)
    g = norm(ground_truth)
    return p == g


__all__ = ["DDX_ACC", "CN_R", "recall_nodos_criticos", "nodo_critico_para_ground_truth"]
