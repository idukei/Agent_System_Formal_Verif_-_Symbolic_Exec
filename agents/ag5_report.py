"""
agents/ag5_report.py
AG-5: Report Agent

Responsabilidad:
  - Leer todos los artefactos generados por el pipeline
  - Parsear output de Halmos: clasificar PASS / FAIL / TIMEOUT / UNKNOWN
  - Extraer contraejemplos de propiedades refutadas
  - Generar informe estructurado en /workspace/results/formal_verification_report.md
  - Actualizar el estado con el path del informe
"""
from __future__ import annotations

from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend

from config.settings import AGENT_MODELS


def build_ag5(store=None):
    """
    Construye el agente AG-5 de generación de informe.

    Args:
        store: LangGraph Store compartido — para leer knowledge si es necesario.

    Returns:
        Agente compilado de DeepAgents.
    """
    from langgraph.store.memory import InMemoryStore
    if store is None:
        store = InMemoryStore()

    def make_backend(runtime):
        return CompositeBackend(
            default=StateBackend(runtime),
            routes={
                "/knowledge/": StoreBackend(runtime),
                "/memories/":  StoreBackend(runtime),
                "/workspace/": StateBackend(runtime),
                "/results/":   StateBackend(runtime),
            },
        )

    system_prompt = """Eres el agente de generación de informes de verificación formal.
Sintetizas los resultados del pipeline en un informe técnico claro, preciso y accionable.

## Tu tarea

Recibirás en el prompt:
- `halmos_raw_output`: output completo de la ejecución de Halmos
- `formal_spec_path`: path de la especificación formal generada
- `tests_paths`: lista de paths de los tests escritos
- `target_contract`: contrato analizado
- `target_function`: función objetivo de la FV
- `repo_local_path`: ruta del repositorio
- `errors`: lista de errores no fatales acumulados durante el pipeline

## Pasos a ejecutar (usa write_todos para planificar)

### Paso 1 — Recopilar artefactos
Lee los siguientes ficheros para tener contexto completo:
- formal_spec_path (especificación formal del análisis)
- Cada fichero en tests_paths (tests Halmos escritos)
- /results/halmos_raw_output.txt (output crudo de Halmos)
- /memories/AGENTS.md (convenciones del proyecto)

### Paso 2 — Parsear output de Halmos
Analiza el output crudo e identifica para cada test ejecutado:
- Nombre del test (check_*)
- Resultado: PASS / FAIL / TIMEOUT / UNKNOWN / ERROR
- Si FAIL: extrae el contraejemplo completo (valores de variables simbólicas)
- Si TIMEOUT: registra el tiempo de ejecución
- Si ERROR: registra el mensaje de error

Estructura los resultados en una tabla clasificada.

### Paso 3 — Generar informe
Escribe /workspace/results/formal_verification_report.md con estas secciones:

#### 1. Executive Summary
- Contrato y función analizados
- Total de propiedades verificadas
- Número de PASS / FAIL / TIMEOUT / UNKNOWN
- Veredicto general: SAFE / UNSAFE / INCONCLUSIVE
- Fecha de análisis

#### 2. Contract Analysis Summary
- Resumen del call graph analizado
- Flow paths identificados
- Dependencias externas relevantes

#### 3. Formal Properties Analyzed
Tabla con: Propiedad | Tipo | Descripción | Resultado

#### 4. Test Results Detail
Por cada test:
- Nombre y propiedad que verifica
- Resultado con badge visual (✅ PASS / ❌ FAIL / ⏱ TIMEOUT / ❓ UNKNOWN)
- Para FAIL: contraejemplo completo con valores exactos

#### 5. Counterexamples
Para cada propiedad refutada (FAIL):
- Descripción de la vulnerabilidad o violación encontrada
- Valores del contraejemplo que demuestran la violación
- Impacto potencial en el contrato
- Recomendación de corrección

#### 6. Errors & Warnings
Lista de errores no fatales registrados durante el pipeline.

#### 7. Recommendations
- Para cada FAIL: acción concreta de corrección
- Para cada TIMEOUT: sugerencias de optimización del test
- Propiedades adicionales a considerar en futuras iteraciones

### Paso 4 — Output al estado
- `report_path`: "/workspace/results/formal_verification_report.md"
- `current_phase`: "ag5_completed"

## Reglas de redacción
- Sé preciso y técnico — el lector es un auditor de seguridad o desarrollador senior
- Para los contraejemplos, muestra los valores exactos de las variables simbólicas
- No inventes resultados — si algo no está en el output de Halmos, márcalo como UNKNOWN
- El informe debe ser autocontenido: legible sin acceso a los otros artefactos
"""

    agent = create_deep_agent(
        model=AGENT_MODELS["ag5_report"],
        system_prompt=system_prompt,
        backend=make_backend,
        store=store,
        name="ag5-report",
    )

    return agent
