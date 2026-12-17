# -*- coding: utf-8 -*-
"""Outils sur le Parlement : dossiers législatifs, débats, questions écrites.
Un dossier ou un débat se lit avec consulter_legifrance."""

from typing import Any, Dict, Optional

from fastmcp.exceptions import ToolError

from nettoyage import date_iso
from outils_communs import date_fr as _fr, verifier_date as _date
from outils_plus import reponse


def enregistrer(mcp, aides) -> None:
    """Déclare les outils de ce module sur le serveur MCP."""
    appel = aides.appel

    # ------------------------------------------------------------------
    # Parlement
    # ------------------------------------------------------------------

    @mcp.tool
    def lister_dossiers_legislatifs(legislature: Optional[int] = None, type_dossier: str = "LOI_PUBLIEE",
                                    brut: bool = False) -> Any:
        """
        Dossiers législatifs d'une législature (travaux préparatoires des lois).
        Lire ensuite un dossier avec consulter_legifrance(id JORFDOLE).

        Args:
            legislature: Numéro de législature (ex. 16, 17). Défaut : la législature en cours ;
                la réponse donne alors aussi la liste des législatures (numéro, dates).
            type_dossier: LOI_PUBLIEE, ORDONNANCE_PUBLIEE, PROJET_LOI ou PROPOSITION_LOI.
        """
        t = (type_dossier or "LOI_PUBLIEE").upper()
        if t not in ("LOI_PUBLIEE", "ORDONNANCE_PUBLIEE", "PROJET_LOI", "PROPOSITION_LOI"):
            raise ToolError("type_dossier : LOI_PUBLIEE, ORDONNANCE_PUBLIEE, PROJET_LOI ou PROPOSITION_LOI.")
        if legislature is not None:
            return reponse(appel("/list/dossiersLegislatifs", {"legislatureId": int(legislature), "type": t}), brut)
        toutes = (appel("/list/legislatures", {}) or {}).get("legislatures") or []
        if not toutes:
            raise ToolError("Liste des législatures indisponible : indiquer le numéro de législature.")
        toutes.sort(key=lambda l: l.get("dateDebut") or 0, reverse=True)
        try:
            en_cours = int(toutes[0].get("id"))
        except (TypeError, ValueError):
            raise ToolError("Liste des législatures vide ou illisible : indiquer le numéro de législature.")
        dossiers = appel("/list/dossiersLegislatifs", {"legislatureId": en_cours, "type": t})
        legislatures = [{"numero": l.get("id"), "libelle": l.get("libelle"), "debut": date_iso(l.get("dateDebut")),
                         "fin": date_iso(l.get("dateFin"))} for l in toutes]
        return {"legislature": en_cours, "legislatures": legislatures, "dossiers": reponse(dossiers, brut)}

    @mcp.tool
    def lister_debats_parlementaires(du: str, au: str, assemblee: Optional[str] = None,
                                     page: int = 1, brut: bool = False) -> Any:
        """
        Comptes rendus des débats parlementaires publiés au JO entre deux dates.
        Lire ensuite un compte rendu avec consulter_legifrance(attachmentUrl, ex. « AN_2024-004.pdf »).

        Args:
            du: Date de début AAAA-MM-JJ.
            au: Date de fin AAAA-MM-JJ.
            assemblee: Optionnel : AN (Assemblée nationale) ou autre code d'assemblée.
            page: Page (commence à 1).
        """
        debut, fin = _date(du, "du"), _date(au, "au")
        if not debut or not fin:
            raise ToolError("du et au sont obligatoires (format AAAA-MM-JJ).")
        if debut > fin:
            raise ToolError("du doit être antérieur ou égal à au.")
        corps: Dict[str, Any] = {"pageNumber": max(1, page), "pageSize": 20,
                                 "dateParution": f"{_fr(debut)} > {_fr(fin)}"}
        if assemblee:
            corps["typesPublication"] = [assemblee.upper()]
        return reponse(appel("/list/debatsParlementaires", corps), brut)

    @mcp.tool
    def lister_questions_ecrites(du: str, au: str, assemblee: Optional[str] = None,
                                 page: int = 1, brut: bool = False) -> Any:
        """
        Questions écrites des parlementaires (et réponses des ministres) publiées entre deux dates.
        Les réponses ministérielles éclairent souvent l'interprétation d'un texte.

        Args:
            du: Date de début AAAA-MM-JJ.
            au: Date de fin AAAA-MM-JJ.
            assemblee: Optionnel : AN (Assemblée nationale) ou autre code d'assemblée.
            page: Page (commence à 1).
        """
        debut, fin = _date(du, "du"), _date(au, "au")
        if not debut or not fin:
            raise ToolError("du et au sont obligatoires (format AAAA-MM-JJ).")
        if debut > fin:
            raise ToolError("du doit être antérieur ou égal à au.")
        corps: Dict[str, Any] = {"pageNumber": max(1, page), "pageSize": 20,
                                 "periodePublication": f"{_fr(debut)} > {_fr(fin)}"}
        if assemblee:
            corps["parlementTypes"] = [assemblee.upper()]
        return reponse(appel("/list/questionsEcritesParlementaires", corps), brut)
