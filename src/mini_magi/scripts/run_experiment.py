"""Runner de experimentos (Paso 15).

Carga un YAML de configuracion y construye el sistema correspondiente
(usando las componentes habilitadas). Pensado para correr batch con el
mismo corpus VSP.

Uso:
    python -m mini_magi.scripts.run_experiment --config experimentos/config_principal.yaml
    python -m mini_magi.scripts.run_experiment --config ... --vsp-dir corpus_v1/ --out-dir resultados/

Nota: este script existe como punto de entrada para que el orquestador de
experimentos corra todos los configs sin tocar codigo de los agentes.
La implementacion detallada de la bateria (con VSPs reales, metricas y
analisis estadistico) se hara en Paso 16/17.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .._env import cargar_dotenv

# Carga .env al importar para que las API keys esten disponibles al
# construir clientes LLM. No pisa vars ya exportadas en el shell.
cargar_dotenv()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run Mini-MAGI experiment from YAML config")
    p.add_argument("--config", type=Path, required=True, help="Ruta al YAML de configuracion")
    p.add_argument("--vsp-dir", type=Path, default=None, help="Directorio con perfiles VSP")
    p.add_argument("--out-dir", type=Path, default=None, help="Directorio de salida")
    return p.parse_args()


def _cargar_vsp(vsp_dir: Path | None) -> list[dict]:
    """Carga perfiles VSP desde un directorio. Hoy: stub que reporta conteo.

    Doc 03 §3.15 DoD: la bateria real se implementara en Paso 16. Por ahora
    valida que el directorio exista y cuente archivos .json.
    """
    if vsp_dir is None:
        return []
    if not vsp_dir.exists():
        print(f"[WARN] --vsp-dir no existe: {vsp_dir} (siguiendo sin VSPs)", file=sys.stderr)
        return []
    archivos = sorted(vsp_dir.glob("*.json"))
    print(f"  vsp_dir:        {vsp_dir} ({len(archivos)} perfiles .json)")
    return [{"path": str(p)} for p in archivos]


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

    _cargar_vsp(args.vsp_dir)
    if args.out_dir:
        print(f"  out_dir:        {args.out_dir}")

    print()
    print("  [stub] Implementacion completa del runner se hara en Paso 16.")
    print("         Por ahora solo imprime la configuracion resuelta.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
