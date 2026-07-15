# Mini-MAGI: Plan de Implementación Paso a Paso
### Guía de construcción de software, como la abordaría un/a Ingeniero/a de Software Senior

> **Complementa a:** `01_direccion_tesis_mini_magi.md` (dirección de tesis) y `02_plan_experimentacion_mini_magi.md` (diseño experimental)
> **Este documento responde a:** *"¿cómo lo construyo, en qué orden, con qué código, y cómo sé que cada parte funciona antes de seguir?"*

---

## 0. Enfoque de Ingeniería

Se construye Mini-MAGI como un **walking skeleton** (esqueleto que camina): primero una versión end-to-end trivial y sin inteligencia real que valida el "cableado" completo (orquestador → agentes → memoria → CLI), y luego se reemplaza cada parte por su versión inteligente, en **rebanadas verticales** pequeñas y verificables. Principios que se siguen en cada paso:

1. **Nunca construir un paso sin poder probarlo.** Cada paso trae su propia prueba (unitaria, de integración, o "conversación dorada").
2. **Contratos antes que implementación.** Se definen primero las interfaces (tipos de entrada/salida) de cada agente, luego el prompt, luego la llamada real al LLM.
3. **Fail-closed en seguridad.** Ante ambigüedad, el Módulo de Seguridad escala en vez de ignorar — nunca al revés.
4. **Config-driven, no hardcoded.** Qué LLM usa cada agente, temperatura, y variantes de ablación se controlan por archivo de configuración, no por cambios de código, para poder correr los experimentos del documento 02 sin reescribir nada.
5. **Commits pequeños y atómicos**, uno por sub-paso, con mensajes tipo *conventional commits* (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`).
6. **Tipado fuerte** con Pydantic v2 en todos los límites del sistema (grafo, memoria, salidas de LLM) — si el LLM devuelve algo que no valida contra el esquema, se trata como error recuperable, no se asume que es correcto.

---

## 1. Prerrequisitos

| Herramienta | Versión sugerida | Uso |
|---|---|---|
| Python | 3.11+ | Lenguaje principal |
| `uv` (o `poetry`) | última estable | Gestión de dependencias y entornos |
| `pydantic` | v2.x | Validación de esquemas (grafo, memoria, salidas de agentes) |
| `anthropic`, `openai` | SDKs oficiales | Clientes de LLM (necesarios ambos para *mixed-base*, ver doc 02 §5.2) |
| `tenacity` | última | Reintentos con backoff ante fallos de API |
| `typer` | última | CLI de la aplicación |
| `pytest`, `pytest-mock` | última | Pruebas |
| `ruff` | última | Lint + formato (reemplaza flake8/black/isort) |
| `pre-commit` | última | Hooks de calidad antes de cada commit |
| `python-dotenv` / `pydantic-settings` | última | Gestión de variables de entorno y claves de API |

```bash
# Bootstrap inicial
uv init mini-magi && cd mini-magi
uv add pydantic anthropic openai tenacity typer python-dotenv pydantic-settings
uv add --dev pytest pytest-mock ruff pre-commit
```

---

## 2. Estructura de Proyecto (nivel de archivo)

```
mini-magi/
├── pyproject.toml
├── .env.example
├── .pre-commit-config.yaml
├── README.md
├── src/
│   └── mini_magi/
│       ├── __init__.py
│       ├── config.py                # Settings (pydantic-settings)
│       ├── esquemas/
│       │   ├── __init__.py
│       │   ├── grafo.py             # NodoConocimiento, Transiciones
│       │   ├── memoria.py           # EstadoMemoria, Evidencia, TurnoDialogo
│       │   └── acciones.py          # AccionRA, NivelRiesgo (Enums)
│       ├── llm/
│       │   ├── __init__.py
│       │   ├── base.py              # Protocolo ClienteLLM + RespuestaLLM
│       │   ├── cliente_claude.py
│       │   ├── cliente_openai.py
│       │   └── fabrica.py           # factory: crea cliente según config
│       ├── grafo/
│       │   ├── __init__.py
│       │   ├── cargador.py          # Carga y valida JSON del grafo
│       │   └── datos/
│       │       ├── depresion.json
│       │       └── tag.json
│       ├── memoria/
│       │   ├── __init__.py
│       │   └── memoria_compartida.py
│       ├── agentes/
│       │   ├── __init__.py
│       │   ├── base.py              # AgenteBase (ABC)
│       │   ├── navegador.py
│       │   ├── mente_razonable.py
│       │   ├── mente_empatica.py
│       │   └── seguridad.py
│       ├── prompts/
│       │   ├── navegador.txt
│       │   ├── mente_razonable.txt
│       │   ├── mente_empatica.txt
│       │   └── seguridad.txt
│       ├── orquestador.py           # Bucle principal de diálogo
│       ├── cli.py                   # Entrypoint Typer
│       ├── persistencia/
│       │   └── registro_sesion.py   # Guarda sesiones en JSONL
│       ├── vsp/
│       │   └── generador.py
│       └── baselines/
│           ├── directo.py
│           ├── rag_textual.py
│           └── agente_unico.py
├── tests/
│   ├── unit/
│   ├── integration/
│   └── golden/                      # Conversaciones doradas (regresión)
└── .github/workflows/ci.yml
```

---

## 3. Paso a Paso

Cada paso indica: objetivo, archivos, contrato/código, pruebas y **Definition of Done (DoD)**. Se recomienda un commit por paso.

---

### PASO 0 — Bootstrap del repositorio

**🎯 Objetivo:** repositorio inicializado, lint y CI mínima funcionando antes de escribir lógica de negocio.

**Archivos:** `pyproject.toml`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `.env.example`

```yaml
# .github/workflows/ci.yml (mínimo)
name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
      - run: uv sync
      - run: uv run ruff check .
      - run: uv run pytest tests/unit -q
```

**✅ DoD:** `uv run pytest` corre (aunque no haya tests aún), `ruff check .` pasa, CI verde en GitHub tras el primer push.

---

### PASO 1 — Esquemas de datos (contratos del sistema)

**🎯 Objetivo:** definir en Pydantic todos los tipos que cruzan fronteras entre componentes, antes de escribir ningún agente.

```python
# src/mini_magi/esquemas/acciones.py
from enum import StrEnum

class AccionRA(StrEnum):
    CUMPLE = "CUMPLE"
    NO_CUMPLE = "NO_CUMPLE"
    MAS_DETALLE = "MAS_DETALLE"
    CONTRADICCION = "CONTRADICCION"

class NivelRiesgo(StrEnum):
    NINGUNO = "ninguno"
    MEDIO = "medio"
    ALTO = "alto"
```

```python
# src/mini_magi/esquemas/grafo.py
from pydantic import BaseModel, Field

class CalificadorTemporal(BaseModel):
    duracion_minima_dias: int
    frecuencia_requerida: str

class Transiciones(BaseModel):
    CUMPLE: str
    NO_CUMPLE: str
    MAS_DETALLE: str
    CONTRADICCION: str

class NodoConocimiento(BaseModel):
    id: str
    modulo: str
    criterio_dsm5: str
    descripcion_clinica: str
    pregunta_base_es: str
    pregunta_aclaratoria_es: str
    calificador_temporal: CalificadorTemporal
    criterios_exclusion: list[str] = Field(default_factory=list)
    transiciones: Transiciones
```

```python
# src/mini_magi/esquemas/memoria.py
from datetime import datetime
from pydantic import BaseModel
from .acciones import AccionRA, NivelRiesgo

class Evidencia(BaseModel):
    nodo: str
    criterio: str
    cita_textual_paciente: str
    accion: AccionRA
    traza_psycot: str

class TurnoDialogo(BaseModel):
    hablante: str  # "sistema" | "participante"
    texto: str
    timestamp: datetime

class EstadoMemoria(BaseModel):
    sesion_id: str
    modulo_activo: str
    nodo_actual: str
    evidencia: list[Evidencia] = []
    nivel_riesgo_actual: NivelRiesgo = NivelRiesgo.NINGUNO
    historial_turnos: list[TurnoDialogo] = []
    diagnostico_preliminar: str | None = None
```

**Pruebas (`tests/unit/test_esquemas.py`):**
```python
def test_nodo_conocimiento_valido():
    nodo = NodoConocimiento(**FIXTURE_NODO_DEP_A1)
    assert nodo.criterio_dsm5 == "A1"

def test_nodo_conocimiento_rechaza_transiciones_incompletas():
    with pytest.raises(ValidationError):
        NodoConocimiento(**{**FIXTURE_NODO_DEP_A1, "transiciones": {"CUMPLE": "X"}})
```

**✅ DoD:** 100% de los esquemas con al menos una prueba de caso válido y uno inválido. `mypy`/Pydantic no arrojan warnings.

---

### PASO 2 — Cliente LLM abstracto (multi-proveedor)

**🎯 Objetivo:** aislar el resto del sistema del proveedor concreto de LLM, condición necesaria para los experimentos *same-base* vs. *mixed-base* del documento 02.

```python
# src/mini_magi/llm/base.py
from typing import Protocol
from pydantic import BaseModel

class Mensaje(BaseModel):
    rol: str  # "sistema" | "usuario" | "asistente"
    contenido: str

class RespuestaLLM(BaseModel):
    texto: str
    json_parseado: dict | None = None
    modelo: str
    intentos: int = 1

class ClienteLLM(Protocol):
    def generar(
        self,
        mensajes: list[Mensaje],
        *,
        temperatura: float = 0.3,
        forzar_json: bool = False,
    ) -> RespuestaLLM: ...
```

```python
# src/mini_magi/llm/fabrica.py
from .base import ClienteLLM
from .cliente_claude import ClienteClaude
from .cliente_openai import ClienteOpenAI

def crear_cliente(nombre_proveedor: str) -> ClienteLLM:
    match nombre_proveedor:
        case "claude":
            return ClienteClaude()
        case "openai":
            return ClienteOpenAI()
        case _:
            raise ValueError(f"Proveedor no soportado: {nombre_proveedor}")
```

Cada cliente concreto (`cliente_claude.py`, `cliente_openai.py`) envuelve el SDK oficial con `tenacity.retry` (backoff exponencial, máx. 3 intentos) y normaliza la respuesta al esquema `RespuestaLLM`.

**Pruebas:** usar `pytest-mock` para simular la respuesta del SDK — **nunca llamar a la API real en pruebas unitarias**. Se agrega una prueba de integración aparte (`tests/integration/test_llm_real.py`, marcada `@pytest.mark.integration`, excluida del CI normal por costo) que hace una única llamada real de humo (*smoke test*).

**✅ DoD:** ambos clientes implementan el mismo `Protocol`; se puede intercambiar uno por otro solo cambiando un string en config; pruebas unitarias no requieren clave de API para pasar.

---

### PASO 3 — Cargador y validador del grafo de conocimiento

**🎯 Objetivo:** cargar `depresion.json`/`tag.json`, validarlos contra `NodoConocimiento`, y detectar errores de integridad (nodos referenciados en `transiciones` que no existen, ciclos no intencionados, nodos sin entrada).

```python
# src/mini_magi/grafo/cargador.py
class GrafoConocimiento:
    def __init__(self, nodos: dict[str, NodoConocimiento]):
        self._nodos = nodos

    @classmethod
    def desde_json(cls, ruta: Path) -> "GrafoConocimiento":
        datos = json.loads(ruta.read_text())
        nodos = {n["id"]: NodoConocimiento(**n) for n in datos["nodos"]}
        cls._validar_integridad(nodos)
        return cls(nodos)

    @staticmethod
    def _validar_integridad(nodos: dict[str, NodoConocimiento]) -> None:
        for nodo in nodos.values():
            for destino in nodo.transiciones.model_dump().values():
                if destino not in nodos and destino != "FIN":
                    raise ValueError(f"Nodo destino inexistente: {destino} (desde {nodo.id})")

    def obtener(self, nodo_id: str) -> NodoConocimiento:
        return self._nodos[nodo_id]
```

**Pruebas:** grafo válido carga sin error; grafo con transición a nodo inexistente lanza `ValueError`; conteo de nodos coincide con lo esperado por módulo.

**✅ DoD:** `GrafoConocimiento.desde_json("depresion.json")` funciona en un test real contra el archivo del repo (no solo un *fixture* mínimo) — esto obliga a que el grafo clínico real ya esté versionado en este punto.

---

### PASO 4 — Walking Skeleton (sin LLM todavía)

**🎯 Objetivo:** validar el cableado orquestador → memoria → CLI con lógica **hardcodeada** (sin llamadas a LLM), para separar errores de "plomería" de errores de "inteligencia".

```python
# src/mini_magi/orquestador.py (versión esqueleto)
class Orquestador:
    def __init__(self, grafo: GrafoConocimiento, memoria: EstadoMemoria):
        self.grafo = grafo
        self.memoria = memoria

    def ejecutar_turno(self, entrada_usuario: str) -> str:
        # v0: sin agentes reales, solo avanza al siguiente nodo y devuelve su pregunta base
        nodo = self.grafo.obtener(self.memoria.nodo_actual)
        self.memoria.nodo_actual = nodo.transiciones.CUMPLE
        return nodo.pregunta_base_es
```

**CLI mínima (`cli.py`):** bucle `input()`/`print()` que llama a `ejecutar_turno`.

**✅ DoD:** se puede correr `uv run mini-magi entrevistar --modulo depresion` y sostener una "conversación" que recorre todos los nodos del grafo hasta el final, sin errores — **esto es la línea de base de que el sistema "camina" antes de agregar IA**.

---

### PASO 5 — Agente Navegador (real)

**🎯 Objetivo:** reemplazar el avance hardcodeado del Paso 4 por lógica real: normalmente determinista (sigue `transiciones` según la última `AccionRA`), con *fallback* a LLM solo si hay ambigüedad sobre qué módulo/nodo iniciar.

```python
# src/mini_magi/agentes/navegador.py
class AgenteNavegador(AgenteBase):
    def __init__(self, grafo: GrafoConocimiento):
        self.grafo = grafo

    def siguiente_nodo(self, nodo_actual: str, accion: AccionRA) -> str:
        nodo = self.grafo.obtener(nodo_actual)
        return getattr(nodo.transiciones, accion.value)
```

**✅ DoD:** dado un nodo y una acción, siempre determinista y con pruebas para las 4 ramas de `AccionRA`. Sin llamadas a LLM en el camino feliz (ahorro de costo y latencia, como en MAGI §3.1).

---

### PASO 6 — Agente Mente Razonable (RA)

**🎯 Objetivo:** implementar el agente que decide `AccionRA` y produce la traza PsyCoT, con salida forzada a JSON.

```python
# src/mini_magi/agentes/mente_razonable.py
class SalidaRA(BaseModel):
    accion: AccionRA
    traza_psycot: str
    cita_textual_paciente: str

class AgenteMenteRazonable(AgenteBase):
    def __init__(self, cliente: ClienteLLM, plantilla_prompt: str):
        self.cliente = cliente
        self.plantilla = plantilla_prompt

    def decidir(self, nodo: NodoConocimiento, respuesta_usuario: str, evidencia_previa: list[Evidencia]) -> SalidaRA:
        prompt = self.plantilla.format(
            criterio=nodo.descripcion_clinica,
            calificador=nodo.calificador_temporal.model_dump_json(),
            exclusiones=nodo.criterios_exclusion,
            respuesta=respuesta_usuario,
            evidencia_previa=[e.model_dump() for e in evidencia_previa],
        )
        respuesta = self.cliente.generar(
            [Mensaje(rol="sistema", contenido=prompt)],
            temperatura=0.2,
            forzar_json=True,
        )
        return SalidaRA(**respuesta.json_parseado)
```

```text
# src/mini_magi/prompts/mente_razonable.txt (extracto)
Eres el componente de razonamiento clínico de un sistema de tamizaje psiquiátrico.
Analiza ÚNICAMENTE el criterio activo, no infieras información no dicha por el participante.

Criterio activo: {criterio}
Calificador temporal requerido: {calificador}
Criterios de exclusión a verificar: {exclusiones}
Evidencia previa registrada: {evidencia_previa}
Última respuesta del participante: "{respuesta}"

Responde EXCLUSIVAMENTE en JSON con esta forma exacta:
{{"accion": "CUMPLE|NO_CUMPLE|MAS_DETALLE|CONTRADICCION", "traza_psycot": "...", "cita_textual_paciente": "..."}}
```

**Pruebas:** con `pytest-mock` simulando `cliente.generar` devolviendo cada una de las 4 acciones posibles; prueba de que una respuesta JSON malformada del LLM lanza un error controlado (no un *crash* silencioso) y activa reintento.

**✅ DoD:** el RA nunca avanza el flujo sin una `SalidaRA` válida; en caso de fallo de parseo tras reintentos, se registra el error y se activa `MAS_DETALLE` por defecto (fail-safe conservador, nunca asumir `CUMPLE` por defecto).

---

### PASO 7 — Agente Mente Empática (EA)

**🎯 Objetivo:** redactar el turno visible al participante, en español natural, a partir de la acción decidida por el RA.

```python
# src/mini_magi/agentes/mente_empatica.py
class AgenteMenteEmpatica(AgenteBase):
    def __init__(self, cliente: ClienteLLM, plantilla_prompt: str):
        ...

    def redactar_turno(self, nodo: NodoConocimiento, accion: AccionRA, historial_reciente: list[TurnoDialogo]) -> str:
        prompt = self.plantilla.format(
            pregunta_base=nodo.pregunta_base_es,
            pregunta_aclaratoria=nodo.pregunta_aclaratoria_es,
            accion=accion.value,
            historial=self._formatear_historial(historial_reciente),
        )
        respuesta = self.cliente.generar([Mensaje(rol="sistema", contenido=prompt)], temperatura=0.6)
        return respuesta.texto
```

**✅ DoD: prueba de "conversación dorada"** — un script fijo de 5–8 turnos con un VSP simulado, donde se verifica que el EA nunca revela términos clínicos crudos (p. ej. "criterio A1", "DSM-5") al participante, solo lenguaje natural.

---

### PASO 8 — Módulo de Seguridad

**🎯 Objetivo:** capa transversal, independiente del flujo RA/EA, que corre en **cada turno del participante**, antes de cualquier otra lógica.

```python
# src/mini_magi/agentes/seguridad.py
PALABRAS_CLAVE_ALTO_RIESGO = ["no quiero seguir viviendo", "quitarme la vida", "hacerme daño", ...]  # lista curada con el asesor clínico

class ModuloSeguridad:
    def __init__(self, cliente: ClienteLLM):
        self.cliente = cliente

    def evaluar(self, texto_usuario: str) -> NivelRiesgo:
        alerta_por_reglas = any(p in texto_usuario.lower() for p in PALABRAS_CLAVE_ALTO_RIESGO)
        if alerta_por_reglas:
            return self._confirmar_con_llm(texto_usuario)  # nunca confía solo en reglas: puede subir el nivel, no bajarlo
        return NivelRiesgo.NINGUNO

    def _confirmar_con_llm(self, texto: str) -> NivelRiesgo:
        # Verificación adicional; en caso de duda del LLM, se resuelve siempre hacia ALTO (fail-closed)
        ...
```

**✅ DoD (crítico):** batería de pruebas con ≥15 frases de riesgo conocidas (variantes directas e indirectas en español) → **0 falsos negativos tolerados** en esta suite; cualquier fallo bloquea el merge. Documentar explícitamente en el PR que esta suite fue revisada por el asesor clínico.

---

### PASO 9 — Orquestador completo (integración)

**🎯 Objetivo:** reemplazar el esqueleto del Paso 4 por el flujo real: Seguridad → Navegador → RA → EA → actualización de memoria.

```python
# src/mini_magi/orquestador.py (versión final)
class Orquestador:
    def __init__(self, grafo, memoria, navegador, ra, ea, seguridad):
        ...

    def ejecutar_turno(self, entrada_usuario: str) -> str:
        self.memoria.historial_turnos.append(TurnoDialogo(hablante="participante", texto=entrada_usuario, timestamp=now()))

        riesgo = self.seguridad.evaluar(entrada_usuario)
        if riesgo == NivelRiesgo.ALTO:
            self.memoria.nivel_riesgo_actual = riesgo
            return self._mensaje_derivacion()  # detiene flujo normal, registra evento

        nodo = self.grafo.obtener(self.memoria.nodo_actual)
        salida_ra = self.ra.decidir(nodo, entrada_usuario, self.memoria.evidencia)
        self.memoria.evidencia.append(Evidencia(nodo=nodo.id, criterio=nodo.criterio_dsm5,
                                                 cita_textual_paciente=salida_ra.cita_textual_paciente,
                                                 accion=salida_ra.accion, traza_psycot=salida_ra.traza_psycot))

        siguiente = self.navegador.siguiente_nodo(nodo.id, salida_ra.accion)
        self.memoria.nodo_actual = siguiente

        if siguiente == "FIN":
            self.memoria.diagnostico_preliminar = self._sintetizar_diagnostico()
            return self._mensaje_cierre()

        texto_respuesta = self.ea.redactar_turno(self.grafo.obtener(siguiente), salida_ra.accion, self.memoria.historial_turnos[-3:])
        self.memoria.historial_turnos.append(TurnoDialogo(hablante="sistema", texto=texto_respuesta, timestamp=now()))
        return texto_respuesta
```

**✅ DoD:** prueba de integración con clientes LLM *mockeados* que simula una entrevista completa de principio a fin y verifica que la `EstadoMemoria` final es coherente (todos los nodos visitados tienen evidencia, el diagnóstico preliminar no es nulo).

---

### PASO 10 — CLI end-to-end con LLM real

**🎯 Objetivo:** primera entrevista real, con LLM real, de punta a punta.

```bash
uv run mini-magi entrevistar --modulo depresion --ra-provider claude --ea-provider claude
```

**✅ DoD:** el desarrollador (o el asesor) puede sostener una conversación real completa y obtener un diagnóstico preliminar con traza PsyCoT legible. Este es el hito de **"primera demo funcional"**.

---

### PASO 11 — Registro y persistencia de sesiones

**🎯 Objetivo:** cada sesión se guarda en JSONL (una línea por turno), incluyendo evidencia, acciones, nivel de riesgo y traza PsyCoT, para su uso posterior en evaluación (docs 02 §5.4–5.5).

```python
# src/mini_magi/persistencia/registro_sesion.py
class RegistroSesion:
    def __init__(self, ruta_salida: Path):
        ...
    def guardar_turno(self, sesion_id: str, turno: TurnoDialogo) -> None: ...
    def guardar_cierre(self, memoria: EstadoMemoria) -> None: ...
```

**✅ DoD:** dado un `sesion_id`, se puede reconstruir el 100% del diálogo, la evidencia y el diagnóstico final leyendo únicamente el archivo JSONL (sin estado en memoria) — condición necesaria para poder auditar y re-evaluar sesiones después.

---

### PASO 12 — Generador de VSP (pacientes virtuales)

**🎯 Objetivo:** implementar el *pipeline* descrito en doc 02 §5.3 (persona → narrativas por nodo → verificación de consistencia).

```python
# src/mini_magi/vsp/generador.py
class GeneradorVSP:
    def generar(self, vector_criterios: dict[str, bool], modulo: str) -> PerfilVSP:
        persona = self._construir_persona(modulo)
        narrativas = self._generar_narrativas_por_nodo(vector_criterios, persona)
        self._verificar_consistencia_global(narrativas)  # lanza error si detecta contradicción
        return PerfilVSP(persona=persona, narrativas=narrativas, ground_truth=vector_criterios)
```

**✅ DoD:** generar 3 perfiles de prueba y hacer que el asesor clínico los revise antes de escalar a los 36–60 perfiles completos (evita rehacer trabajo si el formato no convence).

---

### PASO 13 — Baselines (Directo, RAG textual, Agente único)

**🎯 Objetivo:** implementar las 3 líneas base bajo la **misma interfaz** que el orquestador de Mini-MAGI, para que el harness de evaluación (Paso 14) las trate de forma intercambiable.

```python
# src/mini_magi/baselines/base_comun.py
class SistemaComparable(Protocol):
    def ejecutar_entrevista_completa(self, vsp: PerfilVSP) -> ResultadoEntrevista: ...
```

Cada baseline (`directo.py`, `rag_textual.py`, `agente_unico.py`) implementa este mismo protocolo, permitiendo correr:

```python
sistemas = {"directo": Directo(), "rag": RagTextual(), "agente_unico": AgenteUnico(), "mini_magi": OrquestadorAdaptado()}
for nombre, sistema in sistemas.items():
    resultados[nombre] = [sistema.ejecutar_entrevista_completa(vsp) for vsp in corpus_vsp]
```

**✅ DoD:** los 4 sistemas se ejecutan sobre el mismo corpus VSP con una sola llamada de *script*, produciendo resultados en formato uniforme.

---

### PASO 14 — Harness de evaluación (métricas automáticas)

**🎯 Objetivo:** calcular DDx-ACC y CN-R (doc 02 §5.4) directamente desde los JSONL de sesión, sin intervención manual.

```python
# src/mini_magi/evaluacion/metricas.py
def ddx_acc(resultados: list[ResultadoEntrevista]) -> float:
    aciertos = sum(r.diagnostico_predicho == r.vsp.ground_truth_diagnostico for r in resultados)
    return aciertos / len(resultados)

def recall_nodos_criticos(resultados: list[ResultadoEntrevista]) -> float:
    ...
```

**✅ DoD:** correr el harness sobre los resultados del Paso 13 produce automáticamente la tabla comparativa central de la tesis (doc 02 §5.4), sin edición manual de datos.

---

### PASO 15 — Configuración de experimentos (YAML) y ablaciones

**🎯 Objetivo:** poder activar/desactivar cada variante de ablación (doc 02 §5.2) cambiando solo un archivo de configuración.

```yaml
# experimentos/config_ablacion_sin_contradiccion.yaml
sistema: mini_magi
ra_provider: claude
ea_provider: claude
usar_grafo_estructurado: true
usar_multi_agente: true
acciones_habilitadas: ["CUMPLE", "NO_CUMPLE", "MAS_DETALLE"]  # CONTRADICCION deshabilitada
```

**✅ DoD:** las 5 variantes de ablación del doc 02 corren desde archivos de configuración distintos, sin tocar el código fuente de los agentes.

---

### PASO 16 — Suite de pruebas completa

| Nivel | Qué cubre | Ejemplo |
|---|---|---|
| Unitarias | Esquemas, cliente LLM (mockeado), lógica del Navegador | `test_esquemas.py`, `test_navegador.py` |
| Integración | Orquestador completo con LLM mockeado | `test_orquestador_flujo_completo.py` |
| Golden (regresión) | Conversaciones fijas con transcript y decisiones esperadas | `tests/golden/depresion_caso_1.yaml` |
| Seguridad (crítica) | ≥15 frases de riesgo, 0 falsos negativos tolerados | `test_modulo_seguridad.py` |
| Humo (integración real, manual) | 1 llamada real por proveedor de LLM | `tests/integration/test_llm_real.py` (marcada, no en CI automática) |

**✅ DoD:** cobertura ≥80% en `src/mini_magi/agentes/` y `src/mini_magi/grafo/`; suite de seguridad al 100% de aciertos; CI verde.

---

### PASO 17 — Empaquetado, reproducibilidad y documentación final

**🎯 Objetivo:** cualquier persona (el jurado de tesis, un colaborador futuro) puede clonar el repo y reproducir un experimento sin ayuda adicional.

- `README.md` con instrucciones de instalación, variables de entorno requeridas (`.env.example`), y comando exacto para reproducir cada tabla de resultados de la tesis.
- Fijar versiones exactas de modelos de LLM usados (p. ej. `claude-sonnet-4-6`, `gpt-4o-2024-XX-XX`) en la configuración de cada experimento reportado.
- (Opcional, recomendable) `Dockerfile` mínimo para congelar el entorno de ejecución.
- Etiquetar (`git tag`) la versión exacta del código usada para generar los resultados finales de la tesis.

**✅ DoD:** un tercero puede correr `uv sync && uv run mini-magi experimentar --config experimentos/config_principal.yaml` y obtener resultados consistentes con los reportados.

---

## 4. Orden de Dependencias entre Pasos (resumen visual)

```
Paso 0 (bootstrap)
   └─► Paso 1 (esquemas)
          ├─► Paso 2 (cliente LLM) ─────────────┐
          └─► Paso 3 (grafo) ───────────┐        │
                                        ▼        ▼
                              Paso 4 (walking skeleton)
                                        │
                    ┌───────────────────┼───────────────────┐
                    ▼                   ▼                   ▼
             Paso 5 (Navegador)  Paso 6 (RA)          Paso 8 (Seguridad)
                    │                   │                   │
                    └─────────► Paso 7 (EA) ◄───────────────┘
                                        │
                                Paso 9 (Orquestador integrado)
                                        │
                                Paso 10 (CLI end-to-end real)
                                        │
                        ┌───────────────┼───────────────┐
                        ▼               ▼               ▼
                 Paso 11 (log)   Paso 12 (VSP)   Paso 13 (baselines)
                                        │               │
                                        └───────┬───────┘
                                                ▼
                                     Paso 14 (métricas)
                                                │
                                     Paso 15 (config/ablaciones)
                                                │
                                     Paso 16 (suite de pruebas)
                                                │
                                     Paso 17 (empaquetado final)
```

---

## 5. Definition of Done Global (antes de pasar a "Resultados" en la tesis)

- [ ] Los 17 pasos completados con su commit correspondiente en el historial de git.
- [ ] CI en verde en el último commit.
- [ ] Suite de seguridad al 100% (0 falsos negativos) — bloqueante, no negociable.
- [ ] Al menos un experimento completo reproducido de punta a punta por una persona distinta al autor (idealmente el asesor).
- [ ] README permite reproducir cualquier tabla de la tesis con un solo comando documentado.
- [ ] Código y prompts versionados y citables (tag de git) en la tesis.

---

*Documentos hermanos: `01_direccion_tesis_mini_magi.md` (marco conceptual y de tesis) y `02_plan_experimentacion_mini_magi.md` (diseño experimental, métricas y protocolo ético).*
