"""
graph/hitl_handlers.py
Manejadores de Human-in-the-loop para los Gates del pipeline.

Gate 1 — AG-3 FV Analysis:    aprobación de formal_spec.md
Gate 2 — AG-4 Halmos Tests:   aprobación de ficheros de test escritos
Gate 3 — AG-4 Halmos Execute: aprobación antes de ejecutar halmos

Uso desde main.py y desde cualquier runner (CLI, tests, API).
"""
from __future__ import annotations

from typing import Any

from langgraph.types import Command


# ─── Gate 1: Especificación Formal ───────────────────────────────────────────

def handle_fv_spec_interrupt(interrupt_value: dict) -> Command:
    """
    Presenta la interrupción de Gate 1 al usuario y recoge su decisión.

    El agente AG-3 ha pausado antes de escribir formal_spec_<contrato>.md.
    El usuario puede: approve, edit (con feedback), reject.

    Args:
        interrupt_value: dict con action_requests y review_configs del interrupt.

    Returns:
        Command(resume={"decisions": [...]}) para reanudar el agente.
    """
    print("
" + "═" * 60)
    print("  ⚠  GATE 1 — Revisión de Especificación Formal")
    print("═" * 60)

    action_requests = interrupt_value.get("action_requests", [])
    review_configs  = interrupt_value.get("review_configs", [])
    config_map      = {cfg["action_name"]: cfg for cfg in review_configs}

    decisions = []

    for action in action_requests:
        tool_name = action["name"]
        tool_args = action.get("args", {})
        allowed   = config_map.get(tool_name, {}).get("allowed_decisions", ["approve", "reject"])

        print(f"
  Tool:      {tool_name}")
        if "path" in tool_args:
            print(f"  Fichero:   {tool_args['path']}")
        if "content" in tool_args:
            preview = str(tool_args.get("content", ""))[:800]
            print(f"
  Contenido (preview):
{'─'*50}")
            print(preview)
            if len(str(tool_args.get("content", ""))) > 800:
                print("  ... [truncado — revisa el fichero completo]")
            print("─" * 50)

        print(f"
  Decisiones disponibles: {allowed}")
        decision_type = _prompt_decision(allowed)

        if decision_type == "edit":
            feedback = input("  Introduce tu feedback (qué cambiar): ").strip()
            decisions.append({
                "type": "edit",
                "edited_action": {
                    "name": tool_name,
                    "args": {**tool_args, "_human_feedback": feedback},
                },
            })
        elif decision_type == "approve":
            decisions.append({"type": "approve"})
        else:  # reject
            decisions.append({"type": "reject"})
            print("  → Especificación rechazada. El pipeline terminará.")

    return Command(resume={"decisions": decisions})


# ─── Gate 2: Tests de Halmos ─────────────────────────────────────────────────

def handle_halmos_tests_interrupt(interrupt_value: dict) -> Command:
    """
    Presenta la interrupción de Gate 2 al usuario y recoge su decisión.

    AG-4 ha pausado antes de escribir los ficheros de test en el repositorio.
    El usuario puede revisar los tests y aprobar o rechazar.
    """
    print("
" + "═" * 60)
    print("  ⚠  GATE 2 — Revisión de Tests Halmos")
    print("═" * 60)

    action_requests = interrupt_value.get("action_requests", [])
    review_configs  = interrupt_value.get("review_configs", [])
    config_map      = {cfg["action_name"]: cfg for cfg in review_configs}

    decisions = []

    for action in action_requests:
        tool_name = action["name"]
        tool_args = action.get("args", {})
        allowed   = config_map.get(tool_name, {}).get("allowed_decisions", ["approve", "reject"])

        print(f"
  Tool:    {tool_name}")
        if "path" in tool_args:
            print(f"  Fichero: {tool_args['path']}")
        if "content" in tool_args:
            preview = str(tool_args.get("content", ""))[:1200]
            print(f"
  Test (preview):
{'─'*50}")
            print(preview)
            if len(str(tool_args.get("content", ""))) > 1200:
                print("  ... [truncado]")
            print("─" * 50)

        print(f"
  Decisiones disponibles: {allowed}")
        decision_type = _prompt_decision(allowed)
        decisions.append({"type": decision_type})

    return Command(resume={"decisions": decisions})


# ─── Gate 3: Ejecución de Halmos ─────────────────────────────────────────────

def handle_halmos_execution_interrupt(interrupt_value: dict) -> Command:
    """
    Presenta la interrupción de Gate 3 al usuario y recoge su decisión.

    AG-4 ha pausado antes de ejecutar el comando halmos.
    Solo se permite approve o reject — no edit (el comando lo construye el agente).
    """
    print("
" + "═" * 60)
    print("  ⚠  GATE 3 — Aprobación de Ejecución Halmos")
    print("═" * 60)

    action_requests = interrupt_value.get("action_requests", [])
    decisions = []

    for action in action_requests:
        tool_args = action.get("args", {})
        cmd = tool_args.get("command", tool_args.get("cmd", "<comando no disponible>"))
        print(f"
  Comando a ejecutar:
  $ {cmd}")
        print(f"
  Decisiones disponibles: approve, reject")
        decision_type = _prompt_decision(["approve", "reject"])
        decisions.append({"type": decision_type})

    return Command(resume={"decisions": decisions})


# ─── Dispatcher principal ─────────────────────────────────────────────────────

def dispatch_interrupt(result: dict, gate_hint: str = "") -> Command:
    """
    Detecta el tipo de interrupción y delega al handler correcto.

    Args:
        result:     dict resultado del graph.invoke() o graph.stream()
        gate_hint:  "fv_spec" | "halmos_tests" | "halmos_exec" (opcional, para forzar handler)

    Returns:
        Command para reanudar la ejecución.
    """
    if not result.get("__interrupt__"):
        raise ValueError("dispatch_interrupt llamado sin __interrupt__ en el resultado")

    interrupt_value = result["__interrupt__"][0].value
    action_requests = interrupt_value.get("action_requests", [])

    # Detección automática por tool name si no se da hint
    if not gate_hint and action_requests:
        first_tool = action_requests[0].get("name", "")
        if first_tool == "write_file":
            # Determinar si es spec o tests por el path
            path = action_requests[0].get("args", {}).get("path", "")
            if "formal_spec" in path or "analysis" in path:
                gate_hint = "fv_spec"
            else:
                gate_hint = "halmos_tests"
        elif first_tool in ("execute", "shell"):
            gate_hint = "halmos_exec"

    handlers = {
        "fv_spec":      handle_fv_spec_interrupt,
        "halmos_tests": handle_halmos_tests_interrupt,
        "halmos_exec":  handle_halmos_execution_interrupt,
    }

    handler = handlers.get(gate_hint, handle_fv_spec_interrupt)
    return handler(interrupt_value)


# ─── Utilidad interna ─────────────────────────────────────────────────────────

def _prompt_decision(allowed: list[str]) -> str:
    """Solicita al usuario una decisión válida de la lista permitida."""
    options = "/".join(allowed)
    while True:
        choice = input(f"  Tu decisión [{options}]: ").strip().lower()
        if choice in allowed:
            return choice
        print(f"  Opción no válida. Elige entre: {options}")
