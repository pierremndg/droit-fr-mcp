# -*- coding: utf-8 -*-
"""
Tris, facettes (filtres) et champs acceptés par la recherche Légifrance, fonds par fonds.

Source : tableau officiel de la DILA « Description des tris et filtres de l'API »
(valeurs reprises telles quelles ; vérifiées en réel le 16/12/2026 pour les tris).
Une valeur de tri inconnue est ignorée en silence par Légifrance (résultats par
pertinence) et une facette inconnue provoque une erreur 500 : d'où la vérification
faite ici avant l'envoi.
"""

import datetime
from typing import Any, Dict, List, Optional, Tuple

_LODA_TRIS = ("PERTINENCE", "SIGNATURE_DATE_DESC", "SIGNATURE_DATE_ASC",
              "PUBLICATION_DATE_DESC", "PUBLICATION_DATE_ASC")
_JURIS_TRIS = ("PERTINENCE", "DATE_DESC", "DATE_ASC")

TRIS_PAR_FOND: Dict[str, Tuple[str, ...]] = {
    "ALL": ("PERTINENCE",),
    "CODE_DATE": ("PERTINENCE",),
    "CODE_ETAT": ("PERTINENCE",),
    "JORF": _LODA_TRIS,
    "LODA_DATE": _LODA_TRIS,
    "LODA_ETAT": _LODA_TRIS,
    "CIRC": ("PERTINENCE", "SIGNATURE_DATE_DESC", "SIGNATURE_DATE_ASC", "PUBLI_DATE_DESC", "PUBLI_DATE_ASC"),
    "CONSTIT": _JURIS_TRIS,
    "CETAT": _JURIS_TRIS,
    "JURI": _JURIS_TRIS,
    "JUFI": _JURIS_TRIS,
    "ACCO": _JURIS_TRIS,
    "KALI": ("PERTINENCE", "MODIFICATION_DATE_DESC", "SIGNATURE_DATE_DESC", "SIGNATURE_DATE_ASC"),
    "CNIL": ("PERTINENCE", "DATE_DECISION_DESC", "DATE_DECISION_ASC"),
}

# Tri par date « principal » de chaque fonds (racine, sans _DESC / _ASC).
DATE_PRINCIPALE = {
    **dict.fromkeys(("JORF", "LODA_DATE", "LODA_ETAT"), "PUBLICATION_DATE"),
    "CIRC": "PUBLI_DATE",
    **dict.fromkeys(("CONSTIT", "CETAT", "JURI", "JUFI", "ACCO"), "DATE"),
    "KALI": "SIGNATURE_DATE",
    "CNIL": "DATE_DECISION",
}

_LODA_FACETTES = ("NATURE", "TEXT_NATURE", "DATE_SIGNATURE", "TEXT_DATE_SIGNATURE", "DATE_PUBLICATION",
                  "TEXT_DATE_PUBLICATION", "ARTICLE_LEGAL_STATUS", "TEXT_LEGAL_STATUS", "NOR",
                  "NUM_TEXTE", "NUM_ARTICLE", "DATE_VERSION")
_CODE_FACETTES = ("ARTICLE_LEGAL_STATUS", "TEXT_LEGAL_STATUS", "DATE_VERSION", "NOM_CODE",
                  "TEXT_NOM_CODE", "NUM_ARTICLE")

