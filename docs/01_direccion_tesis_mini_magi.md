# Mini-MAGI: Dirección de Tesis
### Entrevista Psiquiátrica Guiada Multi-Agente — Versión Reducida y en Español

> **Estado del documento:** Borrador de dirección de tesis v1.0
> **Basado en:** Bi et al. (2025), *MAGI: Multi-Agent Guided Interview for Psychiatric Assessment* (ACL Findings 2025) y Wu et al. (2026), *WiseMind: A Knowledge-Guided Multi-Agent Framework for Accurate and Empathetic Psychiatric Diagnosis* (npj Digital Medicine)

---

## 1. Resumen Ejecutivo

Mini-MAGI es una propuesta de tesis que adapta y reduce el alcance de dos frameworks recientes de vanguardia (MAGI y WiseMind) para construir un **sistema multi-agente de entrevista psiquiátrica asistida en español**, orientado a intake/triage de dos condiciones (depresión y trastorno de ansiedad generalizada), con:

- Arquitectura de **3 agentes conversacionales + 1 módulo de seguridad**, en vez de los 4–5 componentes de los papers base.
- Un grafo de conocimiento estructurado derivado del **DSM-5-TR y el módulo MINI**, adaptado y traducido al español.
- Razonamiento explicable estilo **PsyCoT** (trazabilidad síntoma → criterio → diagnóstico).
- Evaluación viable a escala de tesis: pacientes virtuales simulados (VSP) como método principal, complementados con validación de al menos un experto clínico y, si el cronograma lo permite, un piloto reducido de usuarios reales.

El sistema se presenta explícitamente como **herramienta asistiva de investigación**, no como dispositivo diagnóstico clínico, y opera bajo supervisión humana en todo momento.

---

## 2. Contexto y Motivación

1. **Brecha de acceso a salud mental:** la escasez de profesionales y el costo/tiempo de las entrevistas estructuradas limitan el acceso a evaluación temprana, un problema documentado y agravado en contextos de habla hispana con aún menos herramientas digitales validadas.
2. **Los LLMs muestran potencial pero con riesgos conocidos:** divergencia del protocolo clínico, patrones de interacción rígidos o poco empáticos, y falta de transparencia diagnóstica (los tres "gaps" identificados explícitamente en WiseMind).
3. **Vacío de idioma y contexto cultural:** MAGI y WiseMind fueron diseñados y evaluados en inglés/chino con poblaciones específicas (universitaria china; usuarios de Norteamérica). No existe, hasta donde revisan ambos papers, una adaptación ni validación en español.
4. **Oportunidad metodológica:** ambos papers son recientes (2025/2026), de alto rigor (ACL Findings, npj Digital Medicine) y ofrecen arquitecturas complementarias — replicar y sintetizar sus hallazgos en un contexto nuevo (idioma + escala de tesis) es una contribución original y factible.

---

## 3. Planteamiento del Problema

> ¿Es posible diseñar una arquitectura multi-agente reducida, basada en criterios DSM-5/MINI, que conduzca entrevistas de tamizaje psiquiátrico en español manteniendo rigor diagnóstico, adaptabilidad conversacional y explicabilidad, con una huella de implementación y evaluación viable para un trabajo de tesis?

Sub-problemas derivados:

- ¿La separación de roles (razonamiento clínico vs. comunicación empática) mejora la calidad percibida sin sacrificar precisión diagnóstica, replicando el hallazgo de WiseMind en un entorno distinto (idioma, modelos, escala)?
- ¿Un grafo de conocimiento estructurado en español, más liviano que los usados en los papers base, es suficiente para reducir alucinaciones y mejorar la cobertura de nodos críticos frente a *prompting* directo o RAG textual?
- ¿Qué combinación de LLMs (mismo modelo para todos los agentes vs. modelos distintos por rol) ofrece el mejor balance costo/desempeño en español?
- ¿Cómo deben diseñarse los mecanismos de seguridad (detección de ideación suicida, contradicciones, escalamiento) cuando el sistema opera en español y a escala de prototipo?

---

## 4. Preguntas de Investigación

