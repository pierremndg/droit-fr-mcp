# -*- coding: utf-8 -*-
"""Outils sur les textes et les codes : liste, plans, chronologie, lois et décrets, suggestions."""

import re
from typing import Any, Optional

from fastmcp.exceptions import ToolError

from datetime import date as _Jour
from outils_communs import liste as _liste, verifier_date as _date
from outils_plus import reponse


_IDENTIFIANT = re.compile(r"[A-Za-z0-9_\-]+")


def _identifiant_texte(texte_id: Optional[str], nom: str = "texte_id") -> str:
    """Identifiant de texte nettoyé ; ToolError s'il est vide ou contient autre chose que lettres, chiffres, _ et -."""
    texte_id = (texte_id or "").strip()
    if not texte_id:
        raise ToolError(f"{nom} est vide : indiquer l'identifiant du texte (LEGITEXT… ou JORFTEXT…).")
    if not _IDENTIFIANT.fullmatch(texte_id):
        raise ToolError(f"{nom} invalide : seuls les lettres, chiffres, « _ » et « - » sont acceptés.")
    return texte_id


def enregistrer(mcp, aides) -> None:
    """Déclare les outils de ce module sur le serveur MCP."""
    appel = aides.appel

    # ------------------------------------------------------------------
    # Textes et codes
    # ------------------------------------------------------------------

    @mcp.tool
    def lister_codes(nom: Optional[str] = None, en_vigueur_seulement: bool = True,
                     page: int = 1, brut: bool = False) -> Any:
        """
        Liste les codes officiels (titre, id LEGITEXT, état, dates). Utile pour trouver
        le nom exact d'un code ou son identifiant.

        Args:
            nom: Partie du nom à chercher (ex. « travail »). Défaut : tous les codes.
            en_vigueur_seulement: Ne garder que les codes en vigueur. Défaut : True
            page: Page (commence à 1), 500 codes par page (tous les codes tiennent sur une page).
        """
        # Grande page : avec 100 par page, Légifrance renvoie des pages qui se recouvrent
        # et omet des codes (constaté : Code du travail absent).
        corps = {"pageNumber": max(1, page), "pageSize": 500}
        if nom:
            corps["codeName"] = nom
        if en_vigueur_seulement:
            corps["states"] = ["VIGUEUR"]
        return reponse(appel("/list/code", corps), brut)

    @mcp.tool
    def plan_texte(texte_id: str, date: Optional[str] = None, nature: str = "CODE",
                   brut: bool = False) -> Any:
        """
        Table des matières d'un code ou d'une loi (titres, chapitres, sections, articles).

        Args:
            texte_id: Identifiant LEGITEXT (voir lister_codes) ou JORFTEXT.
            date: Version à cette date, AAAA-MM-JJ. Défaut : aujourd'hui.
            nature: CODE, LOI, DECRET, ARRETE, ORDONNANCE… Défaut : CODE
        """
        corps = {"textId": _identifiant_texte(texte_id), "date": _date(date, "date") or _Jour.today().isoformat(),
                 "nature": (nature or "CODE").upper()}
        return reponse(appel("/consult/legi/tableMatieres", corps), brut)

    @mcp.tool
    def chronologie_texte(texte_id: str, annee_debut: Optional[int] = None, annee_fin: Optional[int] = None,
                          element_id: Optional[str] = None, brut: bool = False) -> Any:
        """
        Chronologie des modifications d'un code ou d'une loi, année par année
        (quels textes l'ont modifié et quand). Avec element_id : seulement les
        modifications d'une section (LEGISCTA) ou d'un article de ce texte, sur toute sa vie.

        Args:
            texte_id: Identifiant LEGITEXT du texte.
            annee_debut: Première année (ex. 2020). Défaut : les 2 dernières années, après
                avoir vérifié que le texte a bien une chronologie.
            annee_fin: Dernière année. Défaut : année en cours.
            element_id: Optionnel : identifiant d'une section (LEGISCTA) ou d'un article du texte.
        """
        texte_id = _identifiant_texte(texte_id)
        if element_id:
            corps = {"textCid": texte_id, "elementCid": _identifiant_texte(element_id, "element_id")}
            return reponse(appel("/chrono/textCidAndElementCid", corps), brut)
        fin = annee_fin or _Jour.today().year
        if annee_debut is None:
            if not (appel(f"/chrono/textCid/{texte_id}", methode="GET") or {}).get("chronolegiExists"):
                return {"texte_id": texte_id, "a_une_chronologie": False,
                        "remarque": "Légifrance n'a aucune chronologie de modifications pour ce texte."}
            annee_debut = int(fin) - 1
        corps = {"textCid": texte_id, "startYear": int(annee_debut), "endYear": int(fin),
                 "dateConsult": _Jour.today().isoformat()}
        return reponse(appel("/chrono/textCid", corps), brut)

    @mcp.tool
    def lister_lois_et_decrets(natures: str = "LOI,ORDONNANCE,DECRET", publie_du: Optional[str] = None,
                               publie_au: Optional[str] = None, en_vigueur_seulement: bool = True,
                               page: int = 1, nombre: int = 20, brut: bool = False) -> Any:
        """
        Liste les lois, ordonnances, décrets et arrêtés, les plus récents d'abord.
        Utile pour la veille (« quels décrets sont parus ce mois-ci ? »).

        Args:
            natures: Valeurs séparées par des virgules : LOI, ORDONNANCE, DECRET, DECRET_LOI,
                ARRETE, CONSTITUTION, DECISION, CONVENTION, DECLARATION.
            publie_du: Date de publication minimale AAAA-MM-JJ.
            publie_au: Date de publication maximale AAAA-MM-JJ.
            en_vigueur_seulement: Défaut : True
            page: Page (commence à 1).
            nombre: Résultats par page (max 100).
        """
        corps = {"pageNumber": max(1, page), "pageSize": max(1, min(nombre, 100)),
                 "natures": [n.upper() for n in (_liste(natures) or ["LOI"])],
                 "sort": "PUBLICATION_DATE_DESC"}
        if en_vigueur_seulement:
            corps["legalStatus"] = ["VIGUEUR"]
        du, au = _date(publie_du, "publie_du"), _date(publie_au, "publie_au")
        if du or au:
            corps["publicationDate"] = {k: v for k, v in (("start", du), ("end", au)) if v}
        return reponse(appel("/list/loda", corps), brut)

    @mcp.tool
    def lister_documents_administratifs(annees: str, brut: bool = False) -> Any:
        """
        Documents administratifs publiés sur Légifrance pour une ou plusieurs années.

        Args:
            annees: Années séparées par des virgules (ex. « 2024,2025 »).
        """
        try:
            liste = [int(a) for a in (_liste(annees) or [])]
        except ValueError:
            raise ToolError("annees doit contenir des années, ex. « 2024,2025 ».")
        if not liste:
            raise ToolError("Indiquer au moins une année.")
        return reponse(appel("/list/docsAdmins", {"years": liste}), brut)

    @mcp.tool
    def suggestions_legifrance(texte: str, fonds: str = "ALL", brut: bool = False) -> Any:
        """
        Suggestions de titres Légifrance à partir de quelques mots (comme l'autocomplétion
        du site). Utile quand on ne connaît pas le titre exact d'un texte.

        Args:
            texte: Début du titre ou mots-clés (ex. « loi pacte »).
            fonds: Valeurs séparées par des virgules : ALL, CODE_LIST, LODA_LIST, KALI, JORF,
                JURI, CETAT, CONSTIT, CNIL, CIRC, ACCO, ARTICLE. Défaut : ALL
        """
        if not texte or not texte.strip():
            raise ToolError("Indiquer quelques mots.")
        corps = {"searchText": texte.strip(), "supplies": [f.upper() for f in (_liste(fonds) or ["ALL"])]}
        return reponse(appel("/suggest", corps), brut)