FACETTES_PAR_FOND: Dict[str, Tuple[str, ...]] = {
    "ALL": ("FOND",),
    "CODE_DATE": _CODE_FACETTES,
    "CODE_ETAT": _CODE_FACETTES,
    "LODA_DATE": _LODA_FACETTES,
    "LODA_ETAT": _LODA_FACETTES,
    "JORF": ("NATURE", "DATE_SIGNATURE", "DATE_PUBLICATION", "MINISTERE", "EMETTEUR", "NOR",
             "NUM_TEXTE", "NUM_ARTICLE", "DECORATION", "DELEGATION"),
    "CIRC": ("DATE_MEL", "DATE_SIGNATURE", "DATE_MEA", "OPPOSABILITE", "DOMAINE", "MIN_DEPOSANT",
             "MIN_CONCERNE", "MOTS_CLEFS", "NUMERO_INTERNE", "NOR", "REF_PUBLI"),
    "CONSTIT": ("NATURE_CONSTIT", "NATURE_NORME_AUTRE", "SOLUTION_CONSTIT", "TITRE_DEFEREE", "NUM_LOI",
                "DATE_LOI", "TYPE_DECISION", "SOLUTION_ELECT", "NATURE_AUTRE", "SOLUTION_AUTRE",
                "DATE_DECISION", "NUMERO_DECISION", "NOR"),
    "CETAT": ("JURIDICTION_NATURE", "DATE_DECISION", "DATE_VERSEMENT", "PUBLICATION_RECUEIL",
              "NUMERO_DECISION", "ECLI"),
    "JURI": ("JURIDICTION_JUDICIAIRE", "CASSATION_TYPE_PUBLICATION_BULLETIN", "NUM_BULLETIN",
             "ANNEE_BULLETIN", "CASSATION_NATURE_DECISION", "CASSATION_FORMATION",
             "CASSATION_DECISION_ATTAQUEE", "LIEU_DECISION", "DATE_DECISION_ATTAQUEE",
             "APPEL_SIEGE_APPEL", "PREMIER_DEGRE_TYPE_JURIDICTION", "PREMIER_DEGRE_SIEGE",
             "DATE_DECISION", "NUM_AFFAIRE", "ECLI"),
    "JUFI": ("PUBLICATION_RECUEIL", "JURIDICTION_NATURE", "DATE_DECISION", "NUMERO_DECISION"),
    "KALI": ("LEGAL_STATUS", "ARTICLE_LEGAL_STATUS", "ACTIVITE", "ARTICLE_QUESTION_USUELLE",
             "DATE_SIGNATURE", "DATE_PUBLICATION", "NATURE_TEXTE_CITE", "NUM_TEXTE_CITE",
             "DATE_PUBLI_TEXTE_CITE", "NOM_CODE_CITE", "NUM_ARTICLE_CODE_CITE", "IDCC", "NOR",
             "CODE_NAF_OU_APE", "NUMERO_BO", "ARTICLE_NUMERO"),
    "ACCO": ("THEME", "SIGNATAIRE", "DATE_SIGNATURE", "ACTIVITE_PRINCIPALE", "CODE_APE", "IDCC",
             "VILLE", "CODE_POSTAL", "DATE_DIFFUSION", "SIRET_RAISON_SOCIALE"),
    "CNIL": ("TYPE", "NATURE_DELIB", "DATE_DELIB", "NUMERO_DELIB", "NOR"),
}

_LODA_CHAMPS = ("ALL", "TITLE", "NOR", "NUM", "NUM_ARTICLE", "ARTICLE", "VISA", "NOTICE",
                "VISA_NOTICE", "TRAVAUX_PREP", "SIGNATURE", "NOTA")
_CODE_CHAMPS = ("ALL", "TITLE", "TABLE", "NUM_ARTICLE", "ARTICLE")
CHAMPS_PAR_FOND: Dict[str, Tuple[str, ...]] = {
    "ALL": ("ALL", "TITLE"),
    "CODE_DATE": _CODE_CHAMPS, "CODE_ETAT": _CODE_CHAMPS,
    "JORF": _LODA_CHAMPS, "LODA_DATE": _LODA_CHAMPS, "LODA_ETAT": _LODA_CHAMPS,
    "CIRC": ("ALL", "TITLE", "NOR", "RESUME_CIRC", "TEXTE_REF"),
    "CONSTIT": ("ALL", "TITLE", "NUM_DEC", "TEXTE"),
    "CETAT": ("ALL", "TITLE", "NUM_DEC", "ABSTRATS", "TEXTE", "RESUMES"),
    "JURI": ("ALL", "TITLE", "ABSTRATS", "NUM_AFFAIRE", "TEXTE", "RESUMES"),
    "JUFI": ("ALL", "TITLE", "NUM_DEC", "ABSTRATS", "TEXTE"),
    "KALI": ("ALL", "TITLE", "IDCC", "MOTS_CLES", "ARTICLE"),
    "ACCO": ("ALL", "TITLE", "RAISON_SOCIALE", "IDCC"),
    "CNIL": ("ALL", "TITLE", "NOR", "TEXTE", "NUM_DELIB"),
}


def normaliser_tri(fond: str, tri: Optional[str]) -> Tuple[str, Optional[str]]:
    """
    Renvoie (tri accepté par ce fonds, remarque éventuelle).

    Un tri par date d'un autre fonds (ex. DATE_PUBLI_DESC, DATE_DESC) est converti
    vers le tri par date de ce fonds, dans le même sens. Lève ValueError si le tri
    n'a pas de sens reconnaissable.
    """
    fond = fond or "ALL"
    tri = (tri or "PERTINENCE").strip().upper()
    valides = TRIS_PAR_FOND.get(fond, ("PERTINENCE",))
    if tri in valides:
        return tri, None
    sens = "DESC" if tri.endswith("_DESC") else "ASC" if tri.endswith("_ASC") else None
    if sens is None:
        raise ValueError(f"Tri « {tri} » inconnu pour le fonds {fond}. Valeurs possibles : {', '.join(valides)}")
    racine = DATE_PRINCIPALE.get(fond)
    if racine and f"{racine}_{sens}" in valides:
        return f"{racine}_{sens}", f"Tri « {tri} » converti en {racine}_{sens} (valeur propre au fonds {fond})."
    if racine and f"{racine}_DESC" in valides:
        return f"{racine}_DESC", (f"Le fonds {fond} ne propose pas de tri par date croissante : "
                                  f"tri {racine}_DESC (du plus récent au plus ancien) utilisé.")
    return "PERTINENCE", f"Le fonds {fond} ne se trie que par pertinence : tri « {tri} » remplacé par PERTINENCE."


