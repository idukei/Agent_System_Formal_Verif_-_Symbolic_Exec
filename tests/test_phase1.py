"""
tests/test_phase1.py
Tests de verificación para Fase 1: infraestructura base.
Verifica que el grafo compila, el estado se inicializa y los placeholders ejecutan.
"""
import pytest
from graph.graph import build_graph
from graph.state import FVAgentState


def test_graph_compiles():
    """El grafo debe compilar sin errores."""
    g = build_graph()
    assert g is not None


def test_graph_has_expected_nodes():
    """El grafo debe contener los 5 nodos definidos en la arquitectura."""
    g = build_graph()
    node_names = set(g.nodes.keys())
    expected = {
        "ag1_repo_ingestion",
        "ag2_contract_analysis",
        "ag3_fv_analysis",
        "ag4_halmos_writer_executor",
        "ag5_report",
    }
    assert expected.issubset(node_names)


def test_state_typeddict_fields():
    """FVAgentState debe aceptar los campos definidos sin errores de tipo."""
    state = FVAgentState(
        repo_url="https://github.com/example/repo",
        contracts_in_scope=["ContractA", "ContractB"],
        target_contract="ContractA",
        target_function="myFunction",
        fv_guide_url="https://example.com/fv",
        halmos_guide_url="https://example.com/halmos",
        halmos_retry_count=0,
        errors=[],
        current_phase="init",
    )
    assert state["repo_url"] == "https://github.com/example/repo"
    assert state["contracts_in_scope"] == ["ContractA", "ContractB"]
    assert state["halmos_retry_count"] == 0


def test_placeholder_nodes_run(minimal_state):
    """Los nodos placeholder deben ejecutarse end-to-end sin errores."""
    g = build_graph()
    config = {"configurable": {"thread_id": "test-phase1"}}
    result = g.invoke(minimal_state, config=config)
    # Debe llegar a END sin excepciones
    assert result is not None
    assert "current_phase" in result
