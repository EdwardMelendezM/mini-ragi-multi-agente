# Mini-MAGI

Sistema multi-agente de entrevista psiquiátrica guiada en español (depresión y TAG).
Tesis basada en MAGI (ACL 2025) y WiseMind (npj Digital Medicine 2026).

> **Estado:** prototipo de investigación. NO es un sistema de diagnóstico clínico.
> Implementación alineada con los 17 pasos de `docs/03_plan_implementacion_mini_magi.md`.

---

## Arquitectura

3 agentes conversacionales + 1 módulo de seguridad transversal:

```
Participante ──► Orquestador (state machine)
                   │
                   ├─► ModuloSeguridad ◄── corre en CADA turno, fail-closed
                   │
                   ├─► AgenteNavegador ──► GrafoConocimiento (DSM-5/MINI-ES)
                   │
                   ├─► AgenteMenteRazonable (RA)
                   │       AccionRA ∈ {CUMPLE, NO_CUMPLE, MAS_DETALLE, CONTRADICCION}
                   │       + traza PsyCoT (síntoma → criterio → conclusión)
                   │
                   └─► AgenteMenteEmpatica (EA)
                           Redacta turno en español natural
```

Más detalles en `CLAUDE.md` (contrato arquitectónico) y `docs/03_plan_implementacion_mini_magi.md`.

---

## Requisitos

