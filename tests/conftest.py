"""
tests/conftest.py
Fixtures compartidas para todos los tests del proyecto.
"""
import pytest
from graph.state import FVAgentState


@pytest.fixture
def minimal_state() -> FVAgentState:
    """Estado mínimo válido para testear el grafo en Fase 1."""
    return FVAgentState(
        repo_url="https://github.com/example/contracts",
        contracts_in_scope=["TokenA"],
        target_contract="TokenA",
        target_function="transfer",
        fv_guide_url="https://example.com/fv-guide",
        halmos_guide_url="https://github.com/a16z/halmos",
        halmos_retry_count=0,
        errors=[],
        current_phase="init",
    )
