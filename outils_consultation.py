# -*- coding: utf-8 -*-
"""
Lecture d'un document Légifrance à partir de n'importe quelle référence :
NOR, adresse ELI, numéro de circulaire, dossier législatif (JORFDOLE), compte
rendu de débat (fichier .pdf), convention collective (KALICONT, KALIARTI,
KALISCTA) ou ancien identifiant. Utilisé par consulter_legifrance, qui traite
lui-même les identifiants Légifrance ordinaires (LEGIARTI, JURITEXT…).
"""

import re
from typing import Any, Callable, Optional

from fastmcp.exceptions import ToolError

from nettoyage import alleger
from outils_communs import trouver
from outils_plus import reponse

# Identifiants Légifrance ordinaires, lus par LegifranceAPI.consulter.
IDENTIFIANT_ORDINAIRE = re.compile(r"^(LEGI|JORF|KALI|JURI|CETA|CONS|JUFI|CNIL|ACCO)[A-Z]{4}\d+(_\d{2}-\d{2}-\d{4})?$")
NOR = re.compile(r"^[A-Z]{4}\d{7}[A-Z]$")
LIMITE_DEBAT = 30000

Appel = Callable[..., Any]


def _eli(appel: Appel, ident: str, brut: bool) -> Any:
    chemin = ident[ident.index("/eli/"):]
    if "/article" in chemin:
        return reponse(appel("/consult/getArticleWithIdEliOrAlias", {"idEliOrAlias": chemin}), brut)
    return reponse(appel("/consult/eliAndAliasRedirectionTexte", {"idEliOrAlias": chemin}), brut)


def _element_convention(appel: Appel, ident: str, brut: bool) -> Any:
    chemin = "/consult/kaliArticle" if ident.startswith("KALIARTI") else "/consult/kaliSection"
    r = appel(chemin, {"id": ident}) or {}
    # Même extraction en brut (l'élément n'est alors pas allégé) : ne pas lire toute la convention.
    element = trouver(r.get("sections") or r.get("articles") or r, ident)
    if element is None:
        raise ToolError(f"{ident} introuvable dans la convention renvoyée par Légifrance.")
    return reponse({"convention": r.get("title"), "convention_id": r.get("id"),
                     "etat_convention": r.get("jurisState"), "element": element}, brut)


def _debat(appel: Appel, ident: str, brut: bool) -> Any:
    brute = appel("/consult/debat", {"id": ident})
    if brut:
        return brute
    debat = dict((brute or {}).get("debat") or {})
    texte = ((debat.pop("attachment", None) or {}).get("content")) or ""
    debat.pop("data", None)  # copie du PDF encodée en base64 : inutile et très lourde
    resultat = alleger(debat) or {}
    resultat["texte"] = texte[:LIMITE_DEBAT]
    if len(texte) > LIMITE_DEBAT:
        resultat["avertissement"] = (f"Texte coupé : {LIMITE_DEBAT} caractères affichés sur {len(texte)}. "
                                     "Pour tout lire : rappeler avec debut=0, puis debut=suite.")
    return resultat


def _ancien_id(appel: Appel, ident: str, brut: bool) -> Any:
    fonds = "CNIL" if ident.upper().startswith("MCN") else ("JURI" if re.search(r"\d", ident) else "CODE")
    chemins = {"JURI": "/consult/getJuriWithAncienId", "CNIL": "/consult/getCnilWithAncienId",
               "CODE": "/consult/getCodeWithAncienId"}
    r = appel(chemins[fonds], {"ancienId": ident}) or {}
    if brut:
        return r
    if fonds == "CODE":
        if not r.get("id"):
            raise ToolError(f"Référence non reconnue : {ident}. Formes acceptées : identifiant Légifrance "
                            "(LEGIARTI…, JURITEXT…), NOR, adresse ELI, numéro de circulaire, JORFDOLE, "
                            "fichier de débat (.pdf) ou ancien identifiant.")
        return {"ancien_id": ident, "id": r.get("id"), "titre": r.get("title"),
                "etat": r.get("jurisState"), "derniere_modification": r.get("modifDate")}
    if not r.get("text"):
        raise ToolError(f"Rien trouvé pour l'ancien identifiant {ident} (fonds {fonds}).")
    return reponse(r, False)


def consulter_reference(appel: Appel, ident: str, brut: bool = False) -> Optional[Any]:
    """Lit une référence particulière. Renvoie None pour un identifiant Légifrance ordinaire."""
    majuscules = ident.upper()
    if "/eli/" in ident:
        return _eli(appel, ident, brut)
    if NOR.match(majuscules):
        return reponse(appel("/consult/getJoWithNor", {"nor": majuscules}), brut)
    if ident.isdigit():
        return reponse(appel("/consult/circulaire", {"id": ident}), brut)
    if majuscules.startswith("JORFDOLE"):
        return reponse(appel("/consult/dossierLegislatif", {"id": majuscules}), brut)
    if majuscules.endswith(".PDF"):
        return _debat(appel, ident, brut)
    if majuscules.startswith(("KALIARTI", "KALISCTA")):
        return _element_convention(appel, majuscules, brut)
    if majuscules.startswith("KALICONT"):
        return reponse(appel("/consult/kaliCont", {"id": majuscules}), brut)
    if IDENTIFIANT_ORDINAIRE.match(majuscules):
        return None
    return _ancien_id(appel, ident, brut)
