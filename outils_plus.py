# -*- coding: utf-8 -*-
"""
Outils supplémentaires du serveur droit-fr-mcp.

Chaque outil s'appuie sur une fonction de
l'API Légifrance ou Judilibre décrite dans la documentation officielle
(fichier Légifrance.json), ou combine plusieurs appels (citations, versions,
article + jurisprudence). Tous passent par piste_http : mémoire partagée,
rythme et coupe-circuit de quota s'appliquent.
"""

import identifiants
import json
import re
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional

from fastmcp.exceptions import ToolError

from nettoyage import ajouter_tous_liens, alleger, plan
from outils_communs import normaliser as _norm, normaliser_numero

TAILLE_MAX = 120_000
MAX_CITATIONS = 15

ABREVIATIONS_CODES = {
    "c. civ": "Code civil",
    "c civ": "Code civil",
    "c. trav": "Code du travail",
    "c trav": "Code du travail",
    "c. com": "Code de commerce",
    "c com": "Code de commerce",
    "c. pen": "Code pénal",
    "c pen": "Code pénal",
    "c. consom": "Code de la consommation",
    "c. assur": "Code des assurances",
    "c. urb": "Code de l'urbanisme",
    "c. env": "Code de l'environnement",
    "c. pr. civ": "Code de procédure civile",
    "c. pr. pen": "Code de procédure pénale",
    "c. mon. fin": "Code monétaire et financier",
    "cpc": "Code de procédure civile",
    "cpp": "Code de procédure pénale",
    "css": "Code de la sécurité sociale",
    "c. sec. soc": "Code de la sécurité sociale",
    "c. secu": "Code de la sécurité sociale",
    "cgi": "Code général des impôts",
    "cgct": "Code général des collectivités territoriales",
    "cja": "Code de justice administrative",
    "cesa": "Code de l'entrée et du séjour des étrangers et du droit d'asile",
}

_NUM = r"(?:[LRDAO]\s?\.?\s?\*?\s?)?\d+(?:\s?[-–]\s?\d+)*(?:\s(?:bis|ter|quater|quinquies))?"
REF = re.compile(
    r"\b(?:articles?|art\.)\s+(" + _NUM + r"(?:\s*(?:,|et|à|ou)\s*" + _NUM + r")*)"
    r"\s*,?\s+(?:(?:du|de\s+la|de\s+l['’])\s*)?(?=(.{0,90}))",
    re.I,
)
NUM_SEUL = re.compile(_NUM, re.I)


def reponse(x: Any, brut: bool) -> Any:
    """Réponse d'un outil : brute si brut, sinon allégée (ou, trop longue, remplacée par son plan)."""
    if brut:
        return x
    x = ajouter_tous_liens(alleger(x))
    taille = len(json.dumps(x, ensure_ascii=False, default=str))
    if taille > TAILLE_MAX:
        return {
            "avertissement": (
                f"Réponse trop longue ({taille} caractères) : voici son plan. "
                "Consulter ensuite l'élément voulu par son id."
            ),
            "plan": plan(x),
        }
    return x




def numero_visa(num: str) -> str:
    """L1234-1 -> « L. 1234-1 » (forme des visas de la Cour de cassation)."""
    return re.sub(r"^([LRDAO])(\d)", r"\1. \2", num)


MAX_PLAGE = 10  # au plus 10 articles ajoutés pour une plage « X à Y »


def _numeros_avec_plages(groupe: str) -> List[str]:
    """Numéros d'une liste d'articles ; une plage « L. 137-2 à L. 137-4 » ajoute les numéros entre les deux."""
    sortie: List[str] = []
    precedent = None
    for m in NUM_SEUL.finditer(groupe):
        brut = m.group(0).strip()
        if precedent is not None and re.fullmatch(r"\s*à\s*", groupe[precedent.end():m.start()], re.I):
            a = re.fullmatch(r"([LRDAO]?\s?\.?\s?\*?\s?\d+-)(\d+)", re.sub(r"\s?[-–]\s?", "-", precedent.group(0).strip()))
            b = re.fullmatch(r"([LRDAO]?\s?\.?\s?\*?\s?\d+-)(\d+)", re.sub(r"\s?[-–]\s?", "-", brut))
            if a and b and a.group(1) == b.group(1):
                bas, haut = int(a.group(2)), int(b.group(2))
                if 1 < haut - bas <= MAX_PLAGE + 1:
                    sortie.extend(f"{a.group(1)}{i}" for i in range(bas + 1, haut))
        sortie.append(brut)
        precedent = m
    return sortie


LOI_NUM = re.compile(
    r"\b(loi organique|loi|ordonnance|décret|decret)\s+(?:n°|no|n\s?°)\s*(\d{2,4}-\d+)"
    r"(?:\s+du\s+(\d{1,2}(?:er)?\s+[a-zéèêûô]+\s+\d{4}))?",
    re.I,
)


def extraire_textes_numerotes(texte: str) -> List[Dict[str, str]]:
    """Repère « loi / ordonnance / décret n° AAAA-NNN du … » dans un texte."""
    vus, sortie = set(), []
    for m in LOI_NUM.finditer(texte or ""):
        nature = m.group(1).lower().replace("decret", "décret")
        cle = (nature, m.group(2))
        if cle in vus:
            continue
        vus.add(cle)
        ligne = {"citation": m.group(0).strip()[:100], "nature": nature, "numero": m.group(2)}
        if m.group(3):
            ligne["date"] = m.group(3)
        sortie.append(ligne)
    return sortie


