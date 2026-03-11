"""
tests/test_phase2.py
Tests de verificación para Fase 2: AG-1 y AG-2.
Verifica estructura de agentes, subagentes y nodos del grafo.
"""
from __future__ import annotations

import pytest


def test_ag1_builds():
    """AG-1 debe construirse sin errores."""
    from agents.ag1_repo_ingestion import build_ag1
    agent = build_ag1()
    assert agent is not None


def test_ag2_builds():
    """AG-2 debe construirse con sus dos subagentes."""
    from agents.ag2_contract_analysis import build_ag2
    agent = build_ag2()
    assert agent is not None


def test_subagent_specs_valid():
    """Los specs de subagentes deben tener los campos obligatorios."""
    from subagents.contract_inspector import CONTRACT_INSPECTOR_SPEC
    from subagents.dependency_mapper import DEPENDENCY_MAPPER_SPEC

    for spec in [CONTRACT_INSPECTOR_SPEC, DEPENDENCY_MAPPER_SPEC]:
        assert "name" in spec
        assert "description" in spec
        assert "system_prompt" in spec
        assert "tools" in spec
        assert len(spec["description"]) > 20, "Description demasiado corta"


def test_fetch_url_tool_importable():
    """La tool fetch_url debe importarse sin errores."""
    from tools.fetch_url_tool import fetch_url
    assert callable(fetch_url)


def test_graph_has_real_nodes():
    """El grafo Fase 2 debe tener AG-1 y AG-2 como nodos no-placeholder."""
    from graph.graph import build_graph
    from agents.ag1_repo_ingestion import ag1_node
    from agents.ag2_contract_analysis import ag2_node

    g = build_graph()
    # Verifica que los nodos están registrados
    assert "ag1_repo_ingestion" in g.nodes
    assert "ag2_contract_analysis" in g.nodes


def test_contract_inspector_model_assigned():
    """El subagente contract-inspector debe usar el modelo FAST de Fireworks."""
    from subagents.contract_inspector import CONTRACT_INSPECTOR_SPEC
    from config.settings import AGENT_MODELS, FireworksModel
    assert CONTRACT_INSPECTOR_SPEC["model"] == FireworksModel.FAST


def test_ag2_uses_medium_model():
    """AG-2 debe usar modelo MEDIUM de Fireworks."""
    from config.settings import AGENT_MODELS, FireworksModel
    assert AGENT_MODELS["ag2_contract_analysis"] == FireworksModel.MEDIUM
