# -*- coding: utf-8 -*-
"""
Outils Judilibre complémentaires : veille (export par lots), historique des
publications, et fonctions utilisées par consulter_decision_judilibre (documents
joints aux arrêts, recherche par numéro de pourvoi, RG ou ECLI). Fonctions décrites dans le catalogue officiel
JUDILIBRE-public (dépôt Cour-de-cassation/judilibre-search), testées en réel
le 16/12/2026.
"""

import re
from typing import Any, Dict, List, Optional

from fastmcp.exceptions import ToolError

from nettoyage import ajouter_liens_judilibre
from outils_communs import liste as _liste, verifier_date as _date

# Libellés officiels (GET /taxonomy?id=filetype), repris pour éviter un appel.
TYPES_DOCUMENTS = {
    "prep_rapp": "Rapport du conseiller",
    "prep_raco": "Rapport complémentaire du conseiller",
    "prep_avpg": "Avis du procureur général",
    "prep_avis": "Avis de l'avocat général",
    "prep_oral": "Avis oral de l'avocat général",
    "prep_avco": "Avis complémentaire de l'avocat général",
    "comm_comm": "Communiqué",
    "comm_note": "Note explicative",
    "comm_nora": "Notice au rapport annuel",
    "comm_lett": "Lettre de chambre",
    "comm_trad": "Arrêt traduit",
    "datt_deci": "Décision avec graphiques",
    "datt_grph": "Graphique",
}
CHAMPS_RESUME = ("id", "jurisdiction", "chamber", "formation", "number", "ecli", "decision_date",
                 "solution", "publication", "themes", "summary", "location", "particularInterest")


