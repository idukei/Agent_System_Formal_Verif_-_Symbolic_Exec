"""
graph/graph.py
StateGraph principal del sistema — versión FINAL completa.
Todos los nodos implementados: AG-1, AG-2, AG-3, AG-4, AG-5.
"""
from __future__ import annotations

import json
import os
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.store.memory import InMemoryStore

from graph.checkpointer import get_checkpointer
from graph.skills_loader import load_skills_for_agent
from graph.state import FVAgentState

# ─── Nodos reales fases anteriores ────────────────────────────────────────────
from agents.ag1_repo_ingestion import ag1_node
from agents.ag2_contract_analysis import ag2_node

# ─── Store y checkpointer compartidos ────────────────────────────────────────
_store        = InMemoryStore()
_checkpointer = get_checkpointer()


# ─── AG-3 node ───────────────────────────────────────────────────────────────
def _build_ag3_node():
    from agents.ag3_fv_analysis import build_ag3
    agent = build_ag3(store=_store, checkpointer=_checkpointer)

    def ag3_node(state: FVAgentState) -> dict[str, Any]:
        from langchain_core.messages import HumanMessage

        feedback = state.get("fv_human_feedback", "")
        prompt = (
            f"Realiza el análisis de verificación formal.\n\n"
            f"fv_guide_url: {state.get('fv_guide_url')}\n"
            f"target_contract: {state.get('target_contract')}\n"
            f"target_function: {state.get('target_function')}\n"
            f"call_graph: {json.dumps(state.get('call_graph', {}))[:6000]}\n"
            + (f"fv_human_feedback: {feedback}\n" if feedback else "")
        )
        agent.invoke({"messages": [HumanMessage(prompt)]})

        updates: dict = {"current_phase": "ag3_completed"}
        analysis_dir = os.path.join("workspace", "analysis")
        if os.path.exists(analysis_dir):
            spec_files = sorted([
                f for f in os.listdir(analysis_dir)
                if f.startswith("formal_spec_") and f.endswith(".md")
            ])
            if spec_files:
                spec_path = os.path.join(analysis_dir, spec_files[-1])
                updates["formal_spec_path"] = spec_path
                with open(spec_path) as f:
                    raw = f.read()
                json_start = raw.rfind("```json")
                json_end   = raw.rfind("```", json_start + 1)
                if json_start != -1 and json_end != -1:
                    try:
                        updates["formal_spec"] = json.loads(raw[json_start + 7:json_end].strip())
                    except json.JSONDecodeError:
                        updates["errors"] = state.get("errors", []) + [
                            "AG-3: error parseando JSON de formal_spec.md"
                        ]
        return updates

    return ag3_node


# ─── AG-4 node ───────────────────────────────────────────────────────────────
def _build_ag4_node():
    from agents.ag4_halmos_writer_executor import build_ag4
    from deepagents.backends.utils import create_file_data

    skills_files = load_skills_for_agent(["halmos-testing"])
    agent, invoke_files = build_ag4(
        store=_store,
        checkpointer=_checkpointer,
        skills_files=skills_files,
    )

    def ag4_node(state: FVAgentState) -> dict[str, Any]:
        from langchain_core.messages import HumanMessage

        retry_count = state.get("halmos_retry_count", 0)
        last_error  = state.get("halmos_last_error", "")

        prompt = (
            f"Implementa y ejecuta los tests de verificación formal con Halmos.\n\n"
            f"halmos_guide_url: {state.get('halmos_guide_url')}\n"
            f"target_contract: {state.get('target_contract')}\n"
            f"target_function: {state.get('target_function')}\n"
            f"repo_local_path: {state.get('repo_local_path', '/workspace/repo')}\n"
            f"formal_spec_path: {state.get('formal_spec_path', '')}\n"
            f"formal_spec: {json.dumps(state.get('formal_spec', {}))[:4000]}\n"
            f"halmos_retry_count: {retry_count}\n"
            + (f"halmos_last_error: {last_error}\n" if last_error else "")
        )

        result = agent.invoke(
            {"messages": [HumanMessage(prompt)], "files": invoke_files}
        )

        updates: dict = {"current_phase": "ag4_completed"}

        # Leer tests escritos
        tests_dir = os.path.join("workspace", "repo", "test", "halmos")
        if os.path.exists(tests_dir):
            tests_paths = [
                os.path.join(tests_dir, f)
                for f in os.listdir(tests_dir)
                if f.endswith(".sol")
            ]
            updates["tests_paths"] = tests_paths

        # Leer raw output de Halmos
        raw_output_path = os.path.join("workspace", "results", "halmos_raw_output.txt")
        if os.path.exists(raw_output_path):
            with open(raw_output_path) as f:
                updates["halmos_raw_output"] = f.read()

        # Detectar error de build para retry loop
        last_msg = result["messages"][-1]
        content  = last_msg.content if hasattr(last_msg, "content") else str(last_msg)
        if "forge build" in content.lower() and ("error" in content.lower() or "failed" in content.lower()):
            updates["halmos_last_error"]  = content[:2000]
            updates["halmos_retry_count"] = retry_count + 1
        else:
            updates["halmos_last_error"]  = ""

        return updates

    return ag4_node


