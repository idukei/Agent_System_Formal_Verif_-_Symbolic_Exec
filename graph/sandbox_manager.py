"""
graph/sandbox_manager.py
Gestión del ciclo de vida del sandbox para el pipeline.

Patrón: "Sandbox as tool" — el agente corre en el host,
los comandos se ejecutan en el sandbox remoto o local.

Cada thread_id tiene su propio sandbox (per-conversation lifecycle).
El sandbox se crea antes del pipeline y se destruye al finalizar.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Generator

from config.settings import SANDBOX_PROVIDER, DEFAULT_THREAD_ID


class SandboxManager:
    """
    Gestiona el ciclo de vida del sandbox según el proveedor configurado.
    Expone el backend listo para pasar a create_deep_agent.
    """

    def __init__(self, thread_id: str = DEFAULT_THREAD_ID):
        self.thread_id   = thread_id
        self.provider    = SANDBOX_PROVIDER
        self._sandbox    = None
        self._backend    = None

    def create(self):
        """Crea el sandbox y retorna el backend listo para los agentes."""
        if self.provider == "local":
            from deepagents.backends import LocalShellBackend
            from config.settings import WORKSPACE_DIR, SHELL_TIMEOUT_HALMOS, MAX_OUTPUT_BYTES
            self._backend = LocalShellBackend(
                root_dir=str(WORKSPACE_DIR),
                timeout=SHELL_TIMEOUT_HALMOS,
                max_output_bytes=MAX_OUTPUT_BYTES,
                inherit_env=False,
                env={"PATH": "/usr/local/bin:/usr/bin:/bin:/root/.foundry/bin"},
            )
            print(f"  [sandbox] LocalShellBackend inicializado en {WORKSPACE_DIR}")

        elif self.provider == "daytona":
            from daytona import CreateSandboxFromSnapshotParams, Daytona
            from langchain_daytona import DaytonaSandbox

            client = Daytona()
            try:
                self._sandbox = client.find_one(labels={"thread_id": self.thread_id})
                print(f"  [sandbox] Sandbox Daytona existente recuperado: {self.thread_id}")
            except Exception:
                params = CreateSandboxFromSnapshotParams(
                    labels={"thread_id": self.thread_id},
                    auto_delete_interval=3600,
                )
                self._sandbox = client.create(params)
                print(f"  [sandbox] Nuevo sandbox Daytona creado: {self.thread_id}")
            self._backend = DaytonaSandbox(sandbox=self._sandbox)

        elif self.provider == "modal":
            import modal
            from langchain_modal import ModalSandbox

            app = modal.App.lookup(os.environ["MODAL_APP_NAME"])
            self._sandbox = modal.Sandbox.create(app=app)
            self._backend = ModalSandbox(sandbox=self._sandbox)
            print(f"  [sandbox] Nuevo sandbox Modal creado")

        else:
            raise ValueError(f"Proveedor de sandbox no soportado: {self.provider}")

        return self._backend

    def destroy(self):
        """Destruye el sandbox al finalizar el pipeline."""
        if self.provider == "daytona" and self._sandbox:
            try:
                from daytona import Daytona
                Daytona().delete(self._sandbox)
                print(f"  [sandbox] Sandbox Daytona eliminado: {self.thread_id}")
            except Exception as e:
                print(f"  [sandbox] Warning: no se pudo eliminar sandbox Daytona: {e}")

        elif self.provider == "modal" and self._sandbox:
            try:
                self._sandbox.terminate()
                print(f"  [sandbox] Sandbox Modal terminado")
            except Exception as e:
                print(f"  [sandbox] Warning: no se pudo terminar sandbox Modal: {e}")

    @property
    def backend(self):
        if self._backend is None:
            raise RuntimeError("SandboxManager.create() debe llamarse antes de acceder al backend")
        return self._backend


@contextmanager
def sandbox_lifecycle(thread_id: str = DEFAULT_THREAD_ID) -> Generator[SandboxManager, None, None]:
    """
    Context manager para gestión automática del ciclo de vida del sandbox.

    Uso:
        with sandbox_lifecycle(thread_id) as sm:
            backend = sm.backend
            # usar backend en agentes
    """
    manager = SandboxManager(thread_id=thread_id)
    manager.create()
    try:
        yield manager
    except Exception:
        manager.destroy()
        raise
    else:
        manager.destroy()
