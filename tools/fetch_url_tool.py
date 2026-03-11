"""
tools/fetch_url_tool.py
Tool LangChain para recuperar contenido de una URL externa.
Usado por las skills de AG-3 (FV methodology) y AG-4 (Halmos).
"""
from __future__ import annotations

import httpx
from langchain_core.tools import tool


@tool
def fetch_url(url: str, max_chars: int = 80_000) -> str:
    """
    Recupera el contenido textual de una URL HTTP/HTTPS.

    Args:
        url:       URL completa a recuperar (http:// o https://).
        max_chars: Límite de caracteres retornados (default 80.000).
                   Si el contenido es mayor, se trunca con aviso.

    Returns:
        Contenido textual de la página, truncado si supera max_chars.
        En caso de error HTTP retorna un mensaje de error descriptivo.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; FVAgentBot/1.0; "
            "+https://github.com/fv-agents)"
        )
    }
    try:
        response = httpx.get(url, headers=headers, follow_redirects=True, timeout=30.0)
        response.raise_for_status()
        content = response.text
        if len(content) > max_chars:
            content = content[:max_chars] + f"\n\n[TRUNCADO: contenido original {len(response.text)} caracteres]"
        return content
    except httpx.HTTPStatusError as e:
        return f"[ERROR HTTP {e.response.status_code}] No se pudo recuperar {url}: {e}"
    except httpx.RequestError as e:
        return f"[ERROR DE RED] No se pudo conectar a {url}: {e}"
