# -*- coding: utf-8 -*-
"""
Outils complémentaires : version d'un texte à une date, conventions collectives
(élément précis, bulletins officiels), accords d'entreprise, tables annuelles,
jours sans Journal officiel, plan de classement de la
jurisprudence. Chaque outil appelle une fonction décrite dans Légifrance.json,
testée en réel le 16/12/2026.
"""

import re
from typing import Any, Dict, Optional

from fastmcp.exceptions import ToolError

from nettoyage import alleger, date_iso
from outils_communs import date_fr, verifier_date as _date
from outils_plus import reponse

_MARK = re.compile(r"</?mark>")


def _sans_mark(x: Any) -> Any:
    if isinstance(x, str):
        return _MARK.sub("", x)
    if isinstance(x, list):
        return [_sans_mark(v) for v in x]
    if isinstance(x, dict):
        return {k: _sans_mark(v) for k, v in x.items()}
    return x


_PDF_BOCC = "https://www.legifrance.gouv.fr/download/pdf/bocc?id={}&isForGlobalBocc={}"


def _ajouter_lien_pdf(element: Optional[Dict[str, Any]], bulletin_entier: bool) -> None:
    """Ajoute le lien de téléchargement Légifrance (format vérifié sur le site le 16/12/2026)."""
    if element and element.get("fileName"):
        element["lien_pdf"] = _PDF_BOCC.format(element["fileName"], "true" if bulletin_entier else "false")


