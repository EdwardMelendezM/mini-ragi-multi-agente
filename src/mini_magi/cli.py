"""CLI de Mini-MAGI (Typer).

Subcomandos:
  entrevistar    entrevista interactiva por linea de comandos
  experimentar   corre una bateria desde un archivo de configuracion YAML
"""

from __future__ import annotations

from pathlib import Path

import typer
import yaml

from ._env import cargar_dotenv
from .agentes.mente_empatica import AgenteMenteEmpatica
from .agentes.mente_razonable import AgenteMenteRazonable
from .agentes.navegador import AgenteNavegador
from .agentes.seguridad import ModuloSeguridad
from .config import cargar_configuracion
from .grafo import GrafoConocimiento
from .llm import crear_cliente
from .orquestador import Orquestador

# Cargar .env al importar el modulo para que los clientes LLM (que leen
# os.environ directamente) encuentren las API keys. Si ya estan exportadas
# en el shell, no se pisan (override=False).
cargar_dotenv()

app = typer.Typer(help="Mini-MAGI: entrevista psiquiatrica guiada multi-agente en espanol.")


def _construir_orquestador(
    modulo: str,
    ra_provider: str,
    ea_provider: str,
    ra_temperatura: float = 0.2,
    ea_temperatura: float = 0.6,
    sesion_id: str | None = None,
) -> Orquestador:
    """Ensambla el orquestador completo a partir de los parametros."""
    grafo = GrafoConocimiento.desde_modulo(modulo)
    nav = AgenteNavegador(grafo)
    ra_cli = crear_cliente(ra_provider)
    ea_cli = crear_cliente(ea_provider)
    ra = AgenteMenteRazonable(ra_cli, temperatura=ra_temperatura)
    ea = AgenteMenteEmpatica(ea_cli, temperatura=ea_temperatura)
    seg = ModuloSeguridad(cliente=ra_cli)  # capa 2 reusa el mismo cliente (o podria ser otro)
    return Orquestador(
        grafo, modulo=modulo, navegador=nav, ra=ra, ea=ea, seguridad=seg, sesion_id=sesion_id
    )


@app.command()
def entrevistar(
    modulo: str = typer.Option(..., "--modulo", help="Modulo DSM-5: depresion o tag"),
    ra_provider: str = typer.Option("claude", "--ra-provider", help="Proveedor LLM para el RA"),
    ea_provider: str = typer.Option("claude", "--ea-provider", help="Proveedor LLM para el EA"),
) -> None:
    """Inicia una entrevista interactiva. Requiere API keys en .env."""
    config = cargar_configuracion()
    typer.echo(
        f"[Mini-MAGI] Modulo: {modulo} | RA: {ra_provider} (t={config.ra_temperatura}) "
        f"| EA: {ea_provider} (t={config.ea_temperatura})"
    )
    try:
        o = _construir_orquestador(
            modulo,
            ra_provider,
            ea_provider,
            ra_temperatura=config.ra_temperatura,
            ea_temperatura=config.ea_temperatura,
        )
    except Exception as exc:
        typer.echo(f"[ERROR] No se pudo construir el orquestador: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"[Mini-MAGI] Sesion: {o.memoria.sesion_id}\n")
    typer.echo(o.turno_inicial())

    while not o.finalizado():
        try:
            entrada = typer.prompt("> ")
        except (KeyboardInterrupt, EOFError):
            typer.echo("\n[Mini-MAGI] Sesion interrumpida por el usuario.")
            break
        r = o.ejecutar_turno(entrada)
        typer.echo(r)

    if o.memoria.diagnostico_preliminar:
        typer.echo("\n" + o.memoria.diagnostico_preliminar)


@app.command()
def experimentar(
    config: Path = typer.Option(..., "--config", help="Archivo YAML de configuracion"),
) -> None:
    """Ejecuta un experimento a partir de una configuracion YAML."""
    if not config.exists():
        typer.echo(f"[ERROR] No existe: {config}", err=True)
        raise typer.Exit(code=1)

    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    typer.echo(f"[Mini-MAGI] Experimento: {cfg.get('nombre', config.stem)}")

    modulo = cfg.get("modulo", "depresion")
    ra_provider = cfg.get("ra_provider", "claude")
    ea_provider = cfg.get("ea_provider", "claude")

    try:
        o = _construir_orquestador(modulo, ra_provider, ea_provider)
    except Exception as exc:
        typer.echo(f"[ERROR] {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"  modulo:        {modulo}")
    typer.echo(f"  ra_provider:   {ra_provider}")
    typer.echo(f"  ea_provider:   {ea_provider}")
    typer.echo(f"  sesion_id:     {o.memoria.sesion_id}")
    typer.echo("")
    typer.echo("  Para una bateria completa, ver scripts/run_experiment.py (Paso 15).")


if __name__ == "__main__":
    app()
