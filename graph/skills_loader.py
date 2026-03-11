"""
graph/skills_loader.py
Carga skills desde disco y las formatea para pasar a create_deep_agent via invoke(files=...).

Patrón correcto para StateBackend (default):
  - Las skills NO se leen automáticamente del disco
  - Se cargan con urlopen/open y se pasan como files en invoke()
  - Usa create_file_data() para formatear el contenido

Con FilesystemBackend:
  - Las skills se cargan automáticamente desde disco relativo a root_dir
  - Solo se necesita pasar skills=["/skills/"] a create_deep_agent

Esta implementación soporta ambos backends detectando el tipo activo.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from deepagents.backends.utils import create_file_data

from config.settings import PROJECT_ROOT, SANDBOX_PROVIDER


def load_skills_for_agent(skill_names: list[str]) -> dict:
    """
    Carga los ficheros de skills desde disco y los formatea para StateBackend.

    Args:
        skill_names: lista de nombres de directorios de skills a cargar.
                     Ejemplo: ["fv-methodology", "halmos-testing"]

    Returns:
        dict con formato {"/skills/<name>/SKILL.md": create_file_data(content)}
        Listo para pasar a agent.invoke(files=...) cuando se usa StateBackend.
        Retorna dict vacío si se usa FilesystemBackend (carga automática).
    """
    # Con FilesystemBackend o LocalShellBackend, las skills se cargan desde disco
    # automáticamente — no necesitamos hacer nada aquí
    if SANDBOX_PROVIDER != "local":
        return {}

    skills_root = PROJECT_ROOT / "skills"
    files: dict = {}

    for skill_name in skill_names:
        skill_md_path = skills_root / skill_name / "SKILL.md"
        if not skill_md_path.exists():
            print(f"  [skills] Warning: {skill_md_path} no encontrado — skill no cargada")
            continue

        content = skill_md_path.read_text(encoding="utf-8")
        virtual_path = f"/skills/{skill_name}/SKILL.md"
        files[virtual_path] = create_file_data(content)

        # Cargar ficheros adicionales referenciados en el SKILL.md
        skill_dir = skills_root / skill_name
        for extra_file in skill_dir.iterdir():
            if extra_file.name != "SKILL.md" and extra_file.suffix in (".md", ".py", ".txt"):
                extra_content = extra_file.read_text(encoding="utf-8")
                extra_virtual  = f"/skills/{skill_name}/{extra_file.name}"
                files[extra_virtual] = create_file_data(extra_content)
                print(f"  [skills] Cargado: {extra_virtual}")

        print(f"  [skills] Skill cargada: {virtual_path}")

    return files