| # | Pregunta | Papel base que inspira |
|---|---|---|
| PI1 | ¿Un agente único vs. una arquitectura multi-agente con roles separados produce diferencias medibles en precisión diagnóstica (DDx-ACC) y cobertura de criterios (Recall de Nodos Críticos)? | MAGI (4 agentes) / WiseMind (ablación multi-agente) |
| PI2 | ¿La separación explícita "razonamiento" / "empatía" mejora las métricas de experiencia de usuario (ayuda, empatía) sin degradar la precisión clínica? | WiseMind (dual-mind DBT) |
| PI3 | ¿Un razonamiento tipo PsyCoT (trazable por criterio) mejora la concordancia con un evaluador experto frente a razonamiento libre (CoT) o sin razonamiento (vainilla)? | MAGI (PsyCoT) |
| PI4 | ¿Una configuración de modelos mixtos (un LLM para razonamiento, otro para empatía) supera a usar el mismo modelo en ambos roles, en español? | WiseMind (mixed-base) |
| PI5 | ¿El sistema mantiene comportamiento seguro y conservador ante entradas adversariales (lenguaje de riesgo, contradicciones, entradas mínimas o excesivas) en español? | MAGI + WiseMind (protocolos de seguridad) |

---

## 5. Objetivos

### 5.1 Objetivo General

Diseñar, implementar y evaluar **Mini-MAGI**, un framework multi-agente en español para la conducción asistida de entrevistas de tamizaje psiquiátrico (depresión y TAG), basado en criterios DSM-5/MINI, que integre razonamiento clínico explicable y comunicación empática bajo una arquitectura reducida y reproducible a escala de tesis.

### 5.2 Objetivos Específicos

1. Analizar críticamente las arquitecturas, métodos de evaluación y hallazgos de MAGI y WiseMind para extraer un diseño sintetizado y justificado.
2. Construir una base de conocimiento estructurada (grafo) en español para los módulos DSM-5 de Episodio Depresivo Mayor y Trastorno de Ansiedad Generalizada.
3. Implementar una arquitectura de 3 agentes (Navegador, Mente Razonable, Mente Empática) más un módulo de seguridad, con memoria compartida de estado conversacional.
4. Generar un corpus de pacientes estandarizados virtuales (VSP) en español con diagnóstico de referencia (*ground truth*) verificable.
5. Diseñar y ejecutar experimentos comparativos (baselines) y de ablación para responder PI1–PI4.
6. Evaluar la seguridad del sistema mediante pruebas adversariales controladas (PI5).
7. Documentar limitaciones, consideraciones éticas y lineamientos de uso responsable del prototipo.

---

## 6. Propuesta: Arquitectura Mini-MAGI (visión general)

```
                     ┌─────────────────────────┐
                     │   Módulo de Seguridad    │◄──── monitorea cada turno
                     │ (riesgo / contradicción) │
                     └───────────┬─────────────┘
                                 │ escalamiento si aplica
   Participante ───► Agente Navegador ───► Agente Mente Razonable ───► Agente Mente Empática ───► Participante
                     (recorre el grafo        (decide: Cumple /            (redacta la pregunta
                      de conocimiento          No Cumple / Más              siguiente en tono
                      DSM-5/MINI-ES)           Detalle / Contradicción;      empático, en español)
                                                genera traza PsyCoT)
                                 │                        │
                                 └──────── Memoria Compartida (estado, evidencia, síntomas) ────┘
```

- **Agente Navegador** (inspirado en MAGI): recorre el grafo de conocimiento y determina el siguiente nodo/criterio a evaluar.
- **Agente Mente Razonable** (fusión de Juicio + Diagnóstico de MAGI, y RA de WiseMind): decide la acción sobre el criterio actual y produce una traza de razonamiento tipo PsyCoT.
- **Agente Mente Empática** (fusión del Agente de Pregunta de MAGI y EA de WiseMind): traduce la intención diagnóstica en una pregunta empática y natural en español.
- **Módulo de Seguridad**: capa transversal (no solo un agente conversacional) que analiza cada turno en busca de lenguaje de riesgo (ideación suicida/autolesión), contradicciones graves o señales de descompensación, y activa protocolos de derivación humana.