def documents(fichiers: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    return [{k: v for k, v in (("type", TYPES_DOCUMENTS.get(f.get("type"), f.get("type"))),
                               ("date", f.get("date")), ("nom", f.get("name")),
                               ("taille", f.get("size")), ("lien", f.get("url") or f.get("rawUrl")))
             if v} for f in fichiers or []]


def _resume(d: Dict[str, Any]) -> Dict[str, Any]:
    r = {k: d[k] for k in CHAMPS_RESUME if d.get(k) not in (None, "", [], False)}
    if d.get("files"):
        r["documents"] = documents(d["files"])
    return ajouter_liens_judilibre(r)


def _numero(n: str) -> str:
    """« 21-19900 », « 21 19.900 », « 2119900 » -> « 21-19.900 » (pourvoi en cassation)."""
    chiffres = re.sub(r"\D", "", n)
    if len(chiffres) == 7 and "/" not in n and not n.upper().startswith("ECLI"):
        return f"{chiffres[:2]}-{chiffres[2:4]}.{chiffres[4:]}"
    return n.strip()


ID_JUDILIBRE = re.compile(r"^[0-9a-f]{24}$")


def chercher_par_numero(api: Any, numero: str, juridiction: Optional[str] = None) -> Dict[str, Any]:
    """Décisions qui portent exactement ce numéro de pourvoi, ce numéro RG ou cet ECLI."""
    cible = _numero(numero or "")
    if not cible:
        raise ToolError("Indiquer un identifiant Judilibre, un numéro de pourvoi, un numéro RG ou un ECLI.")
    params: Dict[str, Any] = {"query": cible, "page_size": 10, "operator": "exact"}
    if juridiction:
        params["jurisdiction"] = _liste(juridiction)
    r = api.get_json("/search", params=params) or {}
    norm = lambda s: re.sub(r"[^0-9a-z]", "", (s or "").lower())
    exacts = [d for d in r.get("results") or []
              if norm(cible) in [norm(x) for x in (d.get("numbers") or [d.get("number")])]
              or norm(cible) == norm(d.get("ecli"))]
    if not exacts:
        return {"numero_cherche": cible, "trouve": False,
                "remarque": "Aucune décision ne porte exactement ce numéro dans Judilibre.",
                "resultats_proches": [_resume(d) for d in (r.get("results") or [])[:5]]}
    return {"numero_cherche": cible, "trouve": True, "decisions": [_resume(d) for d in exacts]}


def enregistrer(mcp, aides) -> None:
    """Déclare les outils de ce module sur le serveur MCP."""

    def get(chemin: str, params: Dict[str, Any]) -> Any:
        api = aides.judi()
        try:
            return api.get_json(chemin, params=params)
        except ToolError:
            raise
        except Exception as e:
            aides.logger.error(f"Judilibre {chemin} : {e}")
            raise ToolError(f"Erreur Judilibre : {e}") from e

    @mcp.tool
    def veille_jurisprudence(depuis: str, jusqu_au: Optional[str] = None, juridiction: str = "cc",
                             chambre: Optional[str] = None, publication: Optional[str] = None,
                             solution: Optional[str] = None, theme: Optional[str] = None,
                             date_de: str = "creation", seulement_avec_documents: bool = False,
                             lot: int = 0, nombre: int = 50) -> Any:
        """
        Veille : décisions ajoutées (ou modifiées) dans Judilibre sur une période,
        les plus récentes d'abord, en version abrégée (sommaire, solution, chambre,
        documents joints). Ex. tous les arrêts publiés au Bulletin depuis lundi.
        Lire ensuite une décision avec consulter_decision_judilibre(id).

        Args:
            depuis: Date de début AAAA-MM-JJ.
            jusqu_au: Date de fin AAAA-MM-JJ. Défaut : aujourd'hui.
            juridiction: cc (Cour de cassation), ca, tj, tcom, séparés par des virgules. Défaut : cc
            chambre: Optionnel : pl, mi, civ1, civ2, civ3, comm, soc, cr… (virgules).
            publication: Optionnel : b (Bulletin), r (Rapport), l (Lettre de chambre), c (communiqué), n (non publié).
            solution: Optionnel : cassation, rejet, annulation, avis… (virgules).
            theme: Optionnel : matière (voir obtenir_taxonomie_judilibre("theme")).
            date_de: creation (date de mise en ligne) ou update (dernière modification). Défaut : creation
            seulement_avec_documents: Ne garder que les décisions avec rapport, avis ou communiqué. Défaut : False
            lot: Numéro du lot (commence à 0), pour la suite des résultats.
            nombre: Décisions par lot (max 1000). Défaut : 50
        """
        debut = _date(depuis, "depuis")
        if not debut:
            raise ToolError("Indiquer la date de début (depuis, AAAA-MM-JJ).")
        if date_de not in ("creation", "update"):
            raise ToolError("date_de doit valoir creation ou update.")
        params: Dict[str, Any] = {"date_start": debut, "date_type": date_de, "abridged": "true",
                                  "order": "desc", "batch": max(0, lot),
                                  "batch_size": max(1, min(nombre, 1000))}
        fin = _date(jusqu_au, "jusqu_au")
        if fin:
            params["date_end"] = fin
        for cle, val in (("jurisdiction", juridiction), ("chamber", chambre), ("publication", publication),
                         ("solution", solution), ("theme", theme)):
            if val:
                params[cle] = _liste(val)
        r = get("/export", params) or {}
        decisions = [_resume(d) for d in r.get("results") or []]
        if seulement_avec_documents:
            decisions = [d for d in decisions if d.get("documents")]
        filtres = {"juridiction": juridiction}
        for nom, val in (("chambre", chambre), ("publication", publication), ("solution", solution),
                         ("theme", theme)):
            if val:
                filtres[nom] = val
        if seulement_avec_documents:
            filtres["seulement_avec_documents"] = True
        return {"filtres_appliques": {"periode": f"{debut} au {fin or 'aujourd hui'}", "date_de": date_de,
                                      "filtres": filtres},
                "total": r.get("total"), "lot": r.get("batch"),
                "lot_suivant": ((r.get("batch") or 0) + 1) if r.get("next_batch") else None,
                "decisions": decisions}

    @mcp.tool
    def historique_publications_judilibre(depuis: str, nombre: int = 100,
                                          a_partir_de_id: Optional[str] = None,
                                          action: Optional[str] = None) -> Any:
        """
        Journal des opérations sur la base Judilibre depuis une date : décisions
        ajoutées (created), modifiées (updated) ou retirées (deleted). Utile pour savoir
        si une décision citée a été retirée ou corrigée.

        Args:
            depuis: Date de début AAAA-MM-JJ.
            nombre: Opérations par page (10 à 500). Défaut : 100
            a_partir_de_id: Pour la page suivante : valeur « suite » de la réponse précédente.
            action: Optionnel : ne garder que created, updated ou deleted.
        """
        jour = _date(depuis, "depuis")
        if not jour:
            raise ToolError("Indiquer la date de début (depuis, AAAA-MM-JJ).")
        if action is not None and action.strip():
            action = action.strip().lower()
            if action not in ("created", "updated", "deleted"):
                raise ToolError("action : created, updated ou deleted.")
        else:
            action = None
        params: Dict[str, Any] = {"date": jour, "page_size": max(10, min(nombre, 500))}
        if a_partir_de_id:
            params["from_id"] = a_partir_de_id.strip()
        r = get("/transactionalhistory", params) or {}
        toutes = r.get("transactions") or []
        ops = toutes
        compte: Dict[str, int] = {}
        for o in ops:
            compte[o.get("action")] = compte.get(o.get("action"), 0) + 1
        if action:
            ops = [o for o in ops if o.get("action") == action]
        return {"total": r.get("total"), "par_action_sur_cette_page": compte,
                "suite": toutes[-1].get("id") if len(toutes) >= params["page_size"] else None,
                "operations": ops}
