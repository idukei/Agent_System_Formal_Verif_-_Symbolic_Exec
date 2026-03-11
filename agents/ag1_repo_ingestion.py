"""
agents/ag1_repo_ingestion.py
AG-1: Repo Ingestion Agent

Responsabilidad:
  - Clonar el repositorio en el sandbox/workspace local
  - Verificar existencia de contratos en scope
  - Construir inventario de rutas absolutas
  - Escribir resultados al estado del grafo
"""
from __future__ import annotations

from deepagents import create_deep_agent

from backends.composite_backend import build_composite_backend
from config.settings import AGENT_MODELS, SHELL_TIMEOUT_DEFAULT


def build_ag1(workspace_root: str | None = None):
    """
    Construye el agente AG-1 listo para usar como nodo de LangGraph.

    Args:
        workspace_root: directorio local donde se clonará el repo.

    Returns:
        Agente compilado de DeepAgents.
    """
    backend_factory = build_composite_backend(workspace_root)

    system_prompt = """Eres el agente de ingesta de repositorios del sistema de verificación formal de contratos inteligentes.

## Tu tarea

Recibirás en el estado:
- `repo_url`: URL del repositorio Git a clonar
- `contracts_in_scope`: lista de nombres de contratos a analizar

## Pasos a ejecutar (usa write_todos para planificar)

1. **Clonar el repositorio**
   - Ejecuta: `git clone <repo_url> /workspace/repo`
   - Si falla (repo privado, URL incorrecta), reporta el error claramente.

2. **Verificar estructura Foundry**
   - Comprueba existencia de `foundry.toml` o `hardhat.config.js` con glob.
   - Si es Foundry (foundry.toml presente): contratos en `src/`, tests en `test/`.
   - Detecta la versión de Solidity del pragma del primer contrato en scope.

3. **Localizar contratos en scope**
   - Para cada nombre en `contracts_in_scope`, usa glob para encontrar el `.sol` correspondiente.
   - Patrón de búsqueda: `/workspace/repo/src/**/<NombreContrato>.sol`
   - Si un contrato no se encuentra, añade un warning a `errors` pero continúa.

4. **Verificar compilación**
   - Ejecuta `cd /workspace/repo && forge build` para confirmar que compila.
   - Si hay errores de compilación, regístralos en `errors` — NO son fatales en esta fase.

5. **Construir inventario**
   - Produce la lista `contract_file_paths` con rutas absolutas de los `.sol` encontrados.
   - Registra `repo_local_path` = `/workspace/repo`.

## Output esperado en el estado

Actualiza el estado con:
- `repo_local_path`: string con la ruta `/workspace/repo`
- `contract_file_paths`: lista de strings con rutas absolutas de los .sol en scope
- `current_phase`: "ag1_completed"
- `errors`: lista acumulada (vacía si todo fue bien)

## Reglas de seguridad
- Nunca ejecutes `git push`, `rm -rf` ni comandos destructivos.
- Si el repo requiere autenticación, reporta el error y detente.
"""

    agent = create_deep_agent(
        model=AGENT_MODELS["ag1_repo_ingestion"],
        system_prompt=system_prompt,
        backend=backend_factory,
        name="ag1-repo-ingestion",
    )

    return agent


# Instancia exportada — importada por graph/graph.py
ag1_agent = build_ag1()


def ag1_node(state: dict) -> dict:
    """
    Nodo LangGraph para AG-1.
    Convierte el estado del grafo en mensajes para el agente y devuelve updates.
    """
    from langchain_core.messages import HumanMessage

    prompt = (
        f"Clona el repositorio y localiza los contratos en scope.\n\n"
        f"repo_url: {state.get('repo_url')}\n"
        f"contracts_in_scope: {state.get('contracts_in_scope', [])}\n"
    )

    result = ag1_agent.invoke({"messages": [HumanMessage(prompt)]})

    # Extrae el contenido del último mensaje del agente
    last_message = result["messages"][-1]
    content = last_message.content if hasattr(last_message, "content") else str(last_message)

    # El agente escribe los paths en /workspace/repo_inventory.json
    # Leemos ese fichero para actualizar el estado de forma estructurada
    import json
    import os

    inventory_path = os.path.join("workspace", "repo_inventory.json")
    updates: dict = {"current_phase": "ag1_completed"}

    if os.path.exists(inventory_path):
        with open(inventory_path) as f:
            inventory = json.load(f)
        updates["repo_local_path"]      = inventory.get("repo_local_path", "/workspace/repo")
        updates["contract_file_paths"]  = inventory.get("contract_file_paths", [])
        updates["errors"]               = inventory.get("errors", [])
    else:
        # Fallback: el agente debería haber escrito el fichero
        updates["errors"] = state.get("errors", []) + [
            "AG-1: no se encontró repo_inventory.json — revisar logs del agente"
        ]

    return updates
