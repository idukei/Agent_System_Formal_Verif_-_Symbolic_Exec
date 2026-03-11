"""
main.py
Entrypoint final del sistema — pipeline completo end-to-end con:
  - Gestión de ciclo de vida del sandbox
  - Human-in-the-loop en Gates 1, 2 y 3
  - Long-term memory cross-sesión
  - Skills via progressive disclosure

Uso:
    python main.py \
        --repo-url https://github.com/org/repo \
        --contracts TokenA,TokenB \
        --target-contract TokenA \
        --target-function transfer \
        --fv-guide-url https://example.com/fv-guide \
        --halmos-guide-url https://github.com/a16z/halmos

O modo interactivo:
    python main.py
"""
from __future__ import annotations

import argparse

from dotenv import load_dotenv

load_dotenv()

from config.settings import DEFAULT_THREAD_ID
from graph.graph import graph
from graph.hitl_handlers import dispatch_interrupt
from graph.sandbox_manager import sandbox_lifecycle
from graph.state import FVAgentState


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Smart Contract Formal Verification Agent System"
    )
    parser.add_argument("--repo-url",         type=str)
    parser.add_argument("--contracts",        type=str)
    parser.add_argument("--target-contract",  type=str)
    parser.add_argument("--target-function",  type=str)
    parser.add_argument("--fv-guide-url",     type=str)
    parser.add_argument("--halmos-guide-url", type=str)
    parser.add_argument("--thread-id",        type=str, default=DEFAULT_THREAD_ID)
    return parser.parse_args()


def prompt_if_missing(value: str | None, label: str) -> str:
    if value:
        return value
    return input(f"  {label}: ").strip()


def collect_inputs(args: argparse.Namespace) -> FVAgentState:
    print("\n╔══════════════════════════════════════════════════════════╗")
    print("║  Smart Contract FV Agent System                          ║")
    print("╚══════════════════════════════════════════════════════════╝\n")

    repo_url         = prompt_if_missing(args.repo_url,         "URL del repositorio Git")
    contracts_raw    = prompt_if_missing(args.contracts,        "Contratos en scope (separados por coma)")
    target_contract  = prompt_if_missing(args.target_contract,  "Contrato objetivo de la FV")
    target_function  = prompt_if_missing(args.target_function,  "Función objetivo de la FV")
    fv_guide_url     = prompt_if_missing(args.fv_guide_url,     "URL guía de verificación formal")
    halmos_guide_url = prompt_if_missing(args.halmos_guide_url, "URL documentación de Halmos")

    return FVAgentState(
        repo_url=repo_url,
        contracts_in_scope=[c.strip() for c in contracts_raw.split(",") if c.strip()],
        target_contract=target_contract,
        target_function=target_function,
        fv_guide_url=fv_guide_url,
        halmos_guide_url=halmos_guide_url,
        halmos_retry_count=0,
        errors=[],
        current_phase="init",
    )


def run(thread_id: str, initial_state: FVAgentState) -> None:
    """
    Ejecuta el pipeline completo con gestión de sandbox y HITL.
    """
    config = {"configurable": {"thread_id": thread_id}}

    print(f"\n[→] Iniciando pipeline. Thread: {thread_id}")

    with sandbox_lifecycle(thread_id) as sm:
        print(f"[→] Sandbox listo: {sm.provider}\n")

        current = initial_state

        while True:
            result = graph.invoke(current, config=config)

            if not result.get("__interrupt__"):
                report = result.get("report_path", "— no generado")
                print(f"\n[✓] Pipeline completado.")
                print(f"    Informe: {report}")

                # Descargar artefactos del sandbox si es remoto
                if sm.provider != "local":
                    artifacts = [
                        result.get("formal_spec_path", ""),
                        result.get("report_path", ""),
                    ]
                    artifacts += result.get("tests_paths", [])
                    artifacts  = [a for a in artifacts if a]
                    if artifacts:
                        downloaded = sm.backend.download_files(artifacts)
                        for dl in downloaded:
                            if dl.content:
                                print(f"    Descargado: {dl.path}")
                break

            # HITL: delegar al handler correspondiente
            resume_command = dispatch_interrupt(result)

            # Inyectar decisión en estado para aristas condicionales
            interrupt_value = result["__interrupt__"][0].value
            action_requests = interrupt_value.get("action_requests", [])
            first_tool      = action_requests[0].get("name", "") if action_requests else ""

            if first_tool == "write_file":
                path     = action_requests[0].get("args", {}).get("path", "")
                decision = resume_command.resume.get("decisions", [{}])[0].get("type", "approve")
                if "formal_spec" in path or "analysis" in path:
                    current = {"fv_human_decision": decision}
                    if decision == "edit":
                        edited   = resume_command.resume["decisions"][0].get("edited_action", {})
                        current["fv_human_feedback"] = edited.get("args", {}).get(
                            "_human_feedback", ""
                        )
                else:
                    current = {"tests_human_decision": decision}
            elif first_tool in ("execute", "shell"):
                decision = resume_command.resume.get("decisions", [{}])[0].get("type", "approve")
                current  = {"execution_human_decision": decision}
            else:
                current = resume_command

            graph.invoke(resume_command, config=config)
            current = {}


def main() -> None:
    args          = parse_args()
    initial_state = collect_inputs(args)
    run(args.thread_id, initial_state)


if __name__ == "__main__":
    main()