def _date_iso(valeur: Any, nom: str) -> str:
    texte = str(valeur or "").strip()
    erreur = ValueError(f"Date « {valeur} » invalide pour {nom} : format AAAA-MM-JJ attendu.")
    if len(texte) != 10 or texte[4] != "-" or texte[7] != "-" or not texte.replace("-", "").isdigit():
        raise erreur
    try:
        datetime.date.fromisoformat(texte)
    except ValueError:
        raise erreur from None
    return texte


def construire_filtres(fond: str, filtres: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Transforme {facette: valeurs} en filtres Légifrance, après vérification du nom
    de chaque facette pour ce fonds. Valeurs : une liste (ou une seule valeur) ;
    pour une période {"debut": "AAAA-MM-JJ", "fin": "AAAA-MM-JJ"} (fin facultative) ;
    pour des sous-valeurs {valeur: [sous-valeurs]}, ex. {"COURS_APPEL": ["Nantes"]}.

    Les valeurs partent toujours aussi dans « multiValeurs » (schéma officiel
    FiltreDTO) : sans lui, JURIDICTION_NATURE provoque une erreur 500 (vérifié le
    16/12/2026) ; il est sans effet sur les autres filtres.
    """
    fond = fond or "ALL"
    valides = FACETTES_PAR_FOND.get(fond, ())
    sortie: List[Dict[str, Any]] = []
    for facette, valeurs in (filtres or {}).items():
        nom = str(facette).strip().upper()
        if nom not in valides:
            raise ValueError(f"Filtre « {facette} » inconnu pour le fonds {fond}. "
                             f"Filtres possibles : {', '.join(valides) or 'aucun'}")
        if isinstance(valeurs, dict) and not {"debut", "fin", "start", "end"} & set(valeurs):
            sous = {str(k).strip(): ([str(x) for x in v] if isinstance(v, (list, tuple)) else [str(v)] if v else [])
                    for k, v in valeurs.items() if str(k).strip()}
            if not sous:
                raise ValueError(f"Filtre {nom} : aucune valeur indiquée.")
            sortie.append({"facette": nom, "valeurs": list(sous), "multiValeurs": sous})
        elif isinstance(valeurs, dict):
            debut = valeurs.get("debut") or valeurs.get("start")
            fin = valeurs.get("fin") or valeurs.get("end")
            if not debut:
                raise ValueError(f"Filtre {nom} : indiquer au moins {{\"debut\": \"AAAA-MM-JJ\"}}.")
            dates = {"start": _date_iso(debut, nom)}
            if fin:
                dates["end"] = _date_iso(fin, nom)
            sortie.append({"facette": nom, "dates": dates})
        else:
            liste = valeurs if isinstance(valeurs, (list, tuple)) else [valeurs]
            liste = [str(v).strip() for v in liste if str(v).strip()]
            if not liste:
                raise ValueError(f"Filtre {nom} : aucune valeur indiquée.")
            sortie.append({"facette": nom, "valeurs": liste, "multiValeurs": {v: [] for v in liste}})
    return sortie


def facettes_compactes(reponse: Any) -> Dict[str, Dict[str, int]]:
    """Valeurs proposées par Légifrance pour chaque filtre, avec leur nombre de résultats (non nuls)."""
    sortie: Dict[str, Dict[str, int]] = {}
    for f in (reponse or {}).get("facets") or []:
        valeurs = {k: v for k, v in (f.get("values") or {}).items() if v}
        if f.get("facetElem") and valeurs:
            sortie[f["facetElem"]] = valeurs
    return sortie


def description_par_fond() -> Dict[str, Dict[str, List[str]]]:
    """Pour options_recherche : tris, filtres et champs de chaque fonds."""
    return {fond: {"tris": list(TRIS_PAR_FOND[fond]), "filtres": list(FACETTES_PAR_FOND[fond]),
                   "champs": list(CHAMPS_PAR_FOND[fond])} for fond in TRIS_PAR_FOND}
