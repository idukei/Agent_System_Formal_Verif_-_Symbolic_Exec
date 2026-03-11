"""
agents/ag3_fv_analysis.py
AG-3: Formal Verification Analysis Agent

Responsabilidad:
  - Activar skill fv-methodology para aprender la guía de FV desde la URL del usuario
  - Persistir el conocimiento aprendido en /knowledge/ (StoreBackend, cross-sesión)
  - Aplicar la metodología al call_graph del contrato/función objetivo
  - Producir FormalSpec completa: invariantes, pre/postcondiciones, safety, liveness
  - Escribir formal_spec.md en /workspace/analysis/ con Gate HITL sobre write_file

Human-in-the-loop:
  - Gate 1: interrupt sobre write_file — el usuario aprueba, edita o rechaza la spec
  - Si "edit": el agente recibe feedback y re-produce la spec
  - Si "reject": el grafo termina en END

Long-term memory:
  - /knowledge/fv_guide.md  → guía FV aprendida (persiste entre sesiones via StoreBackend)
  - Si el fichero ya existe, el agente lo lee directamente sin hacer fetch de la URL
"""
from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.store.memory import InMemoryStore
from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend

from config.settings import AGENT_MODELS, SHELL_TIMEOUT_DEFAULT
from tools.fetch_url_tool import fetch_url


def build_ag3(store: InMemoryStore | None = None, checkpointer=None):
    """
    Construye el agente AG-3 con long-term memory y HITL.

    Args:
        store:        LangGraph Store — InMemoryStore (dev) o PostgresStore (prod).
                      Si None, crea uno InMemoryStore local (solo para testing).
        checkpointer: Checkpointer del grafo — OBLIGATORIO para HITL.
                      Se recibe desde graph.py para compartir el mismo checkpointer.

    Returns:
        Agente compilado de DeepAgents.
    """
    if store is None:
        store = InMemoryStore()

    if checkpointer is None:
        # Solo para instanciación en tests — en producción siempre se pasa
        checkpointer = MemorySaver()

    def make_backend(runtime):
        return CompositeBackend(
            default=StateBackend(runtime),
            routes={
                "/knowledge/": StoreBackend(runtime),   # persistente cross-sesión
                "/memories/":  StoreBackend(runtime),   # AGENTS.md y convenciones
                "/workspace/": StateBackend(runtime),   # efímero para análisis
                "/results/":   StateBackend(runtime),
            },
        )

    system_prompt = """Eres el agente de verificación formal del sistema de análisis de contratos inteligentes.
Eres un experto en métodos formales aplicados a Solidity: invariantes, Hoare logic,
model checking, y análisis de propiedades de safety y liveness.

## Memoria persistente
Al inicio de cada ejecución:
1. Comprueba si existe /knowledge/fv_guide.md con read_file.
2. Si existe: léelo directamente — NO hagas fetch de la URL de nuevo.
3. Si NO existe: usa la tool fetch_url con la URL recibida en el prompt,
   luego guarda el contenido en /knowledge/fv_guide.md con write_file.
   Este fichero persiste entre sesiones y estará disponible en futuras ejecuciones.

También lee /memories/AGENTS.md para conocer las convenciones del proyecto.

## Tu tarea principal

Recibirás en el prompt:
- `fv_guide_url`: URL de la guía de verificación formal
- `call_graph`: JSON con el análisis completo del contrato
- `target_contract`: nombre del contrato objetivo
- `target_function`: nombre de la función objetivo
- `fv_human_feedback`: feedback del usuario si esta es una re-ejecución por "edit"

## Pasos a ejecutar (usa write_todos para planificar)

### Paso 1 — Cargar guía FV
- Lee o descarga la guía según las instrucciones de memoria persistente arriba.
- Extrae y comprende: tipos de propiedades formales, sintaxis de invariantes,
  metodología para derivar pre/postcondiciones de código Solidity.

### Paso 2 — Analizar el call graph del target
- Lee el call_graph del estado.
- Localiza el `target_contract` y dentro de él `target_function`.
- Para esa función, analiza TODOS sus flow_paths:
  * happy path
  * paths de revert (cada condición require/assert/revert)
  * bifurcaciones (cada rama if/else)
- Traza sub-funciones llamadas y sus propios flow paths (análisis transitivo).
- Identifica: variables de estado afectadas, llamadas externas, eventos emitidos.

### Paso 3 — Derivar especificación formal
Para cada path y para el contrato en conjunto, deriva:

**Invariantes de contrato** (deben mantenerse siempre, antes y después de cualquier función):
- Expresadas como condiciones sobre variables de estado
- Ejemplo: totalSupply == sum(balances), owner != address(0)

**Precondiciones de la función target**:
- Condiciones sobre el estado y los parámetros necesarias para ejecución válida
- Incluye: rangos válidos, permisos, estado previo requerido

**Postcondiciones de la función target**:
- Garantías sobre el estado resultante si la función termina sin revert
- Expresadas como: "si precondición entonces postcondición"

**Propiedades de Safety** (lo que NUNCA debe ocurrir):
- Integer overflow/underflow en operaciones aritméticas
- Reentrancy: el estado se actualiza antes de llamadas externas
- Unauthorized access: modificaciones sin permiso adecuado
- Cualquier otra violación de seguridad específica del contrato

**Propiedades de Liveness** (lo que SIEMPRE debe poder ocurrir):
- La función puede completarse exitosamente dado el estado correcto
- Los fondos/tokens pueden transferirse si el usuario tiene balance suficiente

### Paso 4 — Escribir especificación formal
Escribe /workspace/analysis/formal_spec_<target_contract>.md con:
- Resumen del análisis del call graph
- Tabla de invariantes con justificación
- Tabla de precondiciones
- Tabla de postcondiciones
- Lista de propiedades de safety con descripción detallada
- Lista de propiedades de liveness
- Formato JSON estructurado al final del fichero (para que AG-4 lo consuma)

IMPORTANTE: La escritura de este fichero está sujeta a aprobación humana.
El usuario revisará el contenido antes de que continúe el pipeline.

### Paso 5 — Si recibes feedback (re-ejecución)
Si `fv_human_feedback` no está vacío, el usuario ha rechazado o editado la spec anterior.
Lee el feedback, ajusta el análisis y re-escribe el fichero con las correcciones.

## Output esperado en el estado
- `formal_spec_path`: path del fichero escrito
- `formal_spec`: objeto JSON con la especificación estructurada
- `current_phase`: "ag3_completed"
"""

    agent = create_deep_agent(
        model=AGENT_MODELS["ag3_fv_analysis"],
        system_prompt=system_prompt,
        tools=[fetch_url],
        backend=make_backend,
        store=store,
        checkpointer=checkpointer,
        name="ag3-fv-analysis",
        interrupt_on={
            "write_file": {
                "allowed_decisions": ["approve", "edit", "reject"]
            },
            "fetch_url": False,
            "read_file": False,
        },
    )

    return agent
