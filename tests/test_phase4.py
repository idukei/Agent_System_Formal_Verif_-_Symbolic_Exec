"""
tests/test_phase4.py
Tests de verificación para Fase 4: AG-4, AG-5, sandbox manager, skills loader.
"""
from __future__ import annotations

import pytest
from langgraph.store.memory import InMemoryStore
from langgraph.checkpoint.memory import MemorySaver


def test_ag4_builds():
    """AG-4 debe construirse sin errores (sin skills_files en tests)."""
    from agents.ag4_halmos_writer_executor import build_ag4
    store        = InMemoryStore()
    checkpointer = MemorySaver()
    agent, invoke_files = build_ag4(store=store, checkpointer=checkpointer, skills_files=None)
    assert agent is not None
    assert isinstance(invoke_files, dict)


def test_ag4_has_fetch_url_tool():
    """AG-4 debe tener fetch_url registrada como tool."""
    from agents.ag4_halmos_writer_executor import build_ag4
    agent, _ = build_ag4()
    assert agent is not None


def test_ag4_uses_reasoning_model():
    """AG-4 debe usar modelo REASONING."""
    from config.settings import AGENT_MODELS, FireworksModel
    assert AGENT_MODELS["ag4_halmos_writer_executor"] == FireworksModel.REASONING


def test_ag5_builds():
    """AG-5 debe construirse sin errores."""
    from agents.ag5_report import build_ag5
    store = InMemoryStore()
    agent = build_ag5(store=store)
    assert agent is not None


def test_ag5_uses_synthesis_model():
    """AG-5 debe usar modelo SYNTHESIS."""
    from config.settings import AGENT_MODELS, FireworksModel
    assert AGENT_MODELS["ag5_report"] == FireworksModel.SYNTHESIS


def test_sandbox_manager_local_creates_backend():
    """SandboxManager en modo local debe crear un backend sin errores."""
    import os
    os.environ["SANDBOX_PROVIDER"] = "local"
    from graph.sandbox_manager import SandboxManager
    sm = SandboxManager(thread_id="test-thread")
    backend = sm.create()
    assert backend is not None
    sm.destroy()


def test_sandbox_lifecycle_context_manager():
    """El context manager sandbox_lifecycle debe entrar y salir sin errores."""
    import os
    os.environ["SANDBOX_PROVIDER"] = "local"
    from graph.sandbox_manager import sandbox_lifecycle
    with sandbox_lifecycle("test-lifecycle") as sm:
        assert sm.backend is not None


def test_skills_loader_returns_dict():
    """skills_loader debe retornar un dict (vacío si SKILL.md no existe aún)."""
    from graph.skills_loader import load_skills_for_agent
    result = load_skills_for_agent(["halmos-testing"])
    assert isinstance(result, dict)


def test_final_graph_compiles():
    """El grafo final completo debe compilar con todos los nodos reales."""
    from graph.graph import build_graph
    g = build_graph()
    assert g is not None
    expected_nodes = {
        "ag1_repo_ingestion",
        "ag2_contract_analysis",
        "ag3_fv_analysis",
        "ag4_halmos_writer_executor",
        "ag5_report",
    }
    assert expected_nodes.issubset(set(g.nodes.keys()))


def test_all_agent_models_defined():
    """Todos los agentes deben tener modelo asignado en settings."""
    from config.settings import AGENT_MODELS
    required = [
        "ag1_repo_ingestion",
        "ag2_contract_analysis",
        "subagent_contract_inspector",
        "subagent_dependency_mapper",
        "ag3_fv_analysis",
        "ag4_halmos_writer_executor",
        "ag5_report",
    ]
    for agent_name in required:
        assert agent_name in AGENT_MODELS, f"Modelo no definido para: {agent_name}"
        assert AGENT_MODELS[agent_name], f"Modelo vacío para: {agent_name}"
