"""Runner de experimentos (Paso 15).

Carga un YAML de configuracion y construye el sistema correspondiente
(usando las componentes habilitadas). Pensado para correr batch con el
mismo corpus VSP.

Uso:
    python -m mini_magi.scripts.run_experiment --config experimentos/config_principal.yaml \\
        --vsp-dir corpus_v1/

Nota: este script existe como punto de entrada para que el orquestador de
experimentos corra todos los configs sin tocar codigo de los agentes.
La implementacion detallada de la bateria (con VSPs reales, metricas y
analisis estadistico) se hara en Paso 16/17.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Cargar .env al importar para que las API keys esten disponibles al
# construir clientes LLM. No pisa vars ya exportadas en el shell.
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from mini_magi._env import cargar_dotenv  # noqa: E402

cargar_dotenv()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run Mini-MAGI experiment from YAML config")
    p.add_argument("--config", type=Path, required=True, help="Ruta al YAML de configuracion")
    p.add_argument("--vsp-dir", type=Path, default=None, help="Directorio con perfiles VSP")
    p.add_argument("--out-dir", type=Path, default=None, help="Directorio de salida")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        print("[ERROR] PyYAML no instalado", file=sys.stderr)
        return 1

    if not args.config.exists():
        print(f"[ERROR] No existe config: {args.config}", file=sys.stderr)
        return 1

    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    print(f"[Mini-MAGI] Experimento: {cfg.get('nombre', args.config.stem)}")
    print(f"  sistema:        {cfg.get('sistema')}")
    print(f"  modulo:         {cfg.get('modulo')}")
    print(f"  ra_provider:    {cfg.get('ra_provider')}")
    print(f"  ea_provider:    {cfg.get('ea_provider')}")
    componentes = cfg.get("componentes", {})
    print(f"  multi_agente:   {componentes.get('multi_agente', True)}")
    acciones = componentes.get("acciones", {})
    acciones_hab = [k for k, v in acciones.items() if v]
    print(f"  acciones:       {acciones_hab}")
    print()
    print("  [stub] Implementacion completa del runner se hara en Paso 16.")
    print("         Por ahora solo imprime la configuracion resuelta.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
