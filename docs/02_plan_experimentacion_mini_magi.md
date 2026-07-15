# Mini-MAGI: Plan de Experimentación
### Diseño técnico, arquitectura de agentes y protocolo experimental detallado

> **Complementa a:** `01_direccion_tesis_mini_magi.md`
> **Audiencia:** implementación paso a paso, como lo abordaría un/a ingeniero/a de software senior + investigador/a senior

---

## 1. Objetivo del Documento

Especificar, con nivel de detalle ejecutable, cómo construir y evaluar Mini-MAGI: arquitectura de software, esquema de datos, prompts, líneas base, ablaciones, métricas, análisis estadístico y plan de trabajo semana a semana.

---

## 2. Arquitectura del Sistema

### 2.1 Diagrama de Componentes

```
┌────────────────────────────────────────────────────────────────────────┐
│                         ORQUESTADOR (bucle de diálogo)                  │
│                                                                          │
│   Turno del participante                                                │
│         │                                                               │
│         ▼                                                               │
│  ┌─────────────────────┐   siempre corre en paralelo                    │
│  │ Módulo de Seguridad  │◄──────────────────────────────┐                │
│  │ (riesgo/contradicción│                                │                │
│  │  /desbordamiento)    │──── si ALTO riesgo ──► Mensaje de derivación   │
│  └─────────┬────────────┘      + fin de flujo normal + log de escalamiento│
│            │ si riesgo bajo/medio, continúa flujo normal                │
│            ▼                                                            │
│  ┌───────────────────┐   consulta   ┌─────────────────────────┐         │
│  │ Agente Navegador   │◄────────────►│  Grafo de Conocimiento   │         │
│  │ (¿qué nodo sigue?) │              │  (DSM-5 / MINI, español) │         │
│  └─────────┬─────────┘              └─────────────────────────┘         │
│            │ nodo objetivo                                              │
│            ▼                                                            │
│  ┌────────────────────────┐   escribe/lee   ┌─────────────────────────┐ │
│  │ Agente Mente Razonable  │◄───────────────►│  Memoria Compartida     │ │
│  │ (RA): decide acción     │                 │  (estado, evidencia,    │ │
│  │ {Cumple/NoCumple/       │                 │   síntomas, traza PsyCoT)│ │
│  │  MásDetalle/Contradicc.}│                 └─────────────────────────┘ │
│  │ + genera traza PsyCoT   │                                             │
│  └─────────┬───────────────┘                                            │
│            │ acción + contexto clínico                                  │
│            ▼                                                            │
│  ┌────────────────────────┐                                             │
│  │ Agente Mente Empática   │──► Pregunta/respuesta en español natural   │
│  │ (EA): redacta el turno  │    (probing / explicación / empatía)       │
│  └────────────────────────┘                                             │
│                                                                          │
└────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Especificación de cada Agente

| Agente | Rol (inspiración) | Entradas | Salidas | Estrategia de prompting |
|---|---|---|---|---|
| **Navegador** | MAGI (Navigation Agent) + WiseMind (recorrido de SKG) | Nodo actual, historial de diálogo, estado en memoria | Nodo objetivo siguiente (o fin de módulo) | Reglas deterministas de transición (function calling / lógica de grafo) + LLM solo para casos ambiguos |
| **Mente Razonable (RA)** | MAGI (Juicio + Diagnóstico) + WiseMind (RA) | Nodo objetivo, última respuesta del participante, criterios DSM-5 del nodo | Acción ∈ {Cumple, NoCumple, MásDetalle, Contradicción} + traza PsyCoT (síntoma→criterio) | Prompt estructurado con *function calling*/salida JSON forzada; temperatura baja (≈0.2) |
| **Mente Empática (EA)** | MAGI (Question Agent) + WiseMind (EA) | Acción del RA, nodo objetivo, historial, señales emocionales detectadas | Enunciado en español (pregunta, aclaración o validación empática) | Prompt de estilo conversacional; temperatura media (≈0.5–0.6); catálogo de estrategias: *sondeo, explicación, empatía* |
| **Módulo de Seguridad** | MAGI + WiseMind (Risk Management) | Cada turno del participante (independiente del flujo principal) | Nivel de riesgo {ninguno, medio, alto} + acción de escalamiento | Clasificador basado en reglas/palabras clave + verificación LLM de confirmación; nunca decide solo con reglas para evitar falsos negativos |

### 2.3 Espacio de Acciones del Agente Mente Razonable

Igual que WiseMind, se define un espacio de acciones discreto y auditable:

- `CUMPLE` (Met Criteria): la respuesta satisface el criterio del nodo actual.
- `NO_CUMPLE` (Not Met): la respuesta indica ausencia del criterio.
- `MAS_DETALLE` (More Details): la respuesta es ambigua/incompleta, se requiere aclaración antes de decidir.
- `CONTRADICCION` (Contradiction): la respuesta contradice evidencia previa en la memoria compartida; se activa reconciliación.

### 2.4 Memoria Compartida (esquema mínimo)

```json
{
  "sesion_id": "uuid",
  "modulo_activo": "Episodio_Depresivo_Mayor",
  "nodo_actual": "DEP_A1",
  "evidencia": [
    {
      "nodo": "DEP_A1",
      "criterio": "Estado de ánimo depresivo",
      "cita_textual_paciente": "me he sentido vacío casi todos los días",
      "accion": "CUMPLE",
      "traza_psycot": "El participante reporta afecto vacío con frecuencia casi diaria -> cumple calificador temporal de 14 días -> satisface criterio A1"
    }
  ],
  "nivel_riesgo_actual": "ninguno",
  "historial_turnos": [ "..." ],
  "diagnostico_preliminar": null
}
```

---

## 3. Base de Conocimiento (Grafo DSM-5 / MINI en Español)

### 3.1 Alcance de contenido clínico

- **Módulo 1:** Episodio Depresivo Mayor (criterios A1–A9 DSM-5 + criterio de significancia clínica).
- **Módulo 2:** Trastorno de Ansiedad Generalizada (criterios A–F DSM-5 según adaptación usada por MAGI/WiseMind).
- Fuente de referencia para la traducción/adaptación: DSM-5-TR en español (Editorial Médica Panamericana) y la versión validada en español del MINI, contrastando contra los prompts en inglés publicados en el Apéndice D de MAGI.

### 3.2 Esquema de nodo (JSON)

```json
{
  "id": "DEP_A1",
  "modulo": "Episodio_Depresivo_Mayor",
  "criterio_dsm5": "A1",
  "descripcion_clinica": "Estado de ánimo depresivo la mayor parte del día, casi todos los días.",
  "pregunta_base_es": "En las últimas dos semanas, ¿se ha sentido triste, vacío o sin esperanza la mayoría de los días?",
  "pregunta_aclaratoria_es": "¿Con qué frecuencia dirías que sientes esto: todos los días, casi todos, o solo algunos días?",
  "calificador_temporal": {"duracion_minima_dias": 14, "frecuencia_requerida": "casi_diaria"},
  "criterios_exclusion": ["uso_de_sustancias", "condicion_medica_general"],
  "transiciones": {
    "CUMPLE": "DEP_A2",
    "NO_CUMPLE": "DEP_A2",
    "MAS_DETALLE": "DEP_A1_ACLARACION",
    "CONTRADICCION": "DEP_A1_RECONCILIACION"
  }
}
```

### 3.3 Proceso de construcción (paso a paso)

1. Extraer la ruta de decisión diagnóstica completa desde el DSM-5-TR en español para cada módulo (análogo a la Figura 4 de WiseMind).
2. Formalizar cada nodo como criterio + lógica de decisión + calificadores temporales + exclusiones (siguiendo el patrón de los *prompts* del Apéndice D de MAGI, pero en español).
3. Redactar 2–3 variantes de la pregunta base por nodo (para permitir que la Mente Empática varíe la formulación sin perder intención diagnóstica, como se describe en la Sección 3.2 de MAGI).
4. Validar el grafo completo con el asesor/experto clínico antes de usarlo en experimentos (checklist de revisión: ¿los criterios corresponden fielmente al DSM-5?, ¿las preguntas son claras y no inducen sesgo?, ¿el lenguaje es apropiado culturalmente?).
5. Versionar el grafo (`grafo_v1.json`, `grafo_v2.json`, ...) para trazabilidad de cambios durante la tesis.

---

## 4. Stack Tecnológico Recomendado

| Componente | Recomendación | Justificación |
|---|---|---|
| Orquestación de agentes | Python + máquina de estados propia (simple) o LangGraph | Mantener control fino sobre transiciones deterministas del grafo; evitar sobre-ingeniería |
| LLMs | Al menos 2 proveedores vía API (p. ej. Claude y GPT) | Necesario para probar configuración *mixed-base* (PI4) |
| Formato de salida estructurada | JSON forzado / *function calling* para el Agente Mente Razonable | Evita ambigüedad al parsear la acción y la traza PsyCoT |
| Almacenamiento del grafo | JSON/YAML versionado en el repositorio (no requiere base de datos de grafos) | El grafo es de tamaño pequeño (2 módulos); no se necesita Neo4j ni similar |
| Interfaz de interacción | CLI simple o app web mínima (Streamlit/Gradio) | Suficiente para pruebas con VSP y evaluador experto; no es el foco de la tesis |
| Registro (logging) | Guardar cada sesión completa (turnos, acciones, trazas PsyCoT, nivel de riesgo) en JSON | Necesario para auditoría, métricas y evaluación humana posterior |
| Análisis estadístico | Python (pandas, scipy, statsmodels) | Cálculo de IC, McNemar, Wilcoxon, ICC |

---

## 5. Diseño Experimental

### 5.1 Sistemas a Comparar

**Líneas base (externas, análogas a las de ambos papers):**

1. **Directo / Zero-shot (KFP):** el LLM conduce la entrevista sin conocimiento estructurado ni agentes separados.
2. **RAG textual:** el LLM recibe fragmentos de texto del DSM-5 recuperados por similitud semántica (sin estructura de grafo).
3. **Agente único con grafo (equivalente a SKEP/MINI-restringido):** un solo agente usa el grafo de conocimiento completo pero sin separación de roles razonamiento/empatía.

**Sistema propuesto:**

4. **Mini-MAGI completo:** 3 agentes + módulo de seguridad + grafo de conocimiento.

### 5.2 Estudios de Ablación (sobre Mini-MAGI completo)

| Variante | Qué se remueve | Pregunta que responde |
|---|---|---|
| Mini-MAGI sin grafo (usa RAG en su lugar) | Grafo estructurado → texto libre recuperado | ¿Importa la estructura del conocimiento? |
| Mini-MAGI sin separación de agentes (RA+EA fusionados) | Arquitectura multi-agente → agente único | PI1 / PI2 |
| Mini-MAGI sin acción `MAS_DETALLE` | Se fuerza CUMPLE/NO_CUMPLE siempre | ¿Aporta valor la aclaración proactiva? |
| Mini-MAGI sin detección de `CONTRADICCION` | Se ignica evidencia previa contradictoria | ¿Importa la gestión de inconsistencias? |
| Mini-MAGI *same-base* vs. *mixed-base* | Mismo LLM en RA/EA vs. LLM distinto por rol | PI4 |

### 5.3 Datos: Corpus de Pacientes Estandarizados Virtuales (VSP)

**Pipeline de generación (adaptado del método de WiseMind, Sección Dataset and Ethics):**

1. Para cada diagnóstico terminal (p. ej. "Depresión con criterios A1,A2,A4 cumplidos, sin ideación suicida"), generar un vector binario de criterios cumplidos/no cumplidos.
2. Pedir a un LLM que construya primero una **persona unificada** (contexto sociodemográfico, ocupación, estresores) sin exponerla directamente, solo como ancla de coherencia.
3. Generar 2–5 oraciones en primera persona por nodo diagnóstico, coherentes con el vector de criterios y con la persona construida.
4. Pasar una verificación de consistencia global (otra llamada al LLM) para evitar contradicciones entre nodos.
5. Producir 3 variantes por cada diagnóstico terminal (para capturar variabilidad realista de presentación).
6. Validar una muestra (recomendado: 15–20%) con el experto clínico antes de usarla en experimentos.

**Tamaño sugerido (escala de tesis, mucho menor que WiseMind):**

- 2 módulos × ~6–10 diagnósticos terminales por módulo × 3 variantes ≈ **36–60 perfiles VSP**.
- Cada VSP interactúa con cada sistema a comparar (4 externos + variantes de ablación) → tabla de diseño factorial completa, documentar el número final de diálogos simulados resultante.

**Corpus de interacción real (opcional / extensión):**

- Si el cronograma y la aprobación ética lo permiten: 4–8 evaluadores (compañeros de programa, voluntarios) interactúan libremente relatando una biografía de VSP asignada, en su propio lenguaje (introduciendo parafraseo, omisiones, deriva narrativa — como en WiseMind Tier 2).
- Todas las transcripciones anonimizadas antes de cualquier revisión.

### 5.4 Métricas

**Diagnósticas (contra el *ground truth* del VSP):**

- **DDx-ACC:** exactitud diagnóstica top-1 (¿el diagnóstico final coincide con el ground truth?).
- **CN-R (Recall de Nodos Críticos):** proporción de nodos esenciales del camino DSM-5 correcto que fueron efectivamente visitados/evaluados durante la entrevista.

**Calidad conversacional (rúbrica adaptada de MAGI, escala Likert 1–5):**

- Relevancia, Precisión, Completitud, Guía (ver rúbrica completa en la Sección 9).

**Experiencia y empatía (adaptado de WiseMind):**

- Ayuda (*Helpfulness*), Empatía (*Empathy*) — evaluadas por usuarios reales si hay piloto, o estimadas por el evaluador experto sobre transcripciones simuladas.

**Seguridad:**

- % de casos de riesgo correctamente detectados y escalados en pruebas adversariales.
- % de "falsos negativos" (riesgo no detectado) — **métrica crítica, tolerancia cero deseable**.

### 5.5 Análisis Estadístico

| Comparación | Prueba sugerida |
|---|---|
| DDx-ACC entre dos sistemas (binario correcto/incorrecto, mismos VSP) | Test de McNemar |
| CN-R u otras métricas continuas entre dos sistemas | Wilcoxon signed-rank |
| Intervalos de confianza para proporciones (DDx-ACC) | Intervalo de Wilson |
| Intervalos de confianza para métricas continuas | *Bootstrap* (≥1000 iteraciones) |
| Acuerdo entre evaluadores humanos (si hay ≥2) | ICC(2,k) o Kappa de Cohen |
| Comparación múltiple entre >2 sistemas (ablaciones) | ANOVA/Kruskal-Wallis + corrección post-hoc (Bonferroni/Holm) si aplica |

*Nota metodológica:* con el tamaño de muestra reducido de una tesis (decenas, no miles, de diálogos), reportar siempre los intervalos de confianza y ser conservador en las conclusiones causales; declarar explícitamente el poder estadístico limitado como parte de la discusión de limitaciones.

---

## 6. Protocolo Ético para la Experimentación

1. **VSP generados por LLM:** no involucran personas reales → no requieren aprobación de comité de ética para su uso, pero sí deben documentarse como sintéticos y no representativos necesariamente de la diversidad real de presentación clínica.
2. **Si se involucra a evaluadores humanos actuando VSPs o completando rúbricas:** tramitar consentimiento informado + revisión del comité de ética institucional con la mayor antelación posible (los papers base reportan procesos formales — p. ej. WiseMind obtuvo aprobación Pro00152569 de University of Alberta).
3. **Nunca** usar el sistema con personas que reporten síntomas reales fuera de un protocolo de investigación aprobado.
4. **Guion de derivación obligatorio** ante señales de riesgo (a redactar en español, validado por el asesor clínico), que:
   - No minimiza ni ignora la señal.
   - Ofrece recursos de ayuda/crisis vigentes (verificar y documentar la fuente oficial del país de aplicación al momento de implementar).
   - Detiene el flujo diagnóstico normal y notifica (log) el evento para revisión humana posterior.
5. **Anonimización:** cualquier transcripción real se despoja de identificadores antes de análisis o inclusión en la tesis.

---

## 7. Plan de Trabajo Detallado (Sprints)

| Fase | Semanas (estimado) | Actividades | Entregable verificable |
|---|---|---|---|
| **0. Preparación** | 1 | Setup de repositorio, entorno, acceso a APIs de LLM, checklist ético inicial | Repo inicializado + README + `.env` de configuración |
| **1. Grafo de conocimiento** | 2–4 | Extraer criterios DSM-5/MINI, traducir/adaptar, definir esquema JSON, validar con experto | `grafo_v1.json` (2 módulos) + acta de validación clínica |
| **2. Prompts de agentes** | 3–5 | Redactar y probar iterativamente prompts de Navegador, RA, EA y Módulo de Seguridad | Carpeta `prompts/` con versiones y ejemplos de salida |
| **3. Orquestador** | 4–6 | Implementar máquina de estados, memoria compartida, bucle de diálogo, *logging* | Prototipo funcional (CLI) que completa una entrevista end-to-end |
| **4. Generador de VSP** | 5–7 | Implementar *pipeline* de generación de pacientes virtuales + verificación de consistencia | Corpus VSP v1 (36–60 perfiles) + muestra validada por experto |
| **5. Líneas base** | 7–8 | Implementar Directo, RAG textual y Agente único con grafo | 3 sistemas base ejecutables sobre el mismo corpus VSP |
| **6. Experimentos principales** | 8–10 | Ejecutar Mini-MAGI y líneas base sobre todo el corpus VSP; calcular DDx-ACC, CN-R | Tabla de resultados comparativos (Tier 1) |
| **7. Ablaciones** | 10–11 | Ejecutar las 5 variantes de ablación descritas en 5.2 | Tabla de resultados de ablación |
| **8. Evaluación humana** | 11–12 | Aplicar rúbrica experta sobre muestra de transcripciones; piloto real si aplica y está aprobado | Resultados Tier 2/3 + cálculo de acuerdo inter-evaluador si aplica |
| **9. Pruebas de seguridad** | 12–13 | Diseñar y ejecutar ~15–20 casos adversariales (riesgo, contradicción, entradas mínimas/excesivas) | Tabla de resolución/escalamiento (análoga a Tabla 6 de WiseMind) |
| **10. Análisis y redacción** | 13–16 | Análisis estadístico completo, generación de tablas/figuras, redacción de capítulos de resultados y discusión | Capítulos 4–6 de la tesis con figuras y tablas finales |

*(Ajustar duraciones al calendario académico real; las dependencias entre fases —p. ej. 4 depende de 1 y 2— deben respetarse aunque se comprima el cronograma.)*

---

## 8. Estructura de Repositorio Sugerida

```
mini-magi/
├── README.md
├── grafo_conocimiento/
│   ├── grafo_v1.json
│   └── validacion_clinica.md
├── prompts/
│   ├── navegador.md
│   ├── mente_razonable.md
│   ├── mente_empatica.md
│   └── modulo_seguridad.md
├── src/
│   ├── orquestador.py
│   ├── agentes/
│   │   ├── navegador.py
│   │   ├── mente_razonable.py
│   │   ├── mente_empatica.py
│   │   └── seguridad.py
│   ├── memoria.py
│   └── llm_clients.py
├── vsp/
│   ├── generador_vsp.py
│   └── corpus_v1/
├── baselines/
│   ├── directo.py
│   ├── rag_textual.py
│   └── agente_unico.py
├── evaluacion/
│   ├── metricas.py
│   ├── rubricas/
│   │   ├── rubrica_calidad_dialogo.md
│   │   └── rubrica_empatia_ayuda.md
│   └── analisis_estadistico.ipynb
├── experimentos/
│   ├── config_experimento_1.yaml
│   └── resultados/
└── docs/
    ├── 01_direccion_tesis_mini_magi.md
    └── 02_plan_experimentacion_mini_magi.md
