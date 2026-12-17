# -*- coding: utf-8 -*-
"""
Client de Cellar, la base d'EUR-Lex (droit de l'Union européenne).

Accès public de l'Office des publications de l'Union européenne : aucune clé,
aucun compte. Deux entrées :
  - SPARQL (interrogation des métadonnées : textes, liens, arrêts) ;
  - REST par numéro CELEX (texte intégral en XHTML, dans la langue demandée).

Le client espace ses appels, réessaie en cas de coupure et garde en mémoire
quelques réponses récentes pour ne pas redemander la même chose.
"""

import re
import threading
import time
from datetime import date as _Jour
from typing import Any, Dict, List, Optional

import requests
from fastmcp.exceptions import ToolError

from nettoyage import sans_html

SPARQL_URL = "https://publications.europa.eu/webapi/rdf/sparql"
RESSOURCE_URL = "https://publications.europa.eu/resource/celex/"
LIEN_EURLEX = "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:"
LANGUE_URI = "http://publications.europa.eu/resource/authority/language/"
PAYS_URI = "http://publications.europa.eu/resource/authority/country/"

ENTETES = {"User-Agent": "droit-fr-mcp (client libre, usage juridique)"}
DELAI = 90            # secondes avant d'abandonner une requête
ESPACEMENT = 0.3      # secondes minimum entre deux appels
ESSAIS = 3
TAILLE_MAX_TEXTE = 25_000_000   # octets : au-delà, on refuse de charger
DUREE_MEMOIRE = 600   # secondes
MEMOIRE_MAX = 200

PREFIXES = (
    "PREFIX cdm: <http://publications.europa.eu/ontology/cdm#> "
    "PREFIX xsd: <http://www.w3.org/2001/XMLSchema#> "
)

CELEX_RE = re.compile(r"^[0-9A-Z]\d{4}[A-Z]{1,3}[0-9A-Za-z()_.\-]{1,20}$")
LANGUE_RE = re.compile(r"^[a-z]{3}$")
PAYS_RE = re.compile(r"^[A-Z]{3}$")

_verrou = threading.Lock()
_dernier_appel = [0.0]
_memoire: Dict[Any, Any] = {}
_verrou_memoire = threading.Lock()


# ---------------------------------------------------------------------------
# Validation des valeurs glissées dans une requête SPARQL
# ---------------------------------------------------------------------------

def celex_valide(valeur: str) -> str:
    """Renvoie un numéro CELEX propre (majuscules, sans « CELEX: ») ou lève une erreur claire."""
    c = (valeur or "").strip().upper()
    if c.startswith("CELEX:"):
        c = c[6:].strip()
    if not CELEX_RE.match(c):
        raise ToolError(f"« {valeur} » n'est pas un numéro CELEX valide (exemples : 32016R0679, 62018CJ0311).")
    return c


def langue_valide(langue: Optional[str]) -> str:
    """Code de langue sur 3 lettres (fra, eng, deu…)."""
    code = (langue or "fra").strip().lower()
    if not LANGUE_RE.match(code):
        raise ToolError("langue : code à 3 lettres (fra, eng, deu, spa…).")
    return code


def pays_valide(pays: Optional[str]) -> Optional[str]:
    """Code pays sur 3 lettres (FRA, DEU…) ; « tous » ou vide -> None."""
    p = (pays or "").strip().upper()
    if p in ("", "TOUS", "TOUT", "*"):
        return None
    if not PAYS_RE.match(p):
        raise ToolError("pays : code à 3 lettres (FRA, DEU, ESP…) ou « tous ».")
    return p


def texte_sparql(valeur: str) -> str:
    """Rend un texte libre sûr à glisser entre guillemets dans une requête SPARQL."""
    return re.sub(r'["\\\r\n\t]+', " ", valeur or "").strip()


def annee_valide(annee: Optional[int], nom: str = "annee_debut") -> int:
    """Année de 1951 à l'an prochain ; vide -> année en cours."""
    courante = _Jour.today().year
    if annee is None:
        return courante
    try:
        a = int(annee)
    except (TypeError, ValueError):
        raise ToolError(f"{nom} doit être une année (ex. 2024).")
    if a < 1951 or a > courante + 1:
        raise ToolError(f"{nom} : année entre 1951 et {courante + 1}.")
    return a


# ---------------------------------------------------------------------------
# Envoi des requêtes
# ---------------------------------------------------------------------------

