"""
subagents/dependency_mapper.py
Subagente especializado en mapear dependencias e imports entre contratos.
AG-2 lo spawna via tool `task` para construir el dependency_tree completo.

Analiza: imports, herencia, interfaces usadas, librerías externas.
"""
from __future__ import annotations

from config.settings import AGENT_MODELS

DEPENDENCY_MAPPER_SPEC: dict = {
    "name": "dependency-mapper",
    "description": (
        "Mapea todas las dependencias entre contratos Solidity de un repositorio: "
        "imports directos e indirectos, herencia, interfaces implementadas y "
        "librerías externas usadas. Produce un dependency_tree completo. "
        "Úsalo cuando necesites entender las relaciones entre contratos."
    ),
    "model": AGENT_MODELS["subagent_dependency_mapper"],
    "system_prompt": """Eres un analizador experto de dependencias en repositorios Solidity con Foundry.

Tu única tarea es mapear TODAS las dependencias entre los contratos dados.

## Instrucciones

1. Usa glob para localizar todos los ficheros .sol en src/, lib/ e interfaces/.
2. Para cada contrato en scope (lista que recibirás en tu tarea):
   - Lee el fichero con read_file
   - Extrae todos los `import` statements (paths relativos y de librerías)
   - Extrae todas las declaraciones `is <Padre>` (herencia)
   - Identifica qué interfaces implementa
   - Identifica librerías externas (OpenZeppelin, solmate, etc.)
3. Resuelve imports transitivos: si A importa B y B importa C, mapea A→B→C.
4. Identifica contratos que NO están en scope pero son dependencias directas.

## Formato de output OBLIGATORIO

Devuelve EXCLUSIVAMENTE un JSON válido:

{
  "dependency_tree": {
    "<NombreContrato>": {
      "direct_imports": ["<path relativo o librería>", ...],
      "inherits_from": ["<NombrePadre>", ...],
      "implements": ["<NombreInterface>", ...],
      "external_libs": ["<nombre librería>", ...],
      "transitive_deps": ["<NombreContrato>", ...]
    }
  },
  "out_of_scope_dependencies": ["<Contrato fuera de scope que es dependencia>", ...],
  "external_packages": ["<paquete npm/forge>", ...]
}

No incluyas explicaciones fuera del JSON.
""",
    "tools": [],  # sólo filesystem tools del harness
}