def extraire_citations(texte: str, titres_codes: List[str]) -> List[Dict[str, str]]:
    """Repère « article(s) X du code Y » dans un texte. Renvoie [{citation, numero, code}]."""
    # La liste des codes renvoyée par Légifrance (/list/code) peut en omettre : ses pages se
    # recouvrent (constaté : 108 codes annoncés, 100 distincts, sans le Code du travail ni le
    # Code de la sécurité sociale). Les noms complets des codes abrégés sont donc toujours ajoutés.
    titres = sorted(set(titres_codes) | set(ABREVIATIONS_CODES.values()), key=len, reverse=True)
    titres_norm = [(_norm(t), t) for t in titres]
    abrev = sorted(ABREVIATIONS_CODES.items(), key=lambda kv: len(kv[0]), reverse=True)
    vus, sortie = set(), []
    for m in REF.finditer(texte or ""):
        suite = _norm(m.group(2))
        code = None
        for tn, t in titres_norm:
            if suite.startswith(tn) and (len(suite) == len(tn) or not suite[len(tn)].isalnum()):
                code = t
                break
        if not code:
            for a, t in abrev:
                if suite.startswith(a) and (len(suite) == len(a) or not suite[len(a)].isalnum()):
                    code = t
                    break
        for brut in _numeros_avec_plages(m.group(1)):
            num = normaliser_numero(re.sub(r"\s?[-–]\s?", "-", brut.strip()))
            cle = (num, code)
            if cle in vus:
                continue
            vus.add(cle)
            # Le contexte lu après le numéro peut déborder sur la citation suivante : il est coupé
            # à la première virgule, au premier point-virgule ou au premier « et ».
            contexte = re.split(r"[,;]|\s+et\s+", m.group(2), maxsplit=1)[0]
            ligne = {"citation": (m.group(0) + contexte).strip()[:100], "numero": num, "code": code}
            if not code and re.match(r"(loi|decret|ordonnance|arrete|reglement|directive|convention)\b", suite):
                ligne["hors_code"] = True
            sortie.append(ligne)
    return sortie


def creer_aides(obtenir_legi: Callable[[], Any], obtenir_judi: Callable[[], Any], logger):
    """Fonctions communes aux modules d'outils (accès aux API, appel, article, codes)."""

    def legi():
        api = obtenir_legi()
        if api is None:
            raise ToolError(identifiants.message_cles_absentes())
        return api

    def judi():
        api = obtenir_judi()
        if api is None:
            raise ToolError(identifiants.message_cles_absentes())
        return api

    def appel(chemin: str, corps: Optional[Dict[str, Any]] = None, methode: str = "POST") -> Any:
        try:
            return legi().appel(chemin, corps, methode)
        except ToolError:
            raise
        except Exception as e:
            logger.error("Légifrance %s : %s", chemin, type(e).__name__)
            raise ToolError(f"Erreur Légifrance : {e}") from e

    def legi_rechercher(**kw) -> Any:
        """Recherche Légifrance avec le même format d'erreur que appel()."""
        try:
            return legi().rechercher(**kw)
        except ToolError:
            raise
        except Exception as e:
            logger.error("Légifrance /search : %s", type(e).__name__)
            raise ToolError(f"Erreur Légifrance : {e}") from e

    def article_brut(article_id: str) -> Dict[str, Any]:
        if not article_id or not article_id.strip():
            raise ToolError("Indiquer l'identifiant de l'article (LEGIARTI…).")
        art = (appel("/consult/getArticle", {"id": article_id.strip()}) or {}).get("article")
        if not art:
            raise ToolError(f"Article {article_id} introuvable.")
        return art

    def article_par_code(code: str, numero: str, jour: Optional[str] = None) -> Dict[str, Any]:
        try:
            return legi().article_de_code(code, numero, date_version=jour, clean=False)
        except ToolError:
            raise
        except Exception as e:
            raise ToolError(f"Erreur Légifrance : {e}") from e

    def titres_codes() -> List[str]:
        # Une seule grande page : les pages de /list/code se recouvrent (constaté : 100 + 8 codes
        # dont 8 en double), alors qu'une page de 500 les renvoie tous (108 distincts).
        titres = []
        for page in (1, 2):
            r = appel("/list/code", {"pageNumber": page, "pageSize": 500})
            res = (r or {}).get("results") or []
            titres += [c.get("titre") for c in res if c.get("titre")]
            if len(res) < 500:
                break
        return list(dict.fromkeys(titres))

    return SimpleNamespace(legi=legi, judi=judi, appel=appel, legi_rechercher=legi_rechercher, article_brut=article_brut,
                           article_par_code=article_par_code, titres_codes=titres_codes, logger=logger)


def enregistrer(mcp, aides) -> None:
    """Déclare tous les outils supplémentaires sur le serveur MCP."""
    import outils_articles, outils_textes, outils_conventions_jo, outils_parlement, outils_complements, outils_judilibre, outils_avances, outils_ue  # noqa: E402 (évite un import circulaire)

    for module in (outils_articles, outils_textes, outils_conventions_jo, outils_parlement, outils_complements, outils_judilibre, outils_avances, outils_ue):
        module.enregistrer(mcp, aides)
