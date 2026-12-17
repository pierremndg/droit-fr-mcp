# -*- coding: utf-8 -*-
"""Garde-fou de taille des réponses d'outil."""

from fastmcp.server.middleware.response_limiting import ResponseLimitingMiddleware

# Filet de sécurité (en octets) pour toute réponse d'outil, au cas où un outil
# dépasserait sa propre limite. export_judilibre en est exclu : couper sa fin
# ferait perdre la valeur « suite » qui permet de lire le lot suivant.
FILET_OCTETS = 600_000
OUTILS_SANS_FILET = {"export_judilibre"}


class _FiletTaille(ResponseLimitingMiddleware):
    """Coupe une réponse anormalement grosse, sauf pour OUTILS_SANS_FILET."""

    def _limits_tool(self, name: str) -> bool:
        return name not in OUTILS_SANS_FILET


def installer(mcp) -> None:
    """Ajoute le garde-fou au serveur MCP."""
    mcp.add_middleware(_FiletTaille(
        max_size=FILET_OCTETS,
        truncation_suffix="\n\n[Réponse coupée : trop volumineuse. Resserrer la demande "
                          "ou lire le document par morceaux.]",
    ))
