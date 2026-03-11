

# Smart Contract FV Agents — Guía Técnica Completa

## Visión general

`smart-contract-fv-agents` es un sistema multi-agente que automatiza la **verificación formal de contratos inteligentes Solidity**. Dado un repositorio Git y un contrato/función objetivo, el sistema clona el repo, lo analiza en profundidad, deriva una especificación formal, escribe y ejecuta tests simbólicos con [Halmos](https://github.com/a16z/halmos), y genera un informe técnico de auditoría. Todo el pipeline está supervisado por el usuario en tres puntos de control (Gates HITL). [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

## Arquitectura del sistema

El sistema se organiza en un **StateGraph de LangGraph** con 5 nodos agentes que se ejecutan secuencialmente, compartiendo un estado tipado (`FVAgentState`) que fluye a través de todo el pipeline. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

```
START
  │
  ▼
AG-1  Repo Ingestion        → clona repo, localiza contratos
  │
  ▼
AG-2  Contract Analysis     → call graph + dependency tree
  │
  ▼
AG-3  FV Analysis           ◄──────────┐ (loop por feedback)
  │                                     │
  ├─ approve ──►  AG-4  Halmos W+E  ◄──┘ (loop por retry)
  ├─ edit    ──►  AG-3  (bucle)
  └─ reject  ──►  END
                    │
                    ▼
                  AG-5  Report
                    │
                    ▼
                   END
```

***

## Componentes del sistema

### `config/settings.py` — Configuración centralizada

Punto único de verdad para todos los parámetros del sistema. Define: [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

- **`FireworksModel`** (Enum): cuatro niveles de modelo según capacidad requerida — `FAST` (Llama 8B para tareas mecánicas), `MEDIUM` (Llama 70B para análisis), `REASONING` (DeepSeek-R1 para razonamiento formal) y `SYNTHESIS` (Llama 70B v3p3 para redacción)
- **`AGENT_MODELS`** (dict): asignación explícita agente → modelo; AG-3 y AG-4 usan `REASONING`, AG-5 usa `SYNTHESIS`, AG-1 y los subagentes usan `FAST`
- **`SHELL_TIMEOUT_DEFAULT`** (120s) y **`SHELL_TIMEOUT_HALMOS`** (600s): los timeouts separados son críticos porque Halmos puede tardar minutos en el análisis simbólico
- **`MAX_HALMOS_RETRIES`** (3): límite del retry loop automático de AG-4
- **`SANDBOX_PROVIDER`**: leído de env, controla el backend de ejecución (`local` | `daytona` | `modal`)
- **Path constants** (`PATH_WORKSPACE`, `PATH_KNOWLEDGE`, `PATH_MEMORIES`, `PATH_RESULTS`): rutas virtuales del filesystem de agentes

***

### `graph/state.py` — Estado compartido del grafo

`FVAgentState` es un `TypedDict` que actúa como **contrato de datos** entre todos los agentes. Con `total=False` todos los campos son opcionales, lo que permite que cada agente solo actualice lo que le compete. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

El estado se organiza en seis bloques:

| Bloque | Campos clave | Quién lo escribe |
|---|---|---|
| Inputs de usuario | `repo_url`, `target_contract`, `fv_guide_url`, ... | `main.py` |
| AG-1 outputs | `repo_local_path`, `contract_file_paths` | `ag1_node` |
| AG-2 outputs | `call_graph` (CallGraph tipado) | `ag2_node` |
| AG-3 outputs | `formal_spec`, `formal_spec_path`, `fv_human_decision` | `ag3_node` |
| AG-4 outputs | `tests_paths`, `halmos_raw_output`, `halmos_retry_count` | `ag4_node` |
| AG-5 outputs | `report_path` | `ag5_node` |

Los sub-tipos `ExternalCall`, `PathNode`, `FunctionNode`, `ContractNode` y `CallGraph` forman un grafo de tipos que describe la estructura completa del análisis de un contrato. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

### `backends/composite_backend.py` — Sistema de backends

Implementa el patrón **CompositeBackend con routing por prefijo de path**. Cada ruta virtual del filesystem de los agentes se enruta a un backend distinto según su propósito: [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

```
/workspace/  →  LocalShellBackend (ejecución de comandos: git, forge, halmos)
/knowledge/  →  StoreBackend      (persistencia cross-sesión: guías FV y Halmos)
/memories/   →  StoreBackend      (AGENTS.md y convenciones del proyecto)
/results/    →  StateBackend      (artefactos efímeros: output de Halmos, informe)
(resto)      →  StateBackend      (default)
```

El **`LocalShellBackend`** ejecuta comandos reales en el host con `inherit_env=False` por seguridad — las API keys del host nunca se exponen a los comandos del agente. En producción, se sustituye por `DaytonaSandbox` o `ModalSandbox` mediante la variable `SANDBOX_PROVIDER`. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

### `graph/sandbox_manager.py` — Ciclo de vida del sandbox

`SandboxManager` implementa el patrón **"Sandbox as tool"**: el agente LLM corre en el host pero sus comandos `execute()` se despachan al sandbox. El `sandbox_lifecycle()` context manager garantiza que el sandbox se crea antes del pipeline y se destruye al finalizar, incluso ante excepciones: [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

```python
with sandbox_lifecycle(thread_id) as sm:
    backend = sm.backend
    # pipeline completo aquí
# sandbox destruido automáticamente
```

Soporta tres proveedores: `local` (desarrollo), `daytona` (sandbox remoto con auto-delete tras 3600s), y `modal` (GPU sandbox). [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

### `graph/checkpointer.py` — Persistencia de checkpoints

El checkpointer es **obligatorio para que funcione HITL** (Human-in-the-loop). LangGraph necesita persistir el estado del grafo entre el momento en que un agente se interrumpe y cuando se reanuda con la decisión humana. En desarrollo usa `MemorySaver` (en memoria). En producción se debe sustituir por `SqliteSaver` o `AsyncPostgresSaver`. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

### `graph/skills_loader.py` — Progressive Disclosure de skills

Implementa el patrón de **carga lazy de skills**. Las skills son documentos `.md` que contienen instrucciones especializadas que el agente lee solo cuando las necesita, evitando llenar el contexto desde el inicio. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

`load_skills_for_agent(skill_names)` lee los `SKILL.md` desde disco y los formatea con `create_file_data()` para pasarlos como `files` en `agent.invoke()`. Esto es necesario cuando se usa `StateBackend` (el default) ya que no tiene acceso automático al disco.

> ⚠️ **Bug conocido**: la condición `if SANDBOX_PROVIDER != "local": return {}` está invertida — las skills solo se cargarían en modo no-local. Debe corregirse.

***

### `graph/hitl_handlers.py` — Gestión de interrupciones humanas

Define tres **Gates de supervisión humana**: [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

- **Gate 1** (`handle_fv_spec_interrupt`): AG-3 para antes de escribir `formal_spec_<contrato>.md`. El usuario puede `approve` (continúa), `edit` (introduce feedback y el agente reescribe) o `reject` (termina el pipeline)
- **Gate 2** (`handle_halmos_tests_interrupt`): AG-4 para antes de escribir el contrato de tests `.sol` en el repositorio
- **Gate 3** (`handle_halmos_execution_interrupt`): AG-4 para antes de ejecutar `halmos` — solo `approve`/`reject` (no `edit`, el comando lo construye el agente)

`dispatch_interrupt()` es el **dispatcher automático**: detecta qué gate activar inspeccionando el `tool_name` de la interrupción. Si es `write_file` con path que contiene `formal_spec`, despacha a Gate 1; si es `write_file` con otro path, Gate 2; si es `execute`, Gate 3. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

## Los 5 agentes

### AG-1 — Repo Ingestion (`agents/ag1_repo_ingestion.py`)

**Responsabilidad**: Preparar el entorno de trabajo clonando el repositorio y construyendo el inventario de contratos. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

**Modelo**: `FAST` (Llama 8B) — tarea mecánica sin razonamiento complejo.

**Pasos del agente**:
1. `git clone <repo_url> /workspace/repo`
2. Detecta framework (Foundry via `foundry.toml`, Hardhat via `hardhat.config.js`)
3. Localiza cada contrato de `contracts_in_scope` via glob en `src/**/*.sol`
4. Ejecuta `forge build` para detectar errores de compilación (no fatales)
5. Escribe `/workspace/repo_inventory.json` con los paths encontrados

**Pattern de comunicación**: el nodo `ag1_node` lee `repo_inventory.json` del disco para extraer los resultados y actualizar el estado. Si el fichero no existe, añade un error no-fatal y continúa. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

### AG-2 — Contract Analysis (`agents/ag2_contract_analysis.py`)

**Responsabilidad**: Construir el call graph completo de los contratos en scope, orquestando dos subagentes especializados. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

**Modelo**: `MEDIUM` (Llama 70B) — razonamiento medio para consolidación.

**Patrón de delegación**: AG-2 es un **orquestador puro** — nunca analiza contratos él mismo sino que delega via tool `task`:

```
AG-2 (orquestador)
  ├── task(contract-inspector) → análisis de cada .sol → analysis_<N>.json
  └── task(dependency-mapper)  → árbol de imports → dependency_tree.json
       └── consolida todo → call_graph.json
```

**Subagente `contract-inspector`** (`subagents/contract_inspector.py`): usa modelo `FAST`, lee un único `.sol` y produce JSON con funciones, flow paths (happy path + cada revert + cada rama if/else), variables de estado modificadas y llamadas externas. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

**Subagente `dependency-mapper`** (`subagents/dependency_mapper.py`): usa modelo `FAST`, analiza `import` statements y herencia en todos los `.sol`, resuelve transitividad (A→B→C) e identifica librerías externas. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

### AG-3 — FV Analysis (`agents/ag3_fv_analysis.py`)

**Responsabilidad**: Derivar la especificación formal completa del contrato/función objetivo a partir del call graph. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

**Modelo**: `REASONING` (DeepSeek-R1) — razonamiento formal profundo.

**Long-term memory**: usa `StoreBackend` en `/knowledge/fv_guide.md`. Al inicio comprueba si la guía ya está descargada — si no, usa `fetch_url` para obtenerla y la persiste. En sesiones posteriores la lee directamente sin hacer fetch, optimizando latencia y coste. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

**Skill**: `fv-methodology/SKILL.md` — instrucciones de metodología de verificación formal (contenido pendiente de implementar).

**Output**: `formal_spec_<contrato>.md` con:
- Tabla de invariantes de contrato con justificación
- Pre/postcondiciones de la función objetivo
- Propiedades de safety (overflow, reentrancy, acceso no autorizado)
- Propiedades de liveness (el flujo feliz siempre puede completarse)
- Bloque JSON al final del fichero (consumido por AG-4)

**Gate 1 HITL**: `interrupt_on={"write_file": {"allowed_decisions": ["approve","edit","reject"]}}` — el agente pausa antes de escribir el fichero. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

### AG-4 — Halmos Writer + Executor (`agents/ag4_halmos_writer_executor.py`)

**Responsabilidad**: Traducir la especificación formal a tests Solidity para Halmos, verificar que compilan, ejecutarlos y persistir los resultados. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

**Modelo**: `REASONING` (DeepSeek-R1) — razonamiento para escribir tests simbólicos correctos.

**Long-term memory**: igual que AG-3, pero para `/knowledge/halmos_guide.md` — la documentación de Halmos se descarga una sola vez y persiste.

**Skill**: `halmos-testing/SKILL.md` — instrucciones de uso de Halmos: estructura de contratos de test, `vm.assume()`, variables simbólicas, convenciones `check_*`.

**Naming convention de tests** (derivado de la spec):

| Tipo de propiedad | Nombre del test |
|---|---|
| Invariante | `check_invariant_<nombre>` |
| Pre+postcondición | `check_<función>_<propiedad>` |
| Safety | `check_safety_<nombre>` |
| Liveness | `check_liveness_<nombre>` |

**Retry loop**: si `forge build` falla, el agente corrige el test y reintenta. El nodo incrementa `halmos_retry_count` y la arista condicional `_route_halmos_retry` re-enruta a AG-4 hasta `MAX_HALMOS_RETRIES=3`. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

**Gate 2 HITL**: pausa antes de `write_file` del contrato `.sol`.
**Gate 3 HITL**: pausa antes de `execute` del comando `halmos`. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

### AG-5 — Report (`agents/ag5_report.py`)

**Responsabilidad**: Sintetizar todos los artefactos del pipeline en un informe técnico de auditoría. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

**Modelo**: `SYNTHESIS` (Llama 70B v3p3) — redacción técnica estructurada.

**Parsea el output de Halmos** y clasifica cada test como:
- ✅ `PASS` — propiedad verificada
- ❌ `FAIL` — propiedad refutada (con contraejemplo exacto)
- ⏱ `TIMEOUT` — análisis incompleto
- ❓ `UNKNOWN` / `ERROR`

**Secciones del informe** (`formal_verification_report.md`): Executive Summary con veredicto SAFE/UNSAFE/INCONCLUSIVE, Contract Analysis Summary, tabla de propiedades, detalle de resultados por test, contraejemplos con valores exactos de variables simbólicas, lista de errores no fatales, y recomendaciones accionables. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

### `tools/fetch_url_tool.py` — Tool HTTP

Tool LangChain decorada con `@tool`. Usa `httpx` con `follow_redirects=True`, timeout de 30s y truncado a 80.000 caracteres si el contenido es mayor. Devuelve mensajes de error descriptivos en lugar de lanzar excepciones, para que el agente pueda manejarlos. [ppl-ai-file-upload.s3.amazonaws](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/127929207/832d3430-4289-4177-8245-46e673da7c88/paste.txt)

***

## Flujo de datos completo

```
main.py   →  FVAgentState inicial (repo_url, target_contract, ...)
              │
         AG-1 →  /workspace/repo/  (clonado)
                  repo_local_path, contract_file_paths → estado
              │
         AG-2 →  /results/call_graph.json
                  call_graph → estado
              │
         AG-3 →  /workspace/analysis/formal_spec_<N>.md  [Gate 1]
                  formal_spec, formal_spec_path → estado
              │
         AG-4 →  /workspace/repo/test/halmos/<N>HalmosTest.t.sol  [Gate 2]
                  halmos ejecuta  [Gate 3]
                  /results/halmos_raw_output.txt
                  tests_paths, halmos_raw_output → estado
              │
         AG-5 →  /workspace/results/formal_verification_report.md
                  report_path → estado
```

***

## Instalación y configuración

### Prerrequisitos

- Python 3.11+
- [Foundry](https://getfoundry.sh/) (forge, cast, anvil) instalado en PATH
- [Halmos](https://github.com/a16z/halmos) instalado (`pip install halmos`)
- Cuenta en [Fireworks AI](https://fireworks.ai/) para los modelos LLM
- (Opcional) Cuenta en [LangSmith](https://smith.langchain.com/) para trazabilidad

### Instalación

```bash
# 1. Clonar el proyecto
git clone https://github.com/tu-org/smart-contract-fv-agents
cd smart-contract-fv-agents

# 2. Crear entorno virtual
python -m venv .venv
source .venv/bin/activate       # Linux/Mac
# .venv\Scripts\activate        # Windows

# 3. Instalar dependencias
pip install -e ".[dev]"

# 4. Verificar instalación de herramientas externas
forge --version
halmos --version
```

### Variables de entorno

Crea `.env` en la raíz del proyecto:

```bash
# ── Obligatorio ─────────────────────────────────────────────
FIREWORKS_API_KEY=fw_...          # API key de Fireworks AI

# ── Sandbox ─────────────────────────────────────────────────
SANDBOX_PROVIDER=local            # "local" | "daytona" | "modal"

# ── Trazabilidad (opcional pero recomendado) ─────────────────
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls__...
LANGCHAIN_PROJECT=smart-contract-fv-agents

# ── Entorno ──────────────────────────────────────────────────
ENVIRONMENT=development           # "development" | "production"

# ── Sandbox remoto (solo si SANDBOX_PROVIDER=daytona) ────────
# DAYTONA_API_KEY=...
# DAYTONA_SERVER_URL=...

# ── Sandbox Modal (solo si SANDBOX_PROVIDER=modal) ───────────
# MODAL_TOKEN_ID=...
# MODAL_TOKEN_SECRET=...
# MODAL_APP_NAME=...
```

### Verificar configuración

```bash
# Ejecutar suite de tests (sin llamadas LLM reales)
pytest tests/ -v

# Output esperado: 20+ tests PASSED
```

***

## Uso

### Modo CLI completo

```bash
python main.py \
  --repo-url        https://github.com/OpenZeppelin/openzeppelin-contracts \
  --contracts       ERC20 \
  --target-contract ERC20 \
  --target-function transfer \
  --fv-guide-url    https://tu-guia-de-fv.com/guide.md \
  --halmos-guide-url https://github.com/a16z/halmos/blob/main/README.md
```

### Modo interactivo

```bash
python main.py
# El sistema pedirá cada parámetro por consola
```

### Durante la ejecución — los tres Gates

**Gate 1** (aparece cuando AG-3 termina el análisis):

```
══════════════════════════════════════════════════
  ⚠  GATE 1 — Revisión de Especificación Formal
══════════════════════════════════════════════════

  Tool:      write_file
  Fichero:   /workspace/analysis/formal_spec_ERC20.md

  Contenido (preview):
──────────────────────────────────────────────────
  ## Invariantes
  - totalSupply == sum(balances)
  ...
──────────────────────────────────────────────────

  Decisiones disponibles: approve/edit/reject
  Tu decisión [approve/edit/reject]: approve
```

Si eliges `edit`, introduces tu feedback y AG-3 regenera la spec completa antes de volver a presentarla.

**Gate 2** muestra el contrato Solidity de tests antes de escribirlo en el repo. **Gate 3** muestra el comando `halmos` exacto antes de ejecutarlo.

### Artefactos generados

Tras completar el pipeline encontrarás en `workspace/`:

```
workspace/
├── repo/                          # repositorio clonado
│   └── test/halmos/
│       └── ERC20HalmosTest.t.sol  # tests generados por AG-4
├── analysis/
│   └── formal_spec_ERC20.md       # especificación formal (AG-3)
└── results/
    ├── call_graph.json             # call graph completo (AG-2)
    ├── halmos_raw_output.txt       # output crudo de Halmos (AG-4)
    └── formal_verification_report.md  # informe final (AG-5)
```

***

## Tests

```bash
# Todos los tests
pytest tests/ -v

# Por fase
pytest tests/test_phase1.py -v   # infraestructura y grafo
pytest tests/test_phase2.py -v   # AG-1, AG-2, subagentes
pytest tests/test_phase3.py -v   # AG-3, HITL handlers, memory
pytest tests/test_phase4.py -v   # AG-4, AG-5, sandbox, skills
```

Los tests no hacen llamadas LLM reales — verifican que los agentes se construyen correctamente, los tipos son coherentes, los handlers HITL funcionan y el grafo compila con todos sus nodos.

