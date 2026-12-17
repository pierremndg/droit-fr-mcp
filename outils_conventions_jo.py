# -*- coding: utf-8 -*-
"""Outils sur les conventions collectives et le Journal officiel."""

import re
from typing import Any, Dict, Optional

from fastmcp.exceptions import ToolError

from outils_communs import liste as _liste
from outils_plus import reponse


def enregistrer(mcp, aides) -> None:
    """Déclare les outils de ce module sur le serveur MCP."""
    appel = aides.appel

    # ------------------------------------------------------------------
    # Conventions collectives
    # ------------------------------------------------------------------

    @mcp.tool
    def convention_collective(idcc: Optional[str] = None, titre: Optional[str] = None,
                              mots_cles: Optional[str] = None, recherche: Optional[str] = None,
                              en_vigueur_seulement: bool = True, page: int = 1,
                              brut: bool = False) -> Any:
        """
        Conventions collectives. Deux usages :
        - avec seulement un numéro IDCC (ex. « 1486 » pour Syntec) : la convention elle-même
          (titre, textes de base, avenants et plan), éventuellement filtrée par « recherche » ;
        - avec un titre ou des mots-clés : la liste des conventions qui correspondent.
        Lire ensuite un article ou une section avec consulter_legifrance(id KALIARTI ou KALISCTA).

        Args:
            idcc: Numéro IDCC (figure sur la fiche de paie).
            titre: Partie du titre (ex. « bureaux d'études »).
            mots_cles: Mots-clés de branche, séparés par des virgules (ex. « BATIMENT »).
            recherche: Avec un IDCC seul : mots à chercher dans la convention (ex. « préavis »).
            en_vigueur_seulement: Pour une liste : ne garder que les conventions en vigueur. Défaut : True
            page: Pour une liste : page (commence à 1).
        """
        num = re.sub(r"\D", "", idcc or "")
        if idcc and not num:
            raise ToolError("Le numéro IDCC doit contenir des chiffres.")
        if num and not titre and not mots_cles:
            r = appel("/consult/kaliContIdcc", {"id": num})
            if recherche and (r or {}).get("id"):
                r = appel("/consult/kaliCont", {"id": r["id"], "searchedString": recherche})
            return reponse(r, brut)
        if not titre and not mots_cles:
            raise ToolError("Indiquer un numéro IDCC, un titre ou des mots-clés de branche.")
        corps: Dict[str, Any] = {"pageNumber": max(1, page), "pageSize": 20, "sort": "DATE_PUBLI_DESC"}
        if titre:
            corps["titre"] = titre
        if num:
            corps["idcc"] = num
        if mots_cles:
            corps["keyWords"] = [m.upper() for m in _liste(mots_cles)]
        if en_vigueur_seulement:
            corps["legalStatus"] = ["VIGUEUR"]
        return reponse(appel("/list/conventions", corps), brut)

    # ------------------------------------------------------------------
    # Journal officiel
    # ------------------------------------------------------------------

    @mcp.tool
    def journal_officiel(jo_id: Optional[str] = None, nombre: int = 5, recherche: Optional[str] = None,
                         page: int = 1, brut: bool = False) -> Any:
        """
        Journal officiel. Sans jo_id : les derniers numéros parus (date, numéro, identifiant
        JORFCONT). Avec jo_id : le sommaire de ce numéro (tous les textes publiés ce jour-là).

        Args:
            jo_id: Optionnel : identifiant JORFCONT d'un numéro du JO.
            nombre: Sans jo_id : nombre de numéros récents (max 20). Défaut : 5
            recherche: Avec jo_id : mots à chercher dans ce numéro.
            page: Avec jo_id : page du sommaire (commence à 1), 100 textes par page.
        """
        if not jo_id or not jo_id.strip():
            r = appel("/consult/lastNJo", {"nbElement": max(1, min(nombre, 20))})
            if not brut and isinstance(r, dict):
                # Chaque numéro arrive avec tout son sommaire (environ 60 000 caractères) :
                # la liste ne garde que l'identité du numéro ; le sommaire s'obtient avec jo_id.
                for cont in r.get("containers") or []:
                    if isinstance(cont, dict):
                        cont.pop("structure", None)
            return reponse(r, brut)
        corps: Dict[str, Any] = {"id": jo_id.strip(), "pageNumber": max(1, page), "pageSize": 100}
        if recherche:
            corps["searchText"] = recherche
        return reponse(appel("/consult/jorfCont", corps), brut)
