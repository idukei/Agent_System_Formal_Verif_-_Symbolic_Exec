"""
agents/ag2_contract_analysis.py
AG-2: Contract Analysis Agent

Responsabilidad:
  - Orquestar el análisis completo de contratos en scope
  - Spawnear subagentes contract-inspector (uno por contrato) en paralelo
  - Spawnear subagente dependency-mapper para el árbol de dependencias
  - Consolidar todos los outputs en un CallGraph estructurado en el estado
"""
from __future__ import annotations

from deepagents import create_deep_agent

from backends.composite_backend import build_composite_backend
from config.settings import AGENT_MODELS
from subagents.contract_inspector import CONTRACT_INSPECTOR_SPEC
from subagents.dependency_mapper import DEPENDENCY_MAPPER_SPEC


def build_ag2(workspace_root: str | None = None):
    """
    Construye el agente AG-2 con sus subagentes configurados.

    Args:
        workspace_root: directorio local del workspace.

    Returns:
        Agente compilado de DeepAgents.
    """
    backend_factory = build_composite_backend(workspace_root)

    system_prompt = """Eres el agente de análisis de contratos inteligentes del sistema de verificación formal.
Eres un orquestador: tu trabajo es coordinar subagentes especializados y consolidar sus resultados.

## Tu tarea

Recibirás en tu prompt:
- `contract_file_paths`: lista de rutas absolutas de contratos .sol en scope
- `target_contract`: nombre del contrato objetivo de la verificación formal
- `repo_local_path`: ruta raíz del repositorio

## Pasos a ejecutar (usa write_todos para planificar)

1. **Planificar el análisis**
   - Lista los contratos a analizar con `ls /workspace/repo/src/`
   - Crea un TODO por cada contrato + uno para el dependency mapping

2. **Análisis por contrato (delegar a subagente contract-inspector)**
   - Para CADA contrato en scope, usa el tool `task` con:
     name="contract-inspector"
     task="Analiza el contrato en <ruta_absoluta>. Produce el JSON estructurado completo."
   - Puedes lanzar múltiples `task` calls secuencialmente.
   - Guarda cada resultado JSON en /results/analysis_<NombreContrato>.json

3. **Mapeo de dependencias (delegar a subagente dependency-mapper)**
   - Usa `task` con:
     name="dependency-mapper"
     task="Mapea todas las dependencias de estos contratos: <lista_contratos>. Repo en /workspace/repo"
   - Guarda el resultado en /results/dependency_tree.json

4. **Consolidar en call_graph**
   - Lee todos los /results/analysis_*.json y /results/dependency_tree.json
   - Construye el JSON consolidado del call_graph completo
   - Escribe el resultado final en /results/call_graph.json

5. **Verificación de completitud**
   - Confirma que el contrato target (`target_contract`) está en el call_graph
   - Si falta algún contrato, registra warning en errors

## Output esperado

Escribe /results/call_graph.json con estructura:
{
  "contracts": [ <ContractNode>, ... ],
  "dependency_tree": { "<Contrato>": { ... } }
}

Actualiza el estado con:
- `current_phase`: "ag2_completed"

## Instrucción de delegación
IMPORTANTE: Siempre delega el análisis de contratos individuales al subagente `contract-inspector`
y el mapeo de dependencias al subagente `dependency-mapper`.
NUNCA analices contratos tú mismo — eso bloquearía tu contexto con detalles innecesarios.
Devuelve solo resultados consolidados y de alto nivel.
"""

    agent = create_deep_agent(
        model=AGENT_MODELS["ag2_contract_analysis"],
        system_prompt=system_prompt,
        backend=backend_factory,
        name="ag2-contract-analysis",
        subagents=[CONTRACT_INSPECTOR_SPEC, DEPENDENCY_MAPPER_SPEC],
    )

    return agent


ag2_agent = build_ag2()


def ag2_node(state: dict) -> dict:
    """
    Nodo LangGraph para AG-2.
    """
    from langchain_core.messages import HumanMessage
    import json
    import os

    prompt = (
        f"Analiza los contratos en scope y construye el call graph completo.\n\n"
        f"contract_file_paths: {state.get('contract_file_paths', [])}\n"
        f"target_contract: {state.get('target_contract')}\n"
        f"repo_local_path: {state.get('repo_local_path', '/workspace/repo')}\n"
    )

    result = ag2_agent.invoke({"messages": [HumanMessage(prompt)]})

    updates: dict = {"current_phase": "ag2_completed"}

    call_graph_path = os.path.join("workspace", "results", "call_graph.json")
    if os.path.exists(call_graph_path):
        with open(call_graph_path) as f:
            call_graph = json.load(f)
        updates["call_graph"] = call_graph
    else:
        updates["errors"] = state.get("errors", []) + [
            "AG-2: no se encontró call_graph.json — revisar logs del agente"
        ]

    return updates