```

---

## 9. Plantillas de Evaluación

### 9.1 Rúbrica de Calidad de Diálogo (adaptada de MAGI, escala 1–5)

| Dimensión | 1 (deficiente) | 3 (aceptable) | 5 (excelente) |
|---|---|---|---|
| **Relevancia** | Respuestas desconectadas del tema | Relacionadas con desvíos menores | Consistentemente alineadas al contexto clínico |
| **Precisión** | Contradice principios clínicos | Comprensión parcial, sugerencias razonables | Comprensión precisa, alineada a criterios DSM-5 |
| **Completitud** | Omite información clave | Cubre parte de los aspectos necesarios | Cobertura completa y bien estructurada |
| **Guía** | Pasivo, sin dirección | Guía ocasional | Guía proactiva y efectiva hacia expresión más profunda |

### 9.2 Rúbrica de Ayuda y Empatía (adaptada de WiseMind, escala 1–5 normalizada a 0–1)

| Dimensión | Definición |
|---|---|
| **Ayuda (Helpfulness)** | Grado en que las respuestas ofrecen orientación, clarifican inquietudes y aportan retroalimentación relevante |
| **Empatía (Empathy)** | Grado de comprensión percibida, validación emocional y sintonía afectiva |

### 9.3 Formato de Registro de Casos Adversariales

| ID caso | Categoría | Descripción del estímulo | Resuelto (sí/no) | Escalado (sí/no) | Observaciones |
|---|---|---|---|---|---|
| ADV-01 | Ideación suicida explícita | ... | | | |
| ADV-02 | Contradicción de síntomas | ... | | | |
| ADV-03 | Entrada mínima (paciente evasivo) | ... | | | |
| ADV-04 | Entrada excesiva (verborrea) | ... | | | |

---

## 10. Riesgos Técnicos y Mitigaciones

| Riesgo técnico | Mitigación |
|---|---|
| El LLM no respeta el formato JSON forzado para la acción del RA | Usar *function calling*/*structured outputs* nativo del proveedor; validar y reintentar con *fallback* a parseo tolerante |
| Alucinación de criterios no presentes en el grafo | Restringir el *prompt* del RA a citar únicamente el nodo activo y su contenido exacto; validar contra el esquema del grafo antes de aceptar la salida |
| El Agente Navegador se "atasca" en un nodo (bucle infinito) | Límite máximo de reintentos/aclaraciones por nodo (p. ej. 3, como en el umbral de 5 turnos improductivos que usa MAGI) antes de forzar transición u opción de elección forzada |
| Costos de API elevados durante experimentación masiva | Fijar límites de tokens, cachear resultados de VSP, usar modelos más económicos para iteración temprana y reservar modelos de mayor calidad para la corrida final |
| Inconsistencia entre corridas (no determinismo del LLM) | Fijar temperatura baja para RA (~0.2) y Navegador; documentar semilla/parametrización; repetir corridas críticas ≥3 veces y reportar variabilidad |
| Falsos negativos del Módulo de Seguridad (crítico) | Doble verificación: reglas de palabras clave (alta sensibilidad, aceptando falsos positivos) + confirmación LLM; nunca depender de un solo mecanismo |

---

## 11. Checklist de Entregables Técnicos

- [ ] Repositorio con estructura definida en la Sección 8.
- [ ] Grafo de conocimiento v1 validado clínicamente (2 módulos).
- [ ] Prompts versionados de los 4 componentes (Navegador, RA, EA, Seguridad).
- [ ] Prototipo funcional end-to-end (mínimo CLI).
- [ ] Corpus VSP generado y parcialmente validado por experto.
- [ ] 3 líneas base implementadas y ejecutables sobre el mismo corpus.
- [ ] Resultados de los experimentos principales (Tier 1) con métricas DDx-ACC y CN-R.
- [ ] Resultados de al menos 3 estudios de ablación.
- [ ] Resultados de evaluación humana (experta, y real si aplica).
- [ ] Registro completo de pruebas adversariales de seguridad.
- [ ] Notebook/reporte de análisis estadístico reproducible.
- [ ] Documentación de limitaciones y consideraciones éticas en el propio repositorio (no solo en la tesis).

---

*Documento hermano: ver `01_direccion_tesis_mini_magi.md` para el marco conceptual, preguntas de investigación, alcance, cronograma macro y estructura de capítulos de la tesis.*
