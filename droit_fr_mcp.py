#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🏛️ Serveur MCP de requête aux API publiques Légifrance, Judilibre et EUR-Lex

Copyright (c) 2025 Jean-Michel Tanguy
Copyright (c) 2026 Pierre Mondange
Licensed under the MIT License (see LICENSE file)

Remarques :
   Certaines parties de ce code ont été développées avec l’aide de Vibe Coding
   et d’outils d’intelligence artificielle.
"""

import logging
import sys

from fastmcp import FastMCP
from fastmcp.server.middleware.response_limiting import ResponseLimitingMiddleware  # noqa: F401

import documentation_filtres
import filet_taille
import outils_judilibre_base
import outils_plus
import outils_recherche
from api_judilibre import JudilibreAPI
from api_legifrance import LegifranceAPI
from filet_taille import _FiletTaille  # noqa: F401 (tests)
from outils_plus import TAILLE_MAX  # noqa: F401


# ============================================================================
# CONFIGURATION ET INITIALISATION
# ============================================================================

# Configuration du logging pour debugging
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stderr),  # Envoi vers stderr pour MCP
    ],
)
logger = logging.getLogger(__name__)

# Initialisation de FastMCP
try:
    mcp = FastMCP(
        "FR Légifrance et Judilibre MCP Server - Droit Français Officiel",
        instructions=(
            "Droit français officiel (Légifrance et Judilibre via PISTE).\n"
            "- Recherche par MOTS-CLÉS (2 à 4 mots), pas par phrase entière : "
            "une phrase complète donne souvent 0 résultat.\n"
            "- Avant de conclure qu'un texte ou une décision n'existe pas, "
            "réessaie avec d'autres mots-clés ou des synonymes.\n"
            "- Pour un article précis, utilise article_de_code (avec date=AAAA-MM-JJ pour "
            "sa version à une date) ; pour un code ou une loi entière à une date, version_texte_a_date.\n"
            "- Cite uniquement ce que les outils ont renvoyé : n'invente ni "
            "numéro d'article ni référence de décision ; vérifie avec "
            "verifier_citations.\n"
            "- Droit de l'Union européenne (EUR-Lex, sans clé) : texte_ue, "
            "texte_ue_a_date, liens_texte_ue, transposition_directive (recoupée avec Légifrance), "
            "jurisprudence_cjue, arrets_sur_texte_ue ; rechercher_droit_ue "
            "cherche par année (indiquer annee_debut).\n"
            "- Tout filtre ou tri qui peut écarter des résultats (publication, "
            "juridiction, chambre, dates, thème, tri par pertinence) doit être "
            "annoncé à l'utilisateur dans la réponse : recopie le champ "
            "filtres_appliques que renvoient la recherche et la veille de "
            "jurisprudence. Avant toute recherche ou veille de jurisprudence, "
            "demande à l'utilisateur quels filtres et quel tri appliquer, en "
            "proposant « aucun filtre » ; ne choisis jamais seul. Conseil de tri : "
            "tri=\"date\" pour le récent. Avant de conclure qu'une décision "
            "manque, relance sans filtre.\n"
            "- Liens : chaque résultat Légifrance ou Judilibre qui porte un "
            "identifiant (id) contient un champ lien. Cite TOUJOURS un article ou "
            "une décision sous forme de lien cliquable, jamais par son identifiant "
            "seul (LEGIARTI000…, JURITEXT000…, id Judilibre de 24 caractères) ; "
            "sans champ lien, ne fabrique pas d'adresse toi-même.\n"
            "- Si les clés PISTE manquent, suis le message de l'outil : ne "
            "demande jamais de clé dans la conversation."
        ),
    )
except Exception as e:
    logger.error(f"Échec de l'initialisation du serveur MCP: {e}")
    raise


# Initialisation de l'API LegiFrance
try:
    legifranceapi = LegifranceAPI()
except Exception as e:
    logger.error(f"Erreur lors de l'initialisation de l'API LegiFrance: {e}")
    legifranceapi = None

# Initialisation de l'API Judilibre
try:
    judilibreapi = JudilibreAPI()
except Exception as e:
    logger.error(f"Erreur lors de l'initialisation de l'API Judilibre: {e}")
    judilibreapi = None


# Les outils sont déclarés dans l'ordre historique : recherche et lecture, Judilibre, puis le reste.
filet_taille.installer(mcp)
documentation_filtres.enregistrer(mcp)
_aides = outils_plus.creer_aides(lambda: legifranceapi, lambda: judilibreapi, logger)
outils_recherche.enregistrer(mcp, _aides)
outils_judilibre_base.enregistrer(mcp, _aides)
outils_plus.enregistrer(mcp, _aides)


def main() -> None:
    """Point d'entrée de la commande droit-fr-mcp."""
    mcp.run()


if __name__ == "__main__":
    main()
