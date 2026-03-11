"""
backends/composite_backend.py
CompositeBackend con routing de paths a distintos backends.

Rutas:
  /workspace/  → LocalShellBackend (desarrollo) | SandboxBackend (producción)
  /knowledge/  → StoreBackend   (cross-sesión: guías FV + Halmos)
  /memories/   → StoreBackend   (AGENTS.md, convenciones del proyecto)
  /results/    → StateBackend   (outputs efímeros de Halmos)
  (resto)      → StateBackend   (default efímero)
"""
from __future__ import annotations

import os
from pathlib import Path

from deepagents.backends import CompositeBackend, LocalShellBackend, StateBackend, StoreBackend

from config.settings import (
    MAX_OUTPUT_BYTES,
    PATH_KNOWLEDGE,
    PATH_MEMORIES,
    PATH_RESULTS,
    PATH_WORKSPACE,
    SANDBOX_PROVIDER,
    SHELL_TIMEOUT_DEFAULT,
    WORKSPACE_DIR,
)


def build_composite_backend(workspace_root: str | None = None):
    """
    Factoría que construye el CompositeBackend según el proveedor configurado.

    Args:
        workspace_root: ruta local raíz del workspace. Si None, usa WORKSPACE_DIR.

    Returns:
        Callable[[ToolRuntime], CompositeBackend] — listo para pasar a create_deep_agent.
    """
    root = workspace_root or str(WORKSPACE_DIR)

    if SANDBOX_PROVIDER == "local":
        workspace_backend = LocalShellBackend(
            root_dir=root,
            env={"PATH": "/usr/local/bin:/usr/bin:/bin"},
            timeout=SHELL_TIMEOUT_DEFAULT,
            max_output_bytes=MAX_OUTPUT_BYTES,
            inherit_env=False,      # seguridad: no exponer variables del host
        )
    else:
        # Placeholder para Daytona / Modal — se sustituye en integración de sandbox
        raise NotImplementedError(
            f"Sandbox provider '{SANDBOX_PROVIDER}' no implementado aún. "
            "Usa SANDBOX_PROVIDER=local para desarrollo."
        )

    def factory(rt):
        return CompositeBackend(
            default=StateBackend(rt),
            routes={
                PATH_WORKSPACE: workspace_backend,
                PATH_KNOWLEDGE: StoreBackend(rt),
                PATH_MEMORIES:  StoreBackend(rt),
                PATH_RESULTS:   StateBackend(rt),
            },
        )

    return factory
