"""
graph/state.py
Estado compartido del StateGraph. Viaja entre todos los agentes acumulando artefactos.
"""
from __future__ import annotations

from typing import Any, TypedDict


# ─── Sub-estructuras del call graph ──────────────────────────────────────────

class ExternalCall(TypedDict):
    target_contract: str
    function_name: str
    call_type: str          # "call" | "delegatecall" | "staticcall" | "interface"


class PathNode(TypedDict):
    path_id: str            # e.g. "happy_path", "revert_on_zero", ...
    conditions: list[str]   # condiciones Solidity de esa rama
    state_changes: list[str]
    reverts: list[str]
    external_calls: list[ExternalCall]


class FunctionNode(TypedDict):
    name: str
    visibility: str         # "public" | "external" | "internal" | "private"
    modifiers: list[str]
    parameters: list[str]
    returns: list[str]
    flow_paths: list[PathNode]
    calls: list[str]        # nombres de sub-funciones llamadas


class ContractNode(TypedDict):
    name: str
    path: str               # ruta absoluta en el repo
    inheritance: list[str]
    state_variables: list[str]
    events: list[str]
    functions: list[FunctionNode]


class CallGraph(TypedDict):
    contracts: list[ContractNode]
    dependency_tree: dict[str, list[str]]   # contrato → lista de imports


# ─── Especificación formal ────────────────────────────────────────────────────

class FormalSpec(TypedDict):
    target_contract: str
    target_function: str
    invariants: list[str]
    preconditions: list[str]
    postconditions: list[str]
    safety_properties: list[str]
    liveness_properties: list[str]


# ─── Estado principal del grafo ───────────────────────────────────────────────

class FVAgentState(TypedDict, total=False):
    # ── Inputs provistos por el usuario ──────────────────────────────────────
    repo_url: str                   # URL del repositorio de contratos
    contracts_in_scope: list[str]   # nombres de contratos a analizar
    target_contract: str            # contrato sobre el que hacer FV
    target_function: str            # función objetivo de la FV
    fv_guide_url: str               # URL de la guía de verificación formal
    halmos_guide_url: str           # URL de la documentación de Halmos

    # ── AG-1: Repo Ingestion ──────────────────────────────────────────────────
    repo_local_path: str            # ruta local/sandbox tras el clone
    contract_file_paths: list[str]  # rutas absolutas de los .sol en scope

    # ── AG-2: Contract Analysis ───────────────────────────────────────────────
    call_graph: CallGraph

    # ── AG-3: FV Analysis ────────────────────────────────────────────────────
    formal_spec_path: str           # path del formal_spec.md escrito
    formal_spec: FormalSpec
    fv_human_decision: str          # "approve" | "edit" | "reject"
    fv_human_feedback: str          # feedback libre del usuario (si edit)

    # ── AG-4: Halmos Writer + Executor ───────────────────────────────────────
    tests_paths: list[str]          # paths de los ficheros de test escritos
    tests_human_decision: str       # "approve" | "edit" | "reject"
    execution_human_decision: str   # "approve" | "reject"
    halmos_raw_output: str
    halmos_retry_count: int         # contador de reintentos por build error
    halmos_last_error: str          # último error de compilación capturado

    # ── AG-5: Report ──────────────────────────────────────────────────────────
    report_path: str                # path del informe final generado

    # ── Control de flujo ──────────────────────────────────────────────────────
    current_phase: str              # tracking de fase activa para debug
    errors: list[str]               # errores no fatales acumulados
