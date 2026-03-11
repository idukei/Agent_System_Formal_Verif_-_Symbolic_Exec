"""
graph/checkpointer.py
Configuración del checkpointer de LangGraph.
El checkpointer es OBLIGATORIO para que funcionen los human interrupts.

Desarrollo local  → MemorySaver (en memoria, no persiste entre procesos)
Producción        → cambiar a SqliteSaver o AsyncPostgresSaver
"""
from __future__ import annotations

import os

from langgraph.checkpoint.memory import MemorySaver


def get_checkpointer():
    """
    Retorna el checkpointer configurado según el entorno.
    Extender aquí para producción con SqliteSaver / AsyncPostgresSaver.
    """
    env = os.getenv("ENVIRONMENT", "development")

    if env == "development":
        return MemorySaver()

    # Placeholder para producción:
    # from langgraph.checkpoint.sqlite import SqliteSaver
    # return SqliteSaver.from_conn_string(os.environ["CHECKPOINT_DB_URL"])

    return MemorySaver()