*(El detalle técnico completo de esta arquitectura, esquemas de datos, prompts y plan de experimentos está en el documento complementario: `02_plan_experimentacion_mini_magi.md`.)*

---

## 7. Alcance y Delimitaciones

**Incluido:**
- 2 módulos diagnósticos: Episodio Depresivo Mayor y Trastorno de Ansiedad Generalizada (TAG), por ser los mejor documentados y comparables entre ambos papers base.
- Un guardarraíl de seguridad para lenguaje de riesgo suicida/autolesión (detección y **derivación**, no evaluación diagnóstica de riesgo suicida completa).
- Evaluación principal mediante pacientes virtuales simulados (VSP) generados por LLM.
- Validación por al menos un evaluador con formación clínica/psicológica (asesor de tesis o colaborador externo).

**Explícitamente fuera de alcance (para mantener la tesis viable):**
- Diagnóstico clínico real o uso con pacientes en producción.
- Cobertura completa del MINI (los +15 módulos diagnósticos).
- Validación con cientos de usuarios reales o estudios longitudinales (como sí hacen los papers base con 1,002 y 1,206+180 interacciones).
- Fine-tuning de modelos propios; se usará *prompting* estructurado sobre LLMs vía API.
- Despliegue clínico o integración con sistemas hospitalarios.

**Supuestos de planificación** (ajustar según el caso real del estudiante):
- Duración disponible: ~5–6 meses efectivos.
- Acceso a al menos un asesor o colaborador con formación en psicología/psiquiatría para la revisión de contenido clínico y de VSPs.
- Acceso a APIs de al menos 2 LLMs distintos (para poder probar configuraciones "mixed-base").
- No se asume, en la línea base, acceso aprobado a participantes humanos reales; se plantea como **extensión opcional** sujeta a aprobación ética institucional, dados los tiempos que esto usualmente requiere.

---

## 8. Marco Teórico

1. **Entrevista psiquiátrica estructurada:** MINI (Sheehan et al., 1998) y DSM-5-TR (criterios diagnósticos, calificadores temporales, criterios de exclusión).
2. **Terapia Dialéctica Conductual (DBT):** distinción "mente razonable" / "mente emocional" (Linehan, 1993) como base teórica de la separación de agentes.
3. **Razonamiento en cadena (Chain-of-Thought) y variantes clínicas:** PsyCoT como adaptación psicométrica del razonamiento paso a paso.
4. **Sistemas multi-agente basados en LLM:** orquestación, memoria compartida, espacios de acción discretos.
5. **Grafos de conocimiento estructurado vs. RAG textual:** por qué la estructura jerárquica (árbol de decisión / grafo de estados) supera a la recuperación de texto plano en dominios con reglas de exclusión y calificadores temporales.
6. **Evaluación de sistemas conversacionales clínicos:** métricas de precisión diagnóstica (F1, κ de Cohen), de calidad conversacional (relevancia, completitud, guía) y de experiencia humana (ayuda, empatía), más marcos de competencia médica (CanMEDS) citados por WiseMind.

---

## 9. Metodología (nivel macro)

Enfoque de **investigación de diseño (Design Science Research)** combinado con **evaluación experimental cuantitativa**:

1. **Fase de análisis:** revisión sistemática de MAGI, WiseMind y literatura relacionada (RAG, sistemas multi-agente, NLP clínico).
2. **Fase de diseño:** especificación de la arquitectura, el grafo de conocimiento y los *prompts* de cada agente.
3. **Fase de construcción:** implementación de software (agentes, orquestador, generador de VSP).
4. **Fase de experimentación:** comparación contra líneas base y estudios de ablación (ver documento de experimentación).
5. **Fase de evaluación humana:** validación experta (obligatoria) y piloto de usuario real (opcional).
6. **Fase de análisis y redacción:** interpretación estadística de resultados y discusión de limitaciones.

---

## 10. Consideraciones Éticas

Ambos papers base dedican secciones extensas a ética — Mini-MAGI debe heredar ese estándar, incluso a escala reducida:

- **Declaración explícita de no-diagnóstico:** el sistema se presenta en todo momento (interfaz, documentación, tesis) como prototipo de investigación, no como herramienta de diagnóstico clínico.
- **Protocolo de derivación ante riesgo:** cualquier señal de ideación suicida/autolesión debe activar un mensaje de derivación a líneas de ayuda vigentes en el país de implementación y detener el flujo diagnóstico normal (verificar y documentar el número de línea de crisis vigente con fuentes oficiales al momento de implementar, ya que estos datos cambian).
- **Aprobación institucional:** si se plantea evaluación con personas reales (incluso actores/voluntarios simulando VSPs), tramitar revisión del comité de ética de la universidad con antelación suficiente (los tiempos de aprobación no deben subestimarse; ambos papers reportan procesos formales de IRB).
- **Privacidad de datos:** anonimización de cualquier transcripción real; no se almacenan identificadores; consentimiento informado explícito si hay participantes humanos.
- **Transparencia de límites del modelo:** documentar explícitamente sesgos conocidos (el DSM-5 refleja una nosología occidental; los LLMs usados pueden tener sesgos de entrenamiento en inglés que afecten la calidad en español).
- **No sustitución de juicio clínico:** cualquier salida del sistema debe presentarse como apoyo a un profesional humano, nunca como conclusión autónoma.

---

## 11. Aportes Esperados

**Académicos:**
- Primera adaptación documentada (hasta donde revisan los dos papers base) de una arquitectura multi-agente tipo MAGI/WiseMind al español.
- Replicación independiente, en un contexto distinto, de dos hallazgos clave: (a) separar razonamiento y empatía mejora la experiencia sin sacrificar precisión; (b) el conocimiento estructurado supera al *prompting* libre o al RAG textual.
- Un corpus reproducible de pacientes virtuales simulados en español, con esquema documentado, reutilizable por trabajos futuros.

**Prácticos:**
- Una arquitectura de referencia (open-source, si se decide publicar el código) más liviana que MAGI/WiseMind, útil como punto de partida para futuras extensiones (más módulos DSM-5, más idiomas).
- Lineamientos de seguridad y evaluación adaptables a otros dominios sensibles.

---

## 12. Riesgos y Limitaciones (a declarar desde el inicio)

| Riesgo | Mitigación propuesta |
|---|---|
| Costo/tiempo de aprobación ética si se involucra a personas reales | Diseñar evaluación primaria 100% con VSP simulados; tramitar ética en paralelo solo si el cronograma lo permite |
| Escasez de datos clínicos reales en español para validar VSPs | Apoyarse en la versión española oficial del MINI y el DSM-5-TR en español como referencia de contenido |
| Dependencia de APIs comerciales de LLM (costo, disponibilidad, cambios de versión) | Fijar versiones de modelo por experimento; documentar fecha y parámetros de inferencia (temperatura, etc.) |
| Tamaño de muestra reducido en comparación con los papers base (n=1,002 y n=1,386) | Ser explícito en la tesis sobre esta limitación; usar pruebas estadísticas apropiadas para muestras pequeñas e intervalos de confianza |
| Un solo evaluador experto (falta de acuerdo inter-evaluador robusto) | Si es posible, sumar un segundo evaluador aunque sea para una submuestra, y reportar el nivel de acuerdo obtenido |
| Riesgo de sobre-prometer capacidades clínicas | Lenguaje cuidadoso en toda la tesis: "tamizaje asistido", "prototipo de investigación", nunca "diagnóstico automatizado" |

---

## 13. Cronograma Propuesto (macro, ajustable a calendario institucional)

