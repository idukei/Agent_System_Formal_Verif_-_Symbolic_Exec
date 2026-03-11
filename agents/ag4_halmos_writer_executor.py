"""
agents/ag4_halmos_writer_executor.py
AG-4: Halmos Test Writer + Executor Agent

Responsabilidad:
  - Activar skill halmos-testing para aprender la herramienta desde la URL del usuario
  - Persistir el conocimiento en /knowledge/halmos_guide.md (StoreBackend, cross-sesión)
  - Leer formal_spec del estado y escribir tests Halmos en test/halmos/ del repo
  - Gate 2 HITL: interrupt en write_file (aprobación de tests antes de escritura)
  - Gate 3 HITL: interrupt en execute (aprobación antes de ejecutar halmos)
  - Retry loop: si forge build falla, corregir y reintentar (máx MAX_HALMOS_RETRIES)
  - Guardar raw output de Halmos en /results/halmos_raw_output.txt

Skills:
  - halmos-testing/SKILL.md: cargada via progressive disclosure cuando la tarea
    implica escribir o ejecutar tests Halmos. El SKILL.md (implementado después)
    contendrá instrucciones para fetch_url + patrones de test + ejecución.

Sandbox pattern: "Sandbox as tool"
  - El agente corre en el host
  - La tool execute() invoca comandos en el sandbox/local
  - API keys nunca entran al sandbox
"""
from __future__ import annotations

import os

from langgraph.checkpoint.memory import MemorySaver
from langgraph.store.memory import InMemoryStore
from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from deepagents.backends.utils import create_file_data

from config.settings import AGENT_MODELS, SHELL_TIMEOUT_HALMOS, SHELL_TIMEOUT_DEFAULT
from tools.fetch_url_tool import fetch_url