# ─── AG-5 node ───────────────────────────────────────────────────────────────
def _build_ag5_node():
    from agents.ag5_report import build_ag5
    agent = build_ag5(store=_store)

    def ag5_node(state: FVAgentState) -> dict[str, Any]:
        from langchain_core.messages import HumanMessage

        prompt = (
            f"Genera el informe final de verificación formal.\n\n"
            f"target_contract: {state.get('target_contract')}\n"
            f"target_function: {state.get('target_function')}\n"
            f"formal_spec_path: {state.get('formal_spec_path', '')}\n"
            f"tests_paths: {state.get('tests_paths', [])}\n"
            f"repo_local_path: {state.get('repo_local_path', '/workspace/repo')}\n"
            f"halmos_raw_output: {state.get('halmos_raw_output', '')[:8000]}\n"
            f"errors: {state.get('errors', [])}\n"
        )

        agent.invoke({"messages": [HumanMessage(prompt)]})

        updates: dict = {"current_phase": "ag5_completed"}
        report_path = os.path.join("workspace", "results", "formal_verification_report.md")
        if os.path.exists(report_path):
            updates["report_path"] = report_path

        return updates

    return ag5_node


# ─── Instanciar nodos ─────────────────────────────────────────────────────────
ag3_node = _build_ag3_node()
ag4_node = _build_ag4_node()
ag5_node = _build_ag5_node()


# ─── Aristas condicionales ────────────────────────────────────────────────────

def _route_fv_decision(state: FVAgentState) -> str:
    decision = state.get("fv_human_decision", "approve")
    if decision == "approve":
        return "ag4_halmos_writer_executor"
    elif decision == "edit":
        return "ag3_fv_analysis"
    return END


def _route_halmos_retry(state: FVAgentState) -> str:
    from config.settings import MAX_HALMOS_RETRIES
    retry_count = state.get("halmos_retry_count", 0)
    last_error  = state.get("halmos_last_error", "")
    if last_error and retry_count < MAX_HALMOS_RETRIES:
        return "ag4_halmos_writer_executor"
    return "ag5_report"


# ─── Construcción del grafo ───────────────────────────────────────────────────

def build_graph():
    builder = StateGraph(FVAgentState)

    builder.add_node("ag1_repo_ingestion",         ag1_node)
    builder.add_node("ag2_contract_analysis",      ag2_node)
    builder.add_node("ag3_fv_analysis",            ag3_node)
    builder.add_node("ag4_halmos_writer_executor", ag4_node)
    builder.add_node("ag5_report",                 ag5_node)

    builder.add_edge(START,                        "ag1_repo_ingestion")
    builder.add_edge("ag1_repo_ingestion",         "ag2_contract_analysis")
    builder.add_edge("ag2_contract_analysis",      "ag3_fv_analysis")

    builder.add_conditional_edges(
        "ag3_fv_analysis",
        _route_fv_decision,
        {
            "ag4_halmos_writer_executor": "ag4_halmos_writer_executor",
            "ag3_fv_analysis":            "ag3_fv_analysis",
            END:                          END,
        },
    )

    builder.add_conditional_edges(
        "ag4_halmos_writer_executor",
        _route_halmos_retry,
        {
            "ag4_halmos_writer_executor": "ag4_halmos_writer_executor",
            "ag5_report":                 "ag5_report",
        },
    )

    builder.add_edge("ag5_report", END)

    return builder.compile(checkpointer=_checkpointer, store=_store)


graph = build_graph()