def _envoyer(url: str, params: Optional[Dict[str, str]] = None, entetes: Optional[Dict[str, str]] = None,
             flux: bool = False):
    """GET avec espacement et réessais ; lève ToolError avec un message en français."""
    dernier = None
    for essai in range(1, ESSAIS + 1):
        with _verrou:
            attente = ESPACEMENT - (time.monotonic() - _dernier_appel[0])
            if attente > 0:
                time.sleep(attente)
            _dernier_appel[0] = time.monotonic()
        try:
            r = requests.request("GET", url, params=params, headers={**ENTETES, **(entetes or {})},
                                 timeout=DELAI, allow_redirects=True, **({"stream": True} if flux else {}))
        except (requests.Timeout, requests.ConnectionError) as e:
            dernier = f"EUR-Lex ne répond pas ({type(e).__name__})"
            if essai < ESSAIS:
                time.sleep(min(2 * essai, 6))
            continue
        statut = getattr(r, "status_code", 200)
        if statut in (429, 502, 503, 504):
            try:
                pause = min(float((getattr(r, "headers", None) or {}).get("Retry-After", 3)), 15)
            except (TypeError, ValueError):
                pause = 3
            dernier = f"EUR-Lex est saturé ou indisponible (code {statut})"
            if essai < ESSAIS:
                time.sleep(pause)
            continue
        if statut == 404:
            raise ToolError("Introuvable dans EUR-Lex (Cellar).")
        if statut >= 400:
            raise ToolError(f"EUR-Lex a refusé la demande (code {statut}).")
        return r
    raise ToolError(f"{dernier or 'EUR-Lex indisponible'} : réessayer dans quelques minutes.")


def _du_cache(cle):
    with _verrou_memoire:
        trouve = _memoire.get(cle)
    if trouve and time.monotonic() - trouve[0] < DUREE_MEMOIRE:
        return trouve[1]
    return None


def _au_cache(cle, valeur) -> None:
    with _verrou_memoire:
        if len(_memoire) >= MEMOIRE_MAX:
            _memoire.pop(next(iter(_memoire)))
        _memoire[cle] = (time.monotonic(), valeur)


def sparql(requete: str) -> List[Dict[str, str]]:
    """Exécute une requête SPARQL (sans les préfixes) ; renvoie une liste de lignes {variable: valeur}."""
    cle = ("sparql", requete)
    deja = _du_cache(cle)
    if deja is not None:
        return deja
    r = _envoyer(SPARQL_URL, {"query": PREFIXES + requete}, {"Accept": "application/sparql-results+json"})
    try:
        j = r.json()
    except ValueError:
        raise ToolError("Réponse illisible d'EUR-Lex (Cellar).")
    lignes = (j.get("results") or {}).get("bindings") or [] if isinstance(j, dict) else []
    sortie = []
    for b in lignes:
        if isinstance(b, dict):
            sortie.append({k: (v or {}).get("value") for k, v in b.items() if isinstance(v, dict)})
    _au_cache(cle, sortie)
    return sortie


def texte_integral(celex: str, langue: str = "fra") -> str:
    """Texte intégral d'un acte ou d'un arrêt (par son CELEX), en texte simple."""
    celex, langue = celex_valide(celex), langue_valide(langue)
    cle = ("texte", celex, langue)
    deja = _du_cache(cle)
    if deja is not None:
        return deja
    r = _envoyer(RESSOURCE_URL + celex, None, {"Accept": "application/xhtml+xml", "Accept-Language": langue},
                 flux=True)
    trop_gros = "Ce texte est trop volumineux pour être chargé en entier."
    if hasattr(r, "iter_content"):
        # Lecture par morceaux : on s'arrête dès que le plafond est dépassé.
        morceaux, total = [], 0
        try:
            for morceau in r.iter_content(chunk_size=65536):
                total += len(morceau)
                if total > TAILLE_MAX_TEXTE:
                    raise ToolError(trop_gros)
                morceaux.append(morceau)
        finally:
            close = getattr(r, "close", None)
            if close:
                close()
        type_contenu = str((getattr(r, "headers", None) or {}).get("Content-Type", ""))
        encodage = (getattr(r, "encoding", None) if "charset" in type_contenu.lower() else None) or "utf-8"
        brut = b"".join(morceaux).decode(encodage, errors="replace")
    else:
        contenu = getattr(r, "content", None)
        if contenu is not None and len(contenu) > TAILLE_MAX_TEXTE:
            raise ToolError(trop_gros)
        brut = getattr(r, "text", "") or ""
    brut = re.sub(r"(?is)<head\b.*?</head>|<style\b.*?</style>|<script\b.*?</script>", " ", brut)
    texte = sans_html(brut)
    if not texte.strip():
        raise ToolError("Texte non disponible dans cette langue : essayer une autre langue (ex. langue='eng').")
    _au_cache(cle, texte)
    return texte


def vider_memoire() -> None:
    """Vide la mémoire du client (utilisé par les tests)."""
    with _verrou_memoire:
        _memoire.clear()
    _dernier_appel[0] = 0.0
