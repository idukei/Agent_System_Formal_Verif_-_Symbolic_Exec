"""
config/settings.py
Configuración centralizada: modelos, backends, timeouts y threading.
"""
from __future__ import annotations

import os
from enum import Enum
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ─── Proyecto ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.parent
WORKSPACE_DIR = PROJECT_ROOT / "workspace"       # directorio local de trabajo
WORKSPACE_DIR.mkdir(exist_ok=True)

# ─── Modelos Fireworks por agente ────────────────────────────────────────────
# Criterio de selección:
#   - Tareas mecánicas (listar ficheros, inventario)  → modelo pequeño / rápido
#   - Razonamiento medio (call graph, consolidación)   → modelo intermedio
#   - Razonamiento formal profundo (FV, tests Halmos)  → modelo más capaz
#   - Síntesis / redacción de informe                  → modelo intermedio

class FireworksModel(str, Enum):
    # Tarea mecánica / subagentes atómicos
    FAST = "accounts/fireworks/models/llama-v3p1-8b-instruct"
    # Razonamiento medio
    MEDIUM = "accounts/fireworks/models/llama-v3p1-70b-instruct"
    # Razonamiento formal profundo (FV + Halmos)
    REASONING = "accounts/fireworks/models/deepseek-r1"
    # Síntesis y redacción estructurada
    SYNTHESIS = "accounts/fireworks/models/llama-v3p3-70b-instruct"


# Asignación agente → modelo
AGENT_MODELS: dict[str, str] = {
    "ag1_repo_ingestion":          FireworksModel.FAST,
    "ag2_contract_analysis":       FireworksModel.MEDIUM,
    "subagent_contract_inspector": FireworksModel.FAST,
    "subagent_dependency_mapper":  FireworksModel.FAST,
    "ag3_fv_analysis":             FireworksModel.REASONING,
    "ag4_halmos_writer_executor":  FireworksModel.REASONING,
    "ag5_report":                  FireworksModel.SYNTHESIS,
}

# ─── Timeouts y límites ──────────────────────────────────────────────────────
SHELL_TIMEOUT_DEFAULT: int = 120          # segundos — comandos git, forge build
SHELL_TIMEOUT_HALMOS: int  = 600          # segundos — ejecución Halmos (lenta)
MAX_OUTPUT_BYTES: int       = 200_000     # límite stdout/stderr capturado
MAX_HALMOS_RETRIES: int     = 3           # reintentos automáticos por error de build

# ─── Backend paths ───────────────────────────────────────────────────────────
# Rutas virtuales que CompositeBackend enruta a distintos backends
PATH_WORKSPACE  = "/workspace/"   # → SandboxBackend / LocalShellBackend
PATH_KNOWLEDGE  = "/knowledge/"   # → StoreBackend (cross-sesión)
PATH_MEMORIES   = "/memories/"    # → StoreBackend (AGENTS.md)
PATH_RESULTS    = "/results/"     # → StateBackend (efímero)

# ─── LangGraph threading ─────────────────────────────────────────────────────
DEFAULT_THREAD_ID = "fv-session-001"

# ─── Proveedor sandbox ───────────────────────────────────────────────────────
# Opciones: "local" | "daytona" | "modal"
# "local" usa LocalShellBackend — sólo para desarrollo en entornos confiables
SANDBOX_PROVIDER: str = os.getenv("SANDBOX_PROVIDER", "local")

# ─── LangSmith ───────────────────────────────────────────────────────────────
LANGCHAIN_PROJECT: str = os.getenv("LANGCHAIN_PROJECT", "smart-contract-fv-agents")