| Mes | Fase | Entregable principal |
|---|---|---|
| 1 | Marco teórico y estado del arte | Capítulo 2 (revisión de literatura) + diseño de arquitectura |
| 2 | Construcción de la base de conocimiento y prompts | Grafo DSM-5/MINI en español (v1) + prompts de los 3 agentes |
| 3 | Implementación del sistema (orquestador, agentes, memoria, seguridad) | Prototipo funcional end-to-end (CLI o interfaz mínima) |
| 3–4 | Generación del corpus VSP + implementación de baselines | Corpus VSP v1 + baselines (directo, RAG, agente único) |
| 4–5 | Ejecución de experimentos y ablaciones | Resultados cuantitativos (Tier 1) + ablaciones |
| 5 | Evaluación experta (+ piloto real si aplica) | Resultados Tier 2/3 + pruebas adversariales de seguridad |
| 6 | Análisis estadístico, redacción y defensa | Tesis completa + presentación |

---

## 14. Estructura Propuesta de la Tesis

1. Introducción (problema, motivación, preguntas, objetivos)
2. Marco Teórico y Estado del Arte (MINI, DSM-5, DBT, sistemas multi-agente LLM, análisis crítico de MAGI y WiseMind)
3. Diseño del Sistema Mini-MAGI (arquitectura, grafo de conocimiento, agentes, seguridad)
4. Metodología Experimental (diseño de experimentos, VSP, métricas, protocolo ético)
5. Resultados (comparación contra líneas base, ablaciones, evaluación humana, seguridad)
6. Discusión (comparación con hallazgos de MAGI/WiseMind, implicaciones, limitaciones)
7. Conclusiones y Trabajo Futuro
Anexos: prompts completos, esquema del grafo de conocimiento, formularios de evaluación, protocolo de consentimiento (si aplica)

---

## 15. Criterios de Éxito de la Tesis

La tesis se considera exitosa si logra, como mínimo:

- [ ] Un prototipo funcional de Mini-MAGI operando en español de punta a punta sobre al menos 2 módulos diagnósticos.
- [ ] Evidencia cuantitativa (aunque sea con VSPs) de que la arquitectura multi-agente supera a al menos una línea base simple (directo o RAG) en precisión diagnóstica y/o cobertura de criterios.
- [ ] Al menos un estudio de ablación que aísle el efecto de la separación de agentes (razonamiento vs. empatía).
- [ ] Validación cualitativa/cuantitativa de al menos un experto clínico sobre una muestra de interacciones.
- [ ] Documentación explícita de protocolo de seguridad ante lenguaje de riesgo, con evidencia de pruebas adversariales.
- [ ] Discusión honesta de limitaciones frente a los papers base (escala, población, idioma).

---

## 16. Referencias Base (semilla de bibliografía)

- Bi, G., Chen, Z., Liu, Z., et al. (2025). *MAGI: Multi-Agent Guided Interview for Psychiatric Assessment*. Findings of ACL 2025, pp. 24898–24921.
- Wu, Y., Wan, G., Li, J., et al. (2026). *WiseMind: A Knowledge-Guided Multi-Agent Framework for Accurate and Empathetic Psychiatric Diagnosis*. npj Digital Medicine.
- Sheehan, D.V., Lecrubier, Y., et al. (1998). *The Mini-International Neuropsychiatric Interview (MINI)*. J Clin Psychiatry, 59(Suppl 20).
- American Psychiatric Association (2013/2022). *DSM-5 / DSM-5-TR: Manual Diagnóstico y Estadístico de los Trastornos Mentales* (edición en español, Editorial Médica Panamericana).
- Linehan, M.M. (1993). *Cognitive-Behavioral Treatment of Borderline Personality Disorder*.
- Park, J.S., O'Brien, J., Cai, C.J., et al. (2023). *Generative Agents: Interactive Simulacra of Human Behavior*. UIST '23.
- Tu, T., Palepu, A., Schaekermann, M., et al. (2024/2025). *Towards Conversational Diagnostic AI*. Nature.
- (Completar durante la fase de revisión de literatura con trabajos sobre RAG clínico, PLN en español para salud mental, y evaluación de chatbots de salud mental — Woebot, Wysa, EmoGPT, citados en WiseMind, como antecedentes de sistemas empáticos.)

---

*Documento complementario: ver `02_plan_experimentacion_mini_magi.md` para el diseño técnico detallado, arquitectura de agentes, esquema del grafo de conocimiento, plan de experimentos y cronograma de implementación semana a semana.*
