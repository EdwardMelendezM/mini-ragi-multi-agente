"""Carga del archivo .env al entorno del proceso.

Centralizado para que cualquier entrypoint (CLI, scripts) pueda cargarlo
antes de construir clientes LLM que leen `os.environ` directamente.
"""

from __future__ import annotations

from pathlib import Path


def cargar_dotenv(ruta: Path | None = None, sobrescribir: bool = False) -> bool:
    """Carga pares clave=valor del archivo .env en `os.environ`.

    Args:
        ruta: ruta al .env. Por defecto busca `.env` en el directorio de trabajo.
        sobrescribir: si True, pisa variables ya presentes en el entorno.

    Returns:
        True si cargo al menos una variable, False si no encontro el archivo.
    """
    from dotenv import load_dotenv

    objetivo = Path(ruta) if ruta else Path.cwd() / ".env"
    if not objetivo.exists():
        return False
    load_dotenv(dotenv_path=objetivo, override=sobrescribir)
    return True