def enregistrer(mcp, aides) -> None:
    """Déclare les outils de ce module sur le serveur MCP."""
    appel = aides.appel

    # ------------------------------------------------------------------
    # Version d'un texte à une date
    # ------------------------------------------------------------------

    @mcp.tool
    def version_texte_a_date(texte_id: str, date: str, section_id: Optional[str] = None,
                             brut: bool = False) -> Any:
        """
        Quelle version d'un code ou d'une loi était en vigueur à une date donnée
        (ex. la date des faits) : dates de début et de fin de cette version.
        Lire ensuite le texte avec plan_texte(texte_id, date) ou un article avec
        article_de_code(..., date).

        Args:
            texte_id: Identifiant LEGITEXT du texte (voir lister_codes).
            date: Date de référence AAAA-MM-JJ.
            section_id: Optionnel : identifiant d'une section (LEGISCTA) pour avoir son titre à cette date.
        """
        if not texte_id or not texte_id.strip():
            raise ToolError("Indiquer l'identifiant LEGITEXT du texte.")
        jour = _date(date, "date")
        if not jour:
            raise ToolError("Indiquer la date de référence (AAAA-MM-JJ).")
        corps: Dict[str, Any] = {"cidText": texte_id.strip(), "date": jour}
        if section_id:
            corps["cidSection"] = section_id.strip()
        canonique = appel("/search/canonicalVersion", corps)
        proche = appel("/search/nearestVersion", corps)
        if brut:
            return {"version_canonique": canonique, "version_la_plus_proche": proche}
        titre = (proche or {}).get("title") or {}
        return alleger({
            "texte": titre.get("title"),
            "texte_id": texte_id.strip(),
            "date_demandee": jour,
            "version_en_vigueur": {"debut": (canonique or {}).get("dateDebut"),
                                   "fin": (canonique or {}).get("dateFin")},
            "version_la_plus_proche": {"debut": (titre.get("startDate") or "")[:10] or None,
                                       "fin": (titre.get("endDate") or "")[:10] or None},
            "section": (proche or {}).get("sectionTitle"),
        })

    # ------------------------------------------------------------------
    # Conventions collectives
    # ------------------------------------------------------------------

    @mcp.tool
    def bulletins_conventions_collectives(idcc: Optional[str] = None, titre: Optional[str] = None,
                                          publie_du: Optional[str] = None, publie_au: Optional[str] = None,
                                          page: int = 1, nombre: int = 10, brut: bool = False) -> Any:
        """
        Bulletins officiels des conventions collectives (BOCC) : avenants, accords de
        branche, adhésions, dénonciations publiés chaque semaine, les plus récents d'abord.
        Chaque bulletin liste ses textes (titre, date, IDCC) avec un lien_pdf Légifrance,
        et le lien_pdf du bulletin entier.

        Args:
            idcc: Optionnel : numéro IDCC d'une branche (ex. « 1486 »).
            titre: Optionnel : mots du titre des textes (ex. « prévoyance »).
            publie_du: Optionnel : date de publication minimale AAAA-MM-JJ.
            publie_au: Optionnel : date de publication maximale AAAA-MM-JJ.
            page: Page (commence à 1).
            nombre: Bulletins par page (max 100). Défaut : 10
        """
        corps: Dict[str, Any] = {"pageNumber": max(1, page), "pageSize": max(1, min(nombre, 100)),
                                 "sortValue": "BOCC_SORT_DESC"}
        if idcc and idcc.strip():
            m = re.fullmatch(r"(?i)(?:idcc\s*)?(\d{1,5})", idcc.strip())
            if not m:
                raise ToolError("idcc : numéro de branche en chiffres (ex. « 1486 »).")
            corps["idcc"] = m.group(1)
        if titre:
            corps["titre"] = titre
        du, au = _date(publie_du, "publie_du"), _date(publie_au, "publie_au")
        if du or au:
            corps["intervalPublication"] = f"{date_fr(du) or '01/01/1900'} > {date_fr(au) or '31/12/2999'}"
        r = appel("/list/boccsAndTexts", corps) or {}
        for bulletin in r.get("results") or []:
            _ajouter_lien_pdf(bulletin.get("globalBocc"), True)
            for t in bulletin.get("texts") or []:
                _ajouter_lien_pdf(t, False)
        return reponse(r, brut)

    @mcp.tool
    def accords_entreprise(entreprise: str, page: int = 1, nombre: int = 10, brut: bool = False) -> Any:
        """
        Accords d'entreprise déposés par une société (télétravail, salaires, temps de
        travail…), les plus pertinents d'abord, avec les raisons sociales et SIRET
        connus pour ce nom. Lire un accord avec consulter_legifrance(id ACCOTEXT).

        Args:
            entreprise: Nom de l'entreprise (ex. « Renault SAS ») ou numéro SIRET.
            page: Page (commence à 1).
            nombre: Accords par page (max 50). Défaut : 10
        """
        nom = (entreprise or "").strip()
        if not nom:
            raise ToolError("Indiquer le nom ou le SIRET de l'entreprise.")
        suggestions = (appel("/suggest/acco", {"searchText": nom}) or {}).get("results") or []
        vus, societes = set(), []
        for s in suggestions:
            cle = (s.get("siret"), (s.get("raisonSociale") or "").upper())
            if cle not in vus:
                vus.add(cle)
                societes.append({"siret": s.get("siret"), "raison_sociale": s.get("raisonSociale")})
        accords = aides.legi_rechercher(query=nom, fond="ACCO", field_type="RAISON_SOCIALE",
                                        search_type="EXACTE", page_number=max(1, page),
                                        page_size=max(1, min(nombre, 50)), clean=not brut)
        return {"societes_connues": societes[:20], "accords": accords if brut else _sans_mark(accords)}

    # ------------------------------------------------------------------
    # Journal officiel et tables
    # ------------------------------------------------------------------

    @mcp.tool
    def tables_annuelles(annee_fin: int, annee_debut: Optional[int] = None, brut: bool = False) -> Any:
        """
        Tables annuelles du Journal officiel (index analytique, chronologique, de
        correspondance…) pour une période : liste des fichiers PDF par année.

        Args:
            annee_fin: Dernière année (ex. 2016).
            annee_debut: Première année. Défaut : annee_fin.
        """
        debut = int(annee_fin if annee_debut is None else annee_debut)
        if debut > int(annee_fin):
            raise ToolError(f"annee_debut ({debut}) doit être inférieure ou égale à annee_fin ({int(annee_fin)}).")
        r = appel("/consult/getTables", {"startYear": debut, "endYear": int(annee_fin)})
        if brut:
            return r
        manquantes = (appel("/misc/yearsWithoutTable", methode="GET") or {}).get("lstYearDisabled") or []
        sortie = alleger(r or {})
        trous = [a for a in manquantes if debut <= a <= int(annee_fin)]
        if trous:
            sortie["annees_sans_table"] = trous
        if isinstance(sortie, dict) and not sortie.get("tables"):
            sortie["remarque"] = ("Aucune table trouvée pour ces années : Légifrance ne publie pas "
                                  "de tables annuelles pour toutes les années (essayer une période plus ancienne).")
        return sortie

    @mcp.tool
    def dates_sans_journal_officiel(annee: int) -> Any:
        """
        Jours d'une année où aucun Journal officiel n'est paru. Utile pour contrôler
        une date de publication ou un calcul de délai.

        Args:
            annee: Année (ex. 2024).
        """
        r = appel("/misc/datesWithoutJo", methode="GET") or {}
        jours = sorted({date_iso(ms) for ms in r.get("lstDateDisabled") or []})
        de_l_annee = [j for j in jours if isinstance(j, str) and j.startswith(f"{int(annee)}-")]
        return {"annee": int(annee), "nombre": len(de_l_annee), "jours_sans_jo": de_l_annee}

    # ------------------------------------------------------------------
    # Plan de classement de la jurisprudence
    # ------------------------------------------------------------------

    @mcp.tool
    def plan_classement_jurisprudence(recherche: Optional[str] = None, noeud_id: Optional[str] = None,
                                      niveau: int = 0, page: int = 1, brut: bool = False) -> Any:
        """
        Plan de classement thématique de la jurisprudence de la Cour de cassation
        (ex. « cassation civile > BAIL COMMERCIAL > Renouvellement… »). Sans argument :
        les rubriques de premier niveau. Avec recherche : les rubriques qui contiennent
        ces mots. Avec noeud_id et niveau : les sous-rubriques d'une rubrique. Une
        rubrique finale (feuille) donne une décision (idJuritext, à lire avec consulter_legifrance).

        Args:
            recherche: Mots à chercher dans les intitulés (ex. « bail commercial »).
            noeud_id: Identifiant JURINOME d'une rubrique dont on veut les sous-rubriques.
            niveau: Niveau des sous-rubriques voulues (niveau de la rubrique + 1). Défaut : 0
            page: Page (commence à 1).
        """
        corps: Dict[str, Any] = {"fond": "juri", "page": max(1, page)}
        if recherche:
            corps.update(libelle=recherche, searchSuggest=True, searchByNiveau=False)
        else:
            corps.update(niveau=max(0, niveau), searchByNiveau=True, searchSuggest=False)
            if noeud_id:
                corps["id"] = noeud_id.strip()
        r = appel("/consult/getJuriPlanClassement", corps)
        if brut:
            return r
        lignes = [{k: v for k, v in (("id", e.get("id")), ("intitule", e.get("libelleNiveau")),
                                     ("chemin", e.get("libelleArbo")), ("niveau", e.get("niveau")),
                                     ("feuille", e.get("feuille")), ("decision_id", e.get("idJuritext")),
                                     ("decision", e.get("titreJuritext"))) if v not in (None, "")}
                  for e in (r or {}).get("listPlanClassementJuri") or []]
        return _sans_mark({"total": (r or {}).get("totalNbResult"), "rubriques": lignes})
