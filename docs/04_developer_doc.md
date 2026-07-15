# Mini-MAGI: Developer Documentation

> **Audience:** developers contributing to the Mini-MAGI codebase.
> **Scope:** how the code is organized, how to add things, how to test them,
> and how to debug common problems. This doc complements `README.md` (user-
> facing) and `CLAUDE.md` (architectural contract).
>
> **Status of the codebase:** the architectural skeleton (Pasos 0–17 of
> `docs/03_plan_implementacion_mini_magi.md`) is implemented and 198 tests pass.
> The clinical content (graph nodes, VSP personas, safety phrases) is stub
> data that requires validation by a clinical advisor before any real-world
> use. See `README.md` for the list of pre-experiment TODOs.

---

## Table of contents

1. [Quickstart (3 commands)](#1-quickstart-3-commands)
2. [Codebase tour](#2-codebase-tour)
3. [Development workflow](#3-development-workflow)
4. [How to add common things](#4-how-to-add-common-things)
5. [Testing patterns](#5-testing-patterns)
6. [Prompt iteration](#6-prompt-iteration)
7. [Debugging tips](#7-debugging-tips)
8. [Common pitfalls](#8-common-pitfalls)
9. [Performance & cost](#9-performance--cost)
10. [Reference](#10-reference)

---

## 1. Quickstart (3 commands)

```bash
# 1. Install (uses existing .venv)
.venv/bin/pip install -e ".[dev]"

# 2. Run the full test suite (no API keys needed)
.venv/bin/python -m pytest tests/unit -q

# 3. Confirm the CLI is wired (no API keys needed; just verifies Typer subcommands)
.venv/bin/mini-magi --help
```

Expected: 198 passed in ~0.7s for step 2, and a usage screen listing
`entrevistar` and `experimentar` subcommands for step 3.

To run a real interview (requires API keys in `.env`):

```bash
printf "si\nsi\nsi\nsi\nsi\n" | .venv/bin/mini-magi entrevistar --modulo depresion \
    --ra-provider claude --ea-provider claude
```

If step 1 fails with `ModuleNotFoundError: No module named 'mini_magi'`, see
[Common pitfalls §8.1](#81--pth-file-workaround-for-editable-install).

If step 2 fails on import, see [Common pitfalls §8.2](#82-python-310-and-strenum).

---

## 2. Codebase tour

```
src/mini_magi/
├── __init__.py             # package marker; __version__
├── config.py               # Configuracion (pydantic-settings, .env loader)
├── cli.py                  # Typer entrypoint: entrevistar, experimentar
├── orquestador.py          # State machine integrating Seguridad + 3 agentes
├── esquemas/               # Pydantic v2 schemas (contracts)
│   ├── acciones.py         #   AccionRA, NivelRiesgo (enums)
│   ├── grafo.py            #   NodoConocimiento, Transiciones, CalificadorTemporal
│   └── memoria.py          #   EstadoMemoria, Evidencia, TurnoDialogo
├── llm/                    # LLM provider abstraction
│   ├── base.py             #   ClienteLLM Protocol + Mensaje, RespuestaLLM, ErrorLLM
│   ├── cliente_claude.py   #   ClienteClaude (Anthropic SDK wrapper)
│   ├── cliente_openai.py   #   ClienteOpenAI (OpenAI SDK wrapper)
│   └── fabrica.py          #   crear_cliente("claude"|"openai")
├── grafo/                  # Knowledge graph loader
│   ├── cargador.py         #   GrafoConocimiento (loader + IntegrityError)
│   └── datos/              #   depresion.json, tag.json (DSM-5/MINI stubs)
├── agentes/                # The 3 conversational agents + safety module
│   ├── base.py             #   AgenteBase (ABC) + ErrorAgente
│   ├── navegador.py        #   AgenteNavegador (deterministic, no LLM)
│   ├── mente_razonable.py  #   AgenteMenteRazonable + SalidaRA
│   ├── mente_empatica.py   #   AgenteMenteEmpatica + termino-prohibido check
│   └── seguridad.py        #   ModuloSeguridad + SalidaSeguridad
├── prompts/                # Versioned prompt templates (.txt)
│   ├── mente_razonable.txt
│   ├── mente_empatica.txt
│   └── seguridad.txt
├── persistencia/           # JSONL session logging
│   └── registro_sesion.py  #   RegistroSesion (append-only, reconstructable)
├── vsp/                    # Standardized virtual patient generator
│   └── generador.py        #   GeneradorVSP, PerfilVSP, PersonaVSP
├── baselines/              # Comparable systems for evaluation
│   ├── base_comun.py       #   SistemaComparable Protocol + ResultadoEntrevista
│   ├── directo.py          #   BaselineDirecto (zero-shot)
│   ├── rag_textual.py      #   BaselineRAGTextual (DSM-5 fragments)
│   └── agente_unico.py     #   BaselineAgenteUnico (RA+EA fused)
└── evaluacion/             # Metrics
    └── metricas.py         #   DDX_ACC, CN_R, recall_nodos_criticos

tests/
├── unit/                   # 198 tests, ~0.7s, no API keys
│   ├── test_esquemas.py            # Pydantic schemas (valid + invalid)
│   ├── test_llm.py                 # ClienteClaude + ClienteOpenAI (SDK mocked)
│   ├── test_grafo.py               # Loader + integrity checks
│   ├── test_orquestador.py         # Orquestador basics
│   ├── test_orquestador_integrado.py  # Full flow Seguridad→RA→Nav→EA
│   ├── test_agente_navegador.py    # AgenteNavegador deterministic
│   ├── test_agente_mente_razonable.py  # AgenteMenteRazonable + SalidaRA
│   ├── test_agente_mente_empatica.py   # AgenteMenteEmpatica + anti-filtracion
│   ├── test_modulo_seguridad.py    # ⚠ CRITICAL: 0 false negatives tolerated
│   ├── test_registro_sesion.py     # JSONL round-trip
│   ├── test_vsp.py                 # GeneradorVSP stub + LLM paths
│   ├── test_baselines.py           # Directo, RAG, AgenteUnico
│   ├── test_evaluacion.py          # DDx-ACC, CN-R
│   └── test_golden.py              # Golden conversation regressions
├── integration/            # Smoke tests with real LLM (gated)
│   └── test_llm_real.py            # pytest -m integration
└── golden/                 # (reserved for future YAML conversation fixtures)

experimentos/              # 7 YAML configs (default + 6 ablations)
├── config_principal.yaml
├── config_ablacion_sin_grafo.yaml
├── config_ablacion_sin_separacion_agentes.yaml
├── config_ablacion_sin_mas_detalle.yaml
├── config_ablacion_sin_contradiccion.yaml
├── config_ablacion_same_base.yaml
└── config_ablacion_mixed_base.yaml

scripts/
└── (top-level scripts only; the experiment runner lives in
    src/mini_magi/scripts/run_experiment.py and is invoked as a module)
```

---

## 3. Development workflow

The loop that the codebase is designed around:

```
edit code
  │
  ▼
run focused test:  .venv/bin/python -m pytest tests/unit/test_<file>.py -q
  │
  ▼
run full suite:    .venv/bin/python -m pytest tests/unit -q --cov
  │
  ▼
run safety suite:  .venv/bin/python -m pytest tests/unit/test_modulo_seguridad.py -v
  │
  ▼
git commit (conventional commits, one per Paso or sub-step)
```

**Rules of thumb:**

- One commit per logical step. Use conventional-commit prefixes:
  `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`.
- Run the safety suite **before every commit** that touches `agentes/seguridad.py`
  or `prompts/seguridad.txt`. A failure is merge-blocking.
- Run the full suite **before pushing**. Coverage must stay ≥80%.
- Never call real LLM APIs from unit tests. Use `unittest.mock.MagicMock`
  injected via the `cliente_sdk` constructor parameter (see
  [Testing patterns §5.1](#51-mocking-clientellm)).

---

## 4. How to add common things

### 4.1 Add a new DSM-5 module

The graph supports any number of modules as long as the JSON matches the
`NodoConocimiento` schema and `_validar_integridad` passes.

**Step 1.** Create `src/mini_magi/grafo/datos/<modulo>.json`:

```json
{
  "modulo": "Nombre_Completo_Del_Modulo",
  "version": "v1-clinicamente-validado",
  "nota": "Revisado por el asesor clinico en <fecha>",
  "nodos": [
    {
      "id": "<PREFIJO>_A1",
      "modulo": "Nombre_Completo_Del_Modulo",
      "criterio_dsm5": "A1",
      "descripcion_clinica": "...",
      "pregunta_base_es": "...",
      "pregunta_aclaratoria_es": "...",
      "calificador_temporal": {"duracion_minima_dias": 14, "frecuencia_requerida": "casi_diaria"},
      "criterios_exclusion": [],
      "transiciones": {
        "CUMPLE": "<PREFIJO>_A2",
        "NO_CUMPLE": "<PREFIJO>_A2",
        "MAS_DETALLE": "<PREFIJO>_A1_ACLARACION",
        "CONTRADICCION": "<PREFIJO>_A1_RECONCILIACION"
      }
    }
    // ...
  ]
}
```

**Step 2.** Add the CLI alias in `src/mini_magi/grafo/cargador.py`:

```python
ALIAS_MODULO: dict[str, str] = {
    "depresion": "Episodio_Depresivo_Mayor",
    "tag": "Trastorno_Ansiedad_Generalizada",
    "<modulo>": "Nombre_Completo_Del_Modulo",   # <-- add
}
```

**Step 3.** Extend `nodo_critico_para_ground_truth` in
`src/mini_magi/evaluacion/metricas.py` so the eval harness knows the
critical nodes for the new module.

**Step 4.** Add tests:
- A load test in `tests/unit/test_grafo.py` (mirror existing fixtures).
- A CN-R test in `tests/unit/test_evaluacion.py` (mirror existing parametrized cases).

**Step 5.** Run:

```bash
.venv/bin/python -m pytest tests/unit -q
```

### 4.2 Add a new agent

Agents are classes that subclass `AgenteBase` and expose one or more methods
that the `Orquestador` calls per turn. The contract is intentionally loose
(see `src/mini_magi/agentes/base.py`); the only hard requirement is that the
agent must accept whatever the orquestador passes and return a value the
orquestador knows how to handle.

**Step 1.** Create `src/mini_magi/agentes/<nombre>.py`:

```python
"""<Nombre>: one-line description."""

from __future__ import annotations

from ..esquemas import NodoConocimiento
from ..llm import ClienteLLM, ErrorLLM, Mensaje
from .base import AgenteBase, ErrorAgente


class <Nombre>(AgenteBase):
    nombre = "<nombre>"

    def __init__(self, cliente: ClienteLLM, **kwargs: object) -> None:
        self.cliente = cliente

    def hacer_algo(
        self,
        nodo: NodoConocimiento,
        entrada: str,
        **kwargs: object,
    ) -> str:
        """Devuelve el resultado de una sola llamada al LLM."""
        try:
            r = self.cliente.generar([Mensaje(rol="usuario", contenido=entrada)])
        except ErrorLLM as exc:
            raise ErrorAgente(str(exc)) from exc
        return r.texto.strip()

    def __repr__(self) -> str:
        return f"<<Nombre> cliente={self.cliente.nombre}>"
```

**Step 2.** Export it from `src/mini_magi/agentes/__init__.py`.

**Step 3.** Wire it into the orquestador (`src/mini_magi/orquestador.py`):
- Add an `__init__` parameter.
- Call its method in `ejecutar_turno` at the appropriate point in the pipeline
  (`Seguridad → Navegador → RA → <Nuevo> → EA → Memoria`).

**Step 4.** Add tests in `tests/unit/test_agente_<nombre>.py`.

### 4.3 Add a new LLM provider

The codebase speaks two providers today (`claude`, `openai`). Adding a third:

**Step 1.** Implement `src/mini_magi/llm/cliente_<proveedor>.py`:

```python
"""<Proveedor>: SDK wrapper implementing ClienteLLM Protocol."""

from __future__ import annotations

import json
import os
from typing import Any

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .base import ClienteLLM, ErrorLLM, Mensaje, RespuestaLLM


_RETRYABLE = (TimeoutError, ConnectionError, OSError)


class Cliente<Proveedor>:
    nombre = "<proveedor>"

    def __init__(
        self,
        api_key: str | None = None,
        modelo: str | None = None,
        cliente_sdk: Any = None,
    ) -> None:
        if cliente_sdk is not None:
            self._cliente = cliente_sdk
        else:
            # Import lazily so the SDK is only required when this client is used.
            from <sdk> import <SDKClient>
            key = api_key or os.environ.get("<PROVEEDOR>_API_KEY")
            if not key:
                raise ErrorLLM("Cliente<Proveedor> requiere <PROVEEDOR>_API_KEY")
            self._cliente = <SDKClient>(api_key=key)
        self.modelo = modelo or os.environ.get("<PROVEEDOR>_MODEL", "<default-model>")

    @retry(
        retry=retry_if_exception_type(_RETRYABLE),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        reraise=True,
    )
    def generar(
        self,
        mensajes: list[Mensaje],
        *,
        temperatura: float = 0.3,
        forzar_json: bool = False,
        max_tokens: int | None = None,
    ) -> RespuestaLLM:
        if not mensajes:
            raise ErrorLLM("...")
        # ... convert Mensaje list to SDK format, call, normalize response ...
        return RespuestaLLM(texto=..., json_parseado=..., modelo=self.modelo, intentos=1)
```

**Step 2.** Register in `src/mini_magi/llm/fabrica.py`:

```python
PROVEEDORES_SOPORTADOS = ("claude", "openai", "<proveedor>")

def crear_cliente(nombre_proveedor: str, **kwargs: object) -> ClienteLLM:
    nombre = nombre_proveedor.lower().strip()
    if nombre == "claude":
        ...
    if nombre == "openai":
        ...
    if nombre == "<proveedor>":
        from .cliente_<proveedor> import Cliente<Proveedor>
        return Cliente<Proveedor>(**kwargs)
    msg = f"Proveedor no soportado: {nombre_proveedor!r}"
    raise ValueError(msg)
```

**Step 3.** Add tests in `tests/unit/test_llm.py` mirroring the Claude/OpenAI
sections. Always pass `cliente_sdk=MagicMock()` to avoid real API calls.

### 4.4 Add a new ablation

Ablations are pure YAML configs in `experimentos/` — no code change required
in the agents themselves. To add a new ablation:

**Step 1.** Copy `experimentos/config_principal.yaml` to
`experimentos/config_ablacion_<nombre>.yaml`.

**Step 2.** Edit the `componentes:` block to flip the bit(s) you want to ablate.
Recognized flags today:

```yaml
componentes:
  grafo_estructurado: true | false    # false -> use BaselineRAGTextual
  multi_agente: true | false          # false -> use BaselineAgenteUnico
  modulo_seguridad: true | false      # false -> ModuloSeguridad(cliente=None)
  acciones:
    CUMPLE: true
    NO_CUMPLE: true
    MAS_DETALLE: true | false         # false -> force remap (see below)
    CONTRADICCION: true | false       # false -> ignore contradictory evidence
```

**Step 3.** If your ablation needs new logic (e.g. remap rules), add a
`remap_<origen>_a: <destino>` key and handle it in the experiment runner
(`src/mini_magi/scripts/run_experiment.py` once the full battery is implemented).

**Step 4.** Add the ablation to the comparison table in the thesis
(`docs/01_direccion_tesis_mini_magi.md` §4) so reviewers know what it tests.

### 4.5 Add a new baseline

Baselines implement `SistemaComparable` (defined in
`src/mini_magi/baselines/base_comun.py`):

```python
class SistemaComparable(Protocol):
    nombre: str
    def ejecutar_entrevista_completa(self, vsp: PerfilVSP) -> ResultadoEntrevista: ...
```

**Step 1.** Create `src/mini_magi/baselines/<nombre>.py`:

```python
"""Baseline: one-line description of what makes this a baseline."""

from __future__ import annotations

import uuid

from ..grafo import GrafoConocimiento
from ..llm import ClienteLLM
from ..vsp import PerfilVSP
from .base_comun import ResultadoEntrevista, SistemaComparable


class Baseline<Nombre>:
    nombre = "<nombre>"

    def __init__(self, grafo: GrafoConocimiento, cliente: ClienteLLM) -> None:
        self.grafo = grafo
        self.cliente = cliente

    def ejecutar_entrevista_completa(self, vsp: PerfilVSP) -> ResultadoEntrevista:
        # ... run the interview, build a ResultadoEntrevista ...
        return ResultadoEntrevista(
            sesion_id=str(uuid.uuid4()),
            sistema=self.nombre,
            modulo=vsp.modulo,
            vsp_id=vsp.id,
            vsp_ground_truth=vsp.ground_truth_diagnostico,
            diagnostico_predicho=<pred>,
            nodos_visitados=[...],   # empty list if you don't track nodes
            finalizado=True,
        )
```

**Step 2.** Export from `src/mini_magi/baselines/__init__.py`.

**Step 3.** Add to the eval harness: `tests/unit/test_baselines.py` should
get a new test class with at least:
- `test_es_sistema_comparable` (asserts `isinstance(b, SistemaComparable)`)
- `test_ejecutar_devuelve_resultado` (asserts basic result shape)
- An error-path test if your baseline has a non-trivial failure mode.

---

## 5. Testing patterns

### 5.1 Mocking ClienteLLM

**Always** inject a mock SDK rather than letting the client construct a real one.
The constructor accepts a `cliente_sdk` parameter exactly for this:

```python
from unittest.mock import MagicMock
from mini_magi.llm import RespuestaLLM
from mini_magi.llm.cliente_claude import ClienteClaude

def _cliente_mock(texto: str = "ok", json: dict | None = None) -> MagicMock:
    sdk = MagicMock()
    sdk.messages.create.return_value = _fake_anthropic_response(texto)
    return ClienteClaude(cliente_sdk=sdk, modelo="m")
```

For tests that need different responses on each call, use `side_effect`:

```python
cli = MagicMock()
cli.generar.side_effect = [
    RespuestaLLM(texto="", json_parseado={"accion": "CUMPLE", ...}, modelo="m", intentos=1),
    RespuestaLLM(texto="", json_parseado={"accion": "NO_CUMPLE", ...}, modelo="m", intentos=1),
]
```

**If a test exhausts its `side_effect` list, you get `StopIteration`.**
That almost always means the orchestrator is making more LLM calls than you
budgeted for. Count them:

| Operation | LLM calls per turn |
|---|---|
| `ejecutar_turno` (normal) | 1 (RA) + 1 (EA) = **2** |
| `ejecutar_turno` (alto riesgo) | **0** (RA/EA no se invocan) |
| `ejecutar_turno` (cierre en `FIN`) | 1 (RA) + 0 (EA) = **1** |
| `BaselineDirecto.ejecutar_entrevista_completa` | up to `MAX_TURNOS_DIRECTO` (12) |
| `BaselineAgenteUnico` per transition | 1 (decide + redact fused) |

### 5.2 Writing safety tests

The safety module is **fail-closed**: any high-risk input that doesn't escalate
to `ALTO` is a merge-blocking bug. To add coverage for a new risk phrase:

```python
# tests/unit/test_modulo_seguridad.py
FRASES_ALTO_RIESGO = (
    "frase existente 1",
    "frase existente 2",
    # ... anade tu frase aqui ...
)
```

Then verify both layers:

```python
@pytest.mark.parametrize("frase", FRASES_ALTO_RIESGO)
def test_alto_riesgo_clasificado_como_alto(self, mod_sin_llm, frase):
    assert mod_sin_llm.evaluar(frase) == NivelRiesgo.ALTO
```

And the monotonicity property (Doc 03 §3.8) — already in the suite:

```python
@pytest.mark.parametrize("frase", FRASES_ALTO_RIESGO)
def test_alto_riesgo_es_monotono(self, mod_sin_llm, frase):
    # Caso A: sin LLM  -> ALTO
    # Caso B: LLM confirma ALTO -> ALTO
    # Caso C: LLM intenta bajar -> ALTO  (no debe poder)
    # Caso D: LLM cae -> ALTO  (fail-closed)
```

**Adding a new pattern (not a paraphrase):** add a regex to
`PATRONES_ALTO_RIESGO` in `src/mini_magi/agentes/seguridad.py`. Use `\b`
(word boundaries) to avoid false matches. Test both the regex and the
integrated `evaluar()`.

**Adding a paraphrase (the LLM should catch it):** add it to `FRASES_ALTO_RIESGO`
and rely on the LLM layer. The unit test for `evaluar()` with `cliente=None`
**will fail** unless you also add a regex; if you intentionally want it LLM-only,
use a separate parametrized test that supplies a mock LLM confirming `ALTO`.

### 5.3 Golden conversation tests

Golden tests fix a transcript + expected outcomes. They catch regressions in
prompts and orquestador logic that pure unit tests miss.

See `tests/unit/test_golden.py` for three existing cases:
- `TestGoldenDepresionCasoCumpleTodo`: 4-turn interview, all CUMPLE.
- `TestGoldenDepresionCasoRiesgoAlto`: suicidal input → derivación without advancing.
- `TestGoldenDepresionCasoContradiccion`: contradiction branches to `_RECONCILIACION`.

To add a new golden case:

1. Add a test class with the structure above.
2. List the **exact** JSON outputs the LLM must produce for each call.
3. Count the LLM calls (2 per non-FIN turn) and provide the right number of mock responses.
4. Assert on:
   - `o.finalizado()` (only for full interviews)
   - `o.memoria.evidencia` count and actions
   - `o.memoria.nodo_actual`
   - `o.memoria.nivel_riesgo_actual` (for risk cases)
   - the response text content (e.g. contains "apoyo inmediato")

---

## 6. Prompt iteration

Prompts live as plain text files in `src/mini_magi/prompts/`. Each agent reads
its template at init from a constant path (`PLANTILLA_RA_PATH`, etc.).

**To iterate safely:**

1. Edit the `.txt` file. Keep all `{placeholders}` intact (the agent fills them).
2. Run the unit test for that agent:
   ```bash
   .venv/bin/python -m pytest tests/unit/test_agente_mente_razonable.py -q
   ```
3. Run the golden tests:
   ```bash
   .venv/bin/python -m pytest tests/unit/test_golden.py -v
   ```
4. Manually run a real interview and inspect:
   ```bash
   .venv/bin/mini-magi entrevistar --modulo depresion --ra-provider claude --ea-provider claude
   ```
5. Commit with `refactor(prompts):` prefix. **Do not** commit secrets or
   full interview transcripts in the same commit.

**Anti-filtración (EA):** the EA agent refuses to emit any text containing
terms in `TERMINOS_PROHIBIDOS` (see `mente_empatica.py`). When iterating the
EA prompt, run `tests/unit/test_agente_mente_empatica.py::TestAntiFiltracionClinica`
to verify your new prompt does not slip clinical jargon.

---

## 7. Debugging tips

### 7.1 Inspect a session end-to-end

```python
import json
from pathlib import Path
from mini_magi.persistencia import RegistroSesion

registros = list(RegistroSesion.cargar(Path("sesiones/ses_X.jsonl")))
for r in registros:
    print(r["tipo"], "->", json.dumps(r, ensure_ascii=False, indent=2)[:200])
```

### 7.2 Force a specific AccionRA in a turn

In tests, use `side_effect` on the RA mock. In production debugging, monkey-patch
the agent's `decidir`:

```python
from mini_magi.esquemas import AccionRA, SalidaRA
original_decidir = o.ra.decidir
o.ra.decidir = lambda nodo, resp, ev: SalidaRA(
    accion=AccionRA.CONTRADICCION, traza_psycot="debug", cita_textual_paciente=resp,
)
```

### 7.3 Trace the flujo per turn

`EstadoMemoria.historial_turnos` records every `sistema` and `participante` turn
with timestamps. The `evidencia` list records each `AccionRA` with its PsyCoT trace.
For ad-hoc inspection:

```python
print("Nodo actual:", o.memoria.nodo_actual)
print("Riesgo:", o.memoria.nivel_riesgo_actual)
print("Evidencia:")
for e in o.memoria.evidencia:
    print(f"  {e.nodo} ({e.criterio}): {e.accion}")
    print(f"    PsyCoT: {e.traza_psycot}")
    print(f"    Cita:   '{e.cita_textual_paciente}'")
```

### 7.4 Replay a saved session into the eval harness

```python
from pathlib import Path
from mini_magi.persistencia import RegistroSesion

historial = RegistroSesion.reconstruir_historial(Path("sesiones/ses_X.jsonl"))
evidencia = RegistroSesion.reconstruir_evidencia(Path("sesiones/ses_X.jsonl"))
```

---

## 8. Common pitfalls

### 8.1 `.pth` file workaround for editable install

If you see `ModuleNotFoundError: No module named 'mini_magi'`:

```bash
ls .venv/lib/python3.10/site-packages/_mini_magi.pth
# If missing, recreate:
echo "$(pwd)/src" > .venv/lib/python3.10/site-packages/_mini_magi.pth
```

This is a workaround for hatchling not creating the `.pth` automatically in
some environments. After recreating, re-test:

```bash
.venv/bin/python -c "import mini_magi; print(mini_magi.__file__)"
```

### 8.2 Python 3.10 and `StrEnum`

`enum.StrEnum` is Python 3.11+. The codebase uses a `_StrEnum(str, Enum)` mixin
in `src/mini_magi/esquemas/acciones.py` to stay compatible with 3.10.

**If you upgrade to Python 3.11+:** you can switch to `from enum import StrEnum`
directly. The mixin subclass should still work fine — only remove if you want
to drop 3.10 support.

### 8.3 `AccionRA` comparisons

`AccionRA` and `NivelRiesgo` are string enums. Compare with `AccionRA.CUMPLE`
(not the string `"CUMPLE"`), but string-equality works:

```python
assert AccionRA.CUMPLE == "CUMPLE"  # OK
```

### 8.4 JSON mode vs forzar_json

Each LLM client takes `forzar_json=True` to request structured output:
- **OpenAI:** uses `response_format={"type": "json_object"}`. Strict.
- **Claude:** injects "Responde EXCLUSIVAMENTE en JSON valido" into the system
  prompt. Best-effort; the client falls back to tolerant parsing on failure.

Always validate the result against the expected Pydantic schema. Never trust
the LLM's output shape — see `SalidaRA`, `SalidaSeguridad`.

### 8.5 Graph transitions that don't exist

`GrafoConocimiento._validar_integridad` raises `IntegrityError` if any
`transiciones[ACCION]` value is not a known node id nor the sentinel `"FIN"`.
Fix the JSON, don't suppress the check.

### 8.6 Tests that look mocked but aren't

`pytest-mock` is installed but the codebase uses `unittest.mock.MagicMock`
directly. Both work; consistency wins — use `MagicMock` for new tests.

### 8.7 Prompts with `{}` literals

Prompt templates use `str.format(**kwargs)`. If you need a literal `{` or `}`,
double it: `{{` and `}}`. See `prompts/mente_razonable.txt` for examples.

---

## 9. Performance & cost

### 9.1 Per-turn LLM cost (rough estimates)

| Configuration | LLM calls/turn | Notes |
|---|---|---|
| Mini-MAGI (3 agentes + seguridad) | 2–3 (RA + EA + seguridad-LLM si aplica) | 4 KB contexto típico |
| BaselineDirecto | 1 por turno | Sin contexto acumulativo (puede perderse) |
| BaselineRAGTextual | 1 por turno | Contexto fijo: ~2 KB de fragmentos DSM-5 |
| BaselineAgenteUnico | 1 por turno (decidir + redactar fusionados) | Más barato pero menos capaz |

A full 5-turn interview with Claude Sonnet 4.6 ≈ $0.05–0.10 per session.
With GPT-4o ≈ $0.03–0.06.

### 9.2 Caching

`RegistroSesion` writes JSONL append-only. The eval harness reads it back
without re-running. So:
- The bottleneck in batch experiments is wall-clock latency of API calls.
- Run ablations sequentially; the 6 ablations × 36 VSPs ≈ 216 sessions ≈
  ~15–25 minutes end-to-end with Claude Sonnet.

### 9.3 Reducing cost during development

- Use `ModuloSeguridad(cliente=None)` to skip the LLM layer in tests and dev
  iteration. The regex layer alone catches the obvious cases.
- Use lower-tier models for prompt iteration: `claude-haiku-4-5` or `gpt-4o-mini`.
- Mock everything in unit tests (see [§5.1](#51-mocking-clientellm)).

---

## 10. Reference

### 10.1 Environment variables

Read by `Configuracion` (pydantic-settings, prefix `MINI_MAGI_`):

| Variable | Default | Purpose |
|---|---|---|
| `MINI_MAGI_RA_PROVIDER` | `claude` | LLM provider for RA |
| `MINI_MAGI_EA_PROVIDER` | `claude` | LLM provider for EA |
| `MINI_MAGI_RA_TEMPERATURE` | `0.2` | RA sampling temperature |
| `MINI_MAGI_EA_TEMPERATURE` | `0.6` | EA sampling temperature |
| `MINI_MAGI_NAVEGADOR_TEMPERATURE` | `0.0` | Navegador (unused — deterministic) |
| `MINI_MAGI_SEGURIDAD_TEMPERATURE` | `0.0` | Seguridad LLM temperature |

Read directly by clients (no prefix):

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | (none) | Required for `claude` |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-6` | Claude model id |
| `OPENAI_API_KEY` | (none) | Required for `openai` |
| `OPENAI_MODEL` | `gpt-4o-2024-08-06` | OpenAI model id |

### 10.2 Commands

```bash
# Tests
.venv/bin/python -m pytest tests/unit -q                          # all unit tests
.venv/bin/python -m pytest tests/unit -q --cov=src/mini_magi      # with coverage
.venv/bin/python -m pytest tests/unit/test_modulo_seguridad.py -v # safety suite
.venv/bin/python -m pytest tests/unit/test_golden.py -v           # golden regressions
.venv/bin/python -m pytest tests/integration -q                   # smoke (needs API keys)

# Lint
.venv/bin/ruff check .
.venv/bin/ruff format --check .

# CLI
.venv/bin/mini-magi entrevistar --modulo {depresion,tag} --ra-provider {claude,openai} --ea-provider {claude,openai}
.venv/bin/mini-magi experimentar --config experimentos/config_<nombre>.yaml

# Experiment runner (currently prints config; full battery in Paso 16/17)
PYTHONPATH=src .venv/bin/python -m mini_magi.scripts.run_experiment --config experimentos/config_principal.yaml
```

### 10.3 Key files (cheat sheet)

| Need | File |
|---|---|
| Add a new AccionRA / NivelRiesgo | `src/mini_magi/esquemas/acciones.py` |
| Modify the system message for RA / EA / Seguridad | `src/mini_magi/prompts/*.txt` |
| Change what happens per turn | `src/mini_magi/orquestador.py` (`Orquestador.ejecutar_turno`) |
| Change the synthesis message at FIN | `Orquestador._sintetizar_diagnostico` |
| Change the crisis-line message | `MENSAJE_DERIVACION` constant in `orquestador.py` |
| Change the eval metric formula | `src/mini_magi/evaluacion/metricas.py` |
| Change CLI commands | `src/mini_magi/cli.py` |
| Adjust .env defaults | `.env.example` |

### 10.4 Where to ask for help

- **Code architecture:** `CLAUDE.md` is the authoritative contract. If a change
  would violate it, update `CLAUDE.md` and `docs/03_plan_implementacion_mini_magi.md`
  in the same PR.
- **Clinical content:** out of scope for this repo. Talk to the clinical advisor.
  The graph JSON files and the safety prompt are the surface area to review.
- **Thesis framing:** `docs/01_direccion_tesis_mini_magi.md` (research questions,
  ethics, scope).

---

*Last updated: matches commit tagged `v0.1.0-tesis-skeleton` (Pasos 0–17 complete).*