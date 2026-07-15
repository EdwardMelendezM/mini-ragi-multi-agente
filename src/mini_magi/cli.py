"""CLI de Mini-MAGI (Typer)."""

from __future__ import annotations

import typer

from .config import cargar_configuracion
from .grafo import GrafoConocimiento
from .orquestador import Orquestador

app = typer.Typer(help="Mini-MAGI: entrevista psiquiatrica guiada multi-agente en espanol.")


@app.command()
def entrevistar(
    modulo: str = typer.Option(..., "--modulo", help="Modulo DSM-5: depresion o tag"),
    ra_provider: str | None = typer.Option(None, "--ra-provider"),
    ea_provider: str | None = typer.Option(None, "--ea-provider"),
) -> None:
    """Inicia una entrevista interactiva por linea de comandos."""
    config = cargar_configuracion()
    grafo = GrafoConocimiento.desde_modulo(modulo)
    orquestador = Orquestador(grafo, modulo=modulo)

    typer.echo(f"[Mini-MAGI] Modulo: {modulo} | RA: {ra_provider or config.ra_provider} | "
               f"EA: {ea_provider or config.ea_provider}")
    typer.echo(f"[Mini-MAGI] Sesion: {orquestador.memoria.sesion_id}")
    typer.echo("")
    typer.echo(orquestador.turno_inicial())

    while not orquestador.finalizado():
        entrada = typer.prompt("> ")
        respuesta = orquestador.ejecutar_turno(entrada)
        typer.echo(respuesta)

    if orquestador.memoria.diagnostico_preliminar:
        typer.echo("")
        typer.echo(f"[Diagnostico preliminar] {orquestador.memoria.diagnostico_preliminar}")


if __name__ == "__main__":
    app()