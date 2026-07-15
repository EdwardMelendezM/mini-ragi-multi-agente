# Mini-MAGI

Sistema multi-agente de entrevista psiquiátrica guiada en español (depresión y TAG).
Tesis basada en MAGI (ACL 2025) y WiseMind (npj Digital Medicine 2026).

Ver `docs/01_direccion_tesis_mini_magi.md` para la dirección de tesis y `docs/03_plan_implementacion_mini_magi.md` para el plan de implementación.

> Estado actual: pre-implementación. El sistema se está construyendo siguiendo los 17 pasos del plan.

## Instalación rápida

```bash
uv sync --extra dev    # recomendado
# o, alternativamente:
pip install -e ".[dev]"
cp .env.example .env   # luego editar con tus API keys
```

## Uso

```bash
# Entrevista CLI
uv run mini-magi entrevistar --modulo depresion --ra-provider claude --ea-provider claude

# Experimento desde configuracion YAML
uv run mini-magi experimentar --config experimentos/config_principal.yaml
```

## Tests

```bash
uv run pytest tests/unit -q                  # suite unitaria (no requiere API keys)
uv run pytest tests/unit/test_modulo_seguridad.py -v   # suite de seguridad (bloqueante)
uv run pytest tests/integration -q --run-integration  # smoke tests reales (con API keys)
```

## Estado

Ver [CLAUDE.md](CLAUDE.md) para el contrato arquitectónico completo.