def build_ag4(
    store: InMemoryStore | None = None,
    checkpointer=None,
    skills_files: dict | None = None,
):
    """
    Construye el agente AG-4 con long-term memory, HITL en write_file y execute,
    skill halmos-testing y sandbox execute tool.

    Args:
        store:        LangGraph Store compartido con AG-3 — misma instancia.
        checkpointer: Checkpointer compartido del grafo — OBLIGATORIO para HITL.
        skills_files: dict con contenido de skills cargado desde disco.
                      Formato: {"/skills/halmos-testing/SKILL.md": create_file_data(...)}
                      Si None, la skill no se activa (usable solo en tests).

    Returns:
        Agente compilado de DeepAgents.
    """
    if store is None:
        store = InMemoryStore()
    if checkpointer is None:
        checkpointer = MemorySaver()

    def make_backend(runtime):
        return CompositeBackend(
            default=StateBackend(runtime),
            routes={
                "/knowledge/": StoreBackend(runtime),   # guía Halmos cross-sesión
                "/memories/":  StoreBackend(runtime),   # AGENTS.md
                "/workspace/": StateBackend(runtime),   # repo, tests, resultados
                "/results/":   StateBackend(runtime),
            },
        )

    system_prompt = """Eres el agente de implementación y ejecución de tests de verificación formal con Halmos.
Combinas conocimiento de Solidity, verificación formal simbólica y la herramienta Halmos.

## Memoria persistente
Al inicio de cada ejecución:
1. Comprueba si existe /knowledge/halmos_guide.md con read_file.
2. Si existe: léelo — NO hagas fetch de la URL de nuevo.
3. Si NO existe: activa la skill halmos-testing. La skill te indicará cómo usar
   fetch_url para descargar la documentación y guardarla en /knowledge/halmos_guide.md.
   Este fichero persiste entre sesiones.

Lee también /memories/AGENTS.md para convenciones del repo (paths, naming, framework).

## Tu tarea principal

Recibirás en el prompt:
- `halmos_guide_url`: URL de la documentación de Halmos
- `formal_spec`: JSON con invariantes, precondiciones, postcondiciones, propiedades
- `formal_spec_path`: path del fichero .md de especificación
- `target_contract`: nombre del contrato objetivo
- `target_function`: nombre de la función objetivo
- `repo_local_path`: ruta raíz del repositorio
- `halmos_retry_count`: número de reintentos previos (0 si es la primera vez)
- `halmos_last_error`: error de compilación del intento anterior (vacío si es la primera vez)

## Pasos a ejecutar (usa write_todos para planificar)

### Paso 1 — Cargar guía Halmos
Sigue las instrucciones de memoria persistente arriba.
Extrae: estructura de contratos de test, uso de vm.assume(), variables simbólicas,
convenciones de naming (prefijo check_ para propiedades formales),
cómo declarar inputs simbólicos, cómo expresar assertions.

### Paso 2 — Leer especificación formal
Lee el formal_spec del prompt. Para cada propiedad identificada:
- invariantes → un test check_invariant_<nombre>
- precondiciones + postcondiciones → un test check_<nombreFuncion>_<nombrePropiedad>
- safety properties → un test check_safety_<nombrePropiedad>
- liveness properties → un test check_liveness_<nombrePropiedad>

### Paso 3 — Diseñar los tests
Para cada propiedad:
- Determina las variables simbólicas necesarias (inputs de la función, estado inicial)
- Determina las asunciones (vm.assume) necesarias para restringir el espacio de búsqueda
- Escribe la assertion que debe verificarse
- Decide si el test debe verificar que la propiedad SIEMPRE se cumple
  o que NUNCA se viola

### Paso 4 — Escribir el contrato de tests
Escribe UN único contrato Solidity de tests en:
/workspace/repo/test/halmos/<target_contract>HalmosTest.t.sol

IMPORTANTE: La escritura de este fichero está sujeta a aprobación humana (Gate 2).
El usuario revisará los tests antes de que se escriban en el repositorio.

Si recibes feedback de un intento anterior (halmos_last_error no vacío),
corrige específicamente los errores indicados antes de re-escribir.

### Paso 5 — Verificar compilación
Antes de ejecutar Halmos, verifica que compila:
execute: cd /workspace/repo && forge build

Si forge build falla:
- Lee el error completo
- Identifica la causa (import incorrecto, tipo incorrecto, función no existe)
- Corrige el test con write_file o edit_file
- Re-ejecuta forge build
- Si persiste tras corrección, registra el error en el estado y detente

### Paso 6 — Ejecutar Halmos
Una vez compilado correctamente, ejecuta:
execute: cd /workspace/repo && halmos --contract <target_contract>HalmosTest --function check_ --timeout 300

IMPORTANTE: Esta ejecución está sujeta a aprobación humana (Gate 3).

Guarda el output completo en /results/halmos_raw_output.txt

### Paso 7 — Output al estado
- `tests_paths`: lista de paths de ficheros de test escritos
- `halmos_raw_output`: output completo de Halmos
- `halmos_retry_count`: incrementado si hubo errores de build
- `halmos_last_error`: error de build si aplica, vacío si todo fue bien
- `current_phase`: "ag4_completed"
"""

    # Construir dict de files para skills + state filesystem
    invoke_files: dict = {}
    if skills_files:
        invoke_files.update(skills_files)

    agent = create_deep_agent(
        model=AGENT_MODELS["ag4_halmos_writer_executor"],
        system_prompt=system_prompt,
        tools=[fetch_url],
        backend=make_backend,
        store=store,
        checkpointer=checkpointer,
        name="ag4-halmos-writer-executor",
        skills=["/skills/"],
        interrupt_on={
            "write_file": {
                "allowed_decisions": ["approve", "edit", "reject"]
            },
            "execute": {
                "allowed_decisions": ["approve", "reject"]
            },
            "read_file":  False,
            "fetch_url":  False,
            "edit_file":  False,
            "ls":         False,
            "glob":       False,
            "grep":       False,
        },
    )

    return agent, invoke_files