- Python 3.10+ (recomendado 3.11)
- [`uv`](https://docs.astral.sh/uv/) (recomendado) o `pip`
- API keys de al menos uno: Anthropic (`ANTHROPIC_API_KEY`) u OpenAI (`OPENAI_API_KEY`)
  — solo necesarias para ejecutar entrevistas reales; tests unitarios corren sin keys.

---

## Instalación

```bash
# Recomendado con uv:
uv sync --extra dev

# Alternativa con pip + venv existente:
python -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Configurar API keys:
cp .env.example .env
# editar .env con tus claves reales
```

> ⚠️ Nunca commitear `.env`. Está en `.gitignore`.

---

## Uso

### CLI: entrevista interactiva

```bash
# Modo depresión, ambos agentes con Claude:
uv run mini-magi entrevistar --modulo depresion --ra-provider claude --ea-provider claude

# Modo TAG con mixed-base (Claude RA + OpenAI EA):
uv run mini-magi entrevistar --modulo tag --ra-provider claude --ea-provider openai
```

### CLI: experimento desde YAML

```bash
uv run mini-magi experimentar --config experimentos/config_principal.yaml

# Ablaciones disponibles en experimentos/config_ablacion_*.yaml
```

### Programático

```python
from mini_magi.grafo import GrafoConocimiento
from mini_magi.llm import crear_cliente
from mini_magi.orquestador import Orquestador
from mini_magi.agentes.navegador import AgenteNavegador
from mini_magi.agentes.mente_razonable import AgenteMenteRazonable
from mini_magi.agentes.mente_empatica import AgenteMenteEmpatica
from mini_magi.agentes.seguridad import ModuloSeguridad

grafo = GrafoConocimiento.desde_modulo("depresion")
cli = crear_cliente("claude")
o = Orquestador(
    grafo, modulo="depresion",
    navegador=AgenteNavegador(grafo),
    ra=AgenteMenteRazonable(cli),
    ea=AgenteMenteEmpatica(cli),
    seguridad=ModuloSeguridad(cliente=cli),
)
print(o.turno_inicial())
# ...bucle conversacional...
```

---

## Tests

```bash
# Suite unitaria completa (no requiere API keys, ~0.7s)
uv run pytest tests/unit -q

# Suite unitaria con cobertura (objetivo: ≥80%)
uv run pytest tests/unit -q --cov=src/mini_magi --cov-fail-under=80

# Suite de seguridad (CRÍTICA — 0 falsos negativos tolerados)
uv run pytest tests/unit/test_modulo_seguridad.py -v

# Smoke tests con LLM real (consume API quota)
uv run pytest tests/integration -q
```

198 tests pasando · cobertura 85.7% · suite de seguridad 100%.

---

## Reproducibilidad

Cualquier tabla de resultados del proyecto puede regenerarse desde:

```bash
# Re-entrenar (no aplica: usamos prompting) / Re-correr experimentos
PYTHONPATH=src uv run python scripts/run_experiment.py \
    --config experimentos/config_principal.yaml \
    --vsp-dir corpus_v1/ \
    --out-dir resultados/
```

Para reproducir **exactamente** los resultados de la tesis:

1. Fijar versiones de modelo en `experimentos/config_principal.yaml`:
   ```yaml
   versiones_modelo:
     claude: claude-sonnet-4-6      # congelado en la fecha de los experimentos
     openai: gpt-4o-2024-08-06
   ```
2. Usar la misma temperatura por agente (ver config).
3. Etiquetar el commit exacto: `git tag tesis-final && git checkout tesis-final`.
4. Documentar fecha y hora UTC de la corrida en la tabla de resultados.

---

## Estructura del repositorio

```
.
├── README.md                          # este archivo
├── CLAUDE.md                          # contrato arquitectónico para Claude Code
├── docs/                              # dirección de tesis + plan de implementación
├── src/mini_magi/
│   ├── esquemas/                      # Pydantic v2 (acciones, grafo, memoria)
│   ├── llm/                           # Protocol + Claude + OpenAI clients
│   ├── grafo/                         # cargador + datos JSON DSM-5/MINI stub
│   ├── agentes/                       # Navegador, RA, EA, Seguridad
│   ├── prompts/                       # plantillas de prompts (versionadas)
│   ├── persistencia/                  # RegistroSesion JSONL
│   ├── vsp/                           # generador de pacientes virtuales
│   ├── baselines/                     # Directo, RAG, Agente único
│   ├── evaluacion/                    # DDx-ACC, CN-R
│   ├── orquestador.py                 # flujo integrado
│   └── cli.py                         # entrypoint Typer
├── tests/
│   ├── unit/                          # 198 tests, ~0.7s
│   ├── integration/                   # smoke tests con LLM real (gated)
│   └── golden/                        # (futuro) conversaciones doradas versionadas
├── experimentos/                      # 7 configs YAML (default + 6 ablaciones)
└── scripts/                           # runners CLI
```

---

## Trabajo pendiente antes de experimentos

Esta es la implementación del esqueleto arquitectónico (Paso 0–17). Antes de correr
experimentos con datos reales, el equipo de tesis debe:

- [ ] **Validar clínicamente el grafo de conocimiento.** Los JSON en `src/mini_magi/grafo/datos/` son
      stubs estructurales con criterios DSM-5 resumidos. Deben ser revisados y firmados por el asesor
      clínico antes de usarlos en entrevistas reales. Ver `docs/02_plan_experimentacion_mini_magi.md` §3.
- [ ] **Generar corpus VSP real (36–60 perfiles).** El generador produce stubs `[stub]`
      que deben ser reemplazados por narrativas realistas. Validar 15–20% con asesor.
- [ ] **Tramitar aprobación ética institucional** si se involucra a participantes humanos
      (incluso simulando VSPs). Ver `docs/01_direccion_tesis_mini_magi.md` §10.
- [ ] **Verificar y documentar el número de línea de crisis del país de despliegue.**
      El `MENSAJE_DERIVACION` en `src/mini_magi/orquestador.py` debe actualizarse con la
      fuente oficial vigente al momento de implementar.
- [ ] **Fijar versiones de modelo** en `experimentos/config_principal.yaml` y etiquetar el commit.
- [ ] **Re-entrenar/afinar la suite de seguridad** con frases adicionales si se descubren
      nuevos patrones en el pilotaje.

---

## Seguridad y consideraciones éticas

- El sistema se presenta explícitamente como prototipo de investigación, nunca como diagnóstico clínico.
- El módulo de seguridad tiene **dos capas** (regex + LLM) y es **fail-closed**: si las reglas
  detectan alto riesgo, ningún componente puede bajar la alerta.
- Tests de seguridad: 15+ frases de riesgo en español, **0 falsos negativos tolerados**.
- Cualquier transcripción real debe ser anonimizada antes de almacenamiento o análisis.

---

## Referencias

- Bi, G. et al. (2025). *MAGI: Multi-Agent Guided Interview for Psychiatric Assessment*. ACL Findings.
- Wu, Y. et al. (2026). *WiseMind: A Knowledge-Guided Multi-Agent Framework for Accurate and
  Empathetic Psychiatric Diagnosis*. npj Digital Medicine.
- Sheehan, D.V. et al. (1998). *The Mini-International Neuropsychiatric Interview (MINI)*.
- American Psychiatric Association. *DSM-5-TR*.

---

## Licencia

MIT. Ver archivo LICENSE (a crear si se decide publicar).