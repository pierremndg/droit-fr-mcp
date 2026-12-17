# -*- coding: utf-8 -*-
"""Petites fonctions partagées par les modules d'outils (listes, dates, texte)."""

import re
import unicodedata
from datetime import date as _Jour
from typing import Any, Dict, List, Optional

from fastmcp.exceptions import ToolError


def liste(texte: Optional[str]) -> Optional[List[str]]:
    """« b, r » -> ["b", "r"] ; vide -> None."""
    if not texte:
        return None
    valeurs = [v.strip() for v in str(texte).split(",") if v.strip()]
    return valeurs or None


def verifier_date(texte: Optional[str], nom: str) -> Optional[str]:
    """Vérifie une date AAAA-MM-JJ et la renvoie telle quelle ; vide -> None."""
    if not texte:
        return None
    try:
        return _Jour.fromisoformat(texte.strip()).isoformat()
    except ValueError:
        raise ToolError(f"{nom} doit être une date au format AAAA-MM-JJ (reçu : {texte}).")


def date_fr(iso: Optional[str]) -> Optional[str]:
    """2020-01-31 -> 31/01/2020 (format attendu par certaines listes) ; vide -> None."""
    if not iso:
        return None
    a, m, j = iso.split("-")
    return f"{j}/{m}/{a}"


def normaliser(t: str, apostrophe: Optional[str] = None) -> str:
    """
    Minuscules, sans accents, espaces simples (pour comparer des titres).
    Apostrophes : par défaut « ’ » devient « ' » ; avec apostrophe=" " (ou autre texte),
    « ' » et « ’ » sont tous deux remplacés par ce texte.
    """
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).casefold()
    if apostrophe is None:
        t = t.replace("’", "'")
    else:
        t = t.replace("'", apostrophe).replace("’", apostrophe)
    return " ".join(t.split())


def normaliser_numero(numero: str) -> str:
    """« L. 1234-1 » ou « L.1234-1 » -> « L1234-1 » (forme utilisée par Légifrance)."""
    n = " ".join((numero or "").replace("–", "-").split())
    n = re.sub(r"^([LRDAO])\s*\.?\s*\*?\s*(\d)", r"\1\2", n, flags=re.I)
    return n[:1].upper() + n[1:] if n[:1].isalpha() else n


def trouver(noeud: Any, cible: str) -> Optional[Dict[str, Any]]:
    """Cherche dans l'arbre JSON l'objet dont l'id (ou le cid) vaut cible."""
    if isinstance(noeud, dict):
        if cible in (noeud.get("id"), noeud.get("cid")):
            return noeud
        for v in noeud.values():
            r = trouver(v, cible)
            if r is not None:
                return r
    elif isinstance(noeud, list):
        for v in noeud:
            r = trouver(v, cible)
            if r is not None:
                return r
    return None


PORTEE_CITATION = (
    "Ces textes sont seulement cités dans l'article. Une citation ne dit pas quel lien l'article a avec eux "
    "(application, renvoi, transposition, modification...) : ne pas en conclure plus que ce qui est écrit."
)
