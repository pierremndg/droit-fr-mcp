# -*- coding: utf-8 -*-
"""
Allègement des réponses PISTE avant de les donner au modèle.

Remplace les deux fonctions clean() d'origine,
qui supprimaient des informations juridiques essentielles (numéro d'article,
état en vigueur, dates de version, ECLI, sommaire, visas, nombre de résultats)
et coupaient le contenu profond sans prévenir.

Principe : on garde les clés de la liste, on descend dans les objets et les
listes, on retire les valeurs vides. Au-delà de la profondeur maximale, on
laisse un marqueur visible au lieu de couper en silence.
"""

import html
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, List

MARQUEUR_TRONQUE = "[contenu plus profond non affiché : relancer avec brut=True]"


def nettoyer(x: Any, cles: Iterable[str], profondeur_max: int = 20, _profondeur: int = 0) -> Any:
    cles = cles if isinstance(cles, (set, frozenset)) else set(cles)

    if _profondeur >= profondeur_max:
        return MARQUEUR_TRONQUE if isinstance(x, (dict, list)) and x else None

    if isinstance(x, dict):
        resultat = {}
        for k, v in x.items():
            if v is None or v == "" or v == [] or v == {}:
                continue
            if v is False and k not in cles:  # les False des clés de la liste blanche sont gardés
                continue
            if isinstance(v, (dict, list)):
                propre = nettoyer(v, cles, profondeur_max, _profondeur + 1)
                if propre:
                    resultat[k] = propre
            elif k in cles:
                resultat[k] = v
        return resultat or None

    if isinstance(x, list):
        if x and all(isinstance(e, str) for e in x):
            return x
        liste = []
        for e in x:
            propre = nettoyer(e, cles, profondeur_max, _profondeur + 1)
            if propre is not None and propre != "":
                liste.append(propre)
        return liste or None

    return x


def plan(x: Any, limite: int = 400) -> List[dict]:
    """
    Extrait une table des matières compacte (id, numéro, titre, état) d'une
    réponse très longue, pour qu'un bot puisse ensuite consulter un article précis.
    """
    entrees: List[dict] = []

    def parcourir(n: Any) -> None:
        if len(entrees) >= limite:
            return
        if isinstance(n, dict):
            ident = n.get("id")
            titre = n.get("title") or n.get("titre") or n.get("intitule")
            num = n.get("num")
            if ident and (titre or num):
                e = {"id": ident}
                if num:
                    e["num"] = num
                if titre:
                    e["titre"] = titre
                if n.get("etat"):
                    e["etat"] = n["etat"]
                entrees.append(e)
            for v in n.values():
                if isinstance(v, (dict, list)):
                    parcourir(v)
        elif isinstance(n, list):
            for v in n:
                parcourir(v)

    parcourir(x)
    return entrees


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------

CLES_DATES = frozenset({
    "dateDebut", "dateFin", "dateVersion", "startDate", "endDate", "date",
    "dateTexte", "datePublication", "dateSignature", "dateDecision",
    "dateParution", "dateDebutVersion", "dateFinVersion", "lastUpdate",
    "modifDate", "jurisDate", "datePubli", "datePubliComputed", "dateTexteComputed",
    "texteDate",
})


def date_iso(v: Any) -> Any:
    """
    Convertit une date Légifrance en AAAA-MM-JJ. L'API renvoie souvent des
    millisecondes depuis 1970 (ex. 1104537600000) ; une date de fin en 2999
    signifie « pas de fin prévue ». Toute autre valeur est rendue telle quelle.
    """
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)) or (isinstance(v, str) and v.lstrip("-").isdigit() and len(v.lstrip("-")) >= 9):
        try:
            ms = int(v)
            # +3 h : une date enregistrée à minuit UTC (00:00) comme à minuit
            # heure de Paris (22:00 ou 23:00 UTC la veille) tombe sur le bon jour.
            return (datetime(1970, 1, 1, tzinfo=timezone.utc)
                    + timedelta(milliseconds=ms, hours=3)).strftime("%Y-%m-%d")
        except (ValueError, OverflowError):
            return v
    if isinstance(v, str) and len(v) >= 10 and v[4] == "-" and v[7] == "-":
        return v[:10]
    return v


def dates_lisibles(x: Any, cles: Iterable[str] = CLES_DATES) -> Any:
    if isinstance(x, dict):
        return {k: (date_iso(v) if k in cles and not isinstance(v, (dict, list)) else dates_lisibles(v, cles))
                for k, v in x.items()}
    if isinstance(x, list):
        return [dates_lisibles(e, cles) for e in x]
    return x


CLES_INUTILES = {"executionTime", "dereferenced"}


def alleger(x: Any) -> Any:
    """
    Allègement générique (pour les fonctions sans liste de clés dédiée) :
    retire les valeurs vides, les clés techniques et le doublon HTML d'un
    texte déjà présent en clair ; met les dates au format AAAA-MM-JJ.
    """
    return dates_lisibles(_alleger(x))


def _vide(v: Any) -> bool:
    return v is None or v == "" or v == [] or v == {}


def fichier_encode(k: str, v: Any) -> bool:
    """Copie d'un PDF encodée en base64 (clé « data » des circulaires et débats) : illisible et très lourde."""
    return k == "data" and isinstance(v, str) and len(v) > 1000 and " " not in v[:500]


def _alleger(x: Any) -> Any:
    if isinstance(x, dict):
        sortie = {}
        for k, v in x.items():
            if k in CLES_INUTILES or (k.endswith("Html") and x.get(k[:-4])) or fichier_encode(k, v):
                continue
            v = _alleger(v)
            if not _vide(v):
                sortie[k] = v
        return sortie
    if isinstance(x, list):
        return [y for y in (_alleger(v) for v in x) if not _vide(y)]
    return x


# ---------------------------------------------------------------------------
# Lecture par morceaux
# ---------------------------------------------------------------------------

TAILLE_MORCEAU = 20_000
CLES_TEXTE = ("content", "texte")


def sans_html(t: str, structure: bool = True) -> str:
    """
    Texte sans balises. structure=True (défaut) : les fins de paragraphe, de ligne et de
    liste deviennent des sauts de ligne et les entités (&amp;…) sont décodées.
    structure=False : balises remplacées par une espace, tout sur une seule ligne,
    entités laissées telles quelles.
    """
    if not structure:
        return " ".join(re.sub(r"<[^>]+>", " ", t or "").split())
    t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</tr>|</h\d>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    lignes = (" ".join(l.split()) for l in t.split("\n"))
    return "\n".join(l for l in lignes if l)




def en_texte(x: Any) -> str:
    """
    Met un document Légifrance en texte lisible, dans l'ordre : titres des
    parties, « Article n », contenu, nota. Sert à lire un long texte par morceaux.
    """
    lignes: List[str] = []

    def parcourir(n: Any) -> None:
        if isinstance(n, list):
            for v in n:
                parcourir(v)
            return
        if not isinstance(n, dict):
            return
        corps = next((n[k] for k in CLES_TEXTE if isinstance(n.get(k), str) and n[k].strip()), None)
        titre = n.get("title") or n.get("titre") or n.get("intitule")
        article = "ARTI" in str(n.get("id") or "ARTI")  # une décision a aussi un « num »
        if corps is not None and n.get("num") and article:
            lignes.append(f"\nArticle {n['num']}")
        elif isinstance(titre, str) and titre.strip():
            lignes.append(f"\n## {titre.strip()}")
        if corps is not None:
            lignes.append(sans_html(corps))
        if isinstance(n.get("nota"), str) and n["nota"].strip():
            lignes.append("Nota : " + sans_html(n["nota"]))
        for k, v in n.items():
            if isinstance(v, (dict, list)):
                parcourir(v)

    parcourir(x)
    texte = "\n".join(lignes).strip()
    if texte:
        return texte
    return json.dumps(alleger(x), ensure_ascii=False, indent=1, default=str)


def morceau(texte: str, debut: int, taille: int = TAILLE_MORCEAU) -> dict:
    """Renvoie le passage qui commence au caractère « debut », coupé en fin de ligne."""
    total = len(texte)
    if debut < 0 or (debut >= total and total):
        raise ValueError(f"debut={debut} hors du texte, qui fait {total} caractères.")
    debut = min(debut, total)  # texte vide : début borné à la longueur
    fin = min(debut + taille, total)
    if fin < total:
        retour = texte.rfind("\n", debut + taille * 4 // 5, fin)
        if retour > debut:
            fin = retour + 1
    return {"debut": debut, "fin": fin, "taille_totale": total,
            "texte": texte[debut:fin], "suite": fin if fin < total else None}


# ---------------------------------------------------------------------------
# Liens Légifrance
# ---------------------------------------------------------------------------

_BASE_LEGIFRANCE = "https://www.legifrance.gouv.fr"
# Préfixe de l'identifiant -> début du chemin du lien Légifrance
_CHEMINS_LEGIFRANCE = {
    "LEGIARTI": "codes/article_lc", "LEGITEXT": "codes/texte_lc",
    "JORFTEXT": "jorf/id", "JORFARTI": "jorf/article_jo",
    "JURITEXT": "juri/id", "CETATEXT": "ceta/id", "CONSTEXT": "cons/id",
    "JUFITEXT": "jufi/id", "CNILTEXT": "cnil/id",
    "KALICONT": "conv_coll/id", "KALITEXT": "conv_coll/id", "ACCOTEXT": "acco/id",
}
_MOTIF_ID_LEGIFRANCE = re.compile(r"^([A-Z]{4,5}(?:TEXT|ARTI|CONT))(\d{12})(?:_.*)?$")


def lien_legifrance(identifiant: Any) -> Any:
    """Lien Légifrance d'un identifiant (LEGIARTI000…, JURITEXT000…) ; None s'il n'est pas reconnu.
    Un suffixe de date (_31-12-2006) est retiré : le lien mène à la version actuelle."""
    m = _MOTIF_ID_LEGIFRANCE.match(identifiant.strip()) if isinstance(identifiant, str) else None
    chemin = _CHEMINS_LEGIFRANCE.get(m.group(1)) if m else None
    return f"{_BASE_LEGIFRANCE}/{chemin}/{m.group(1)}{m.group(2)}" if chemin else None


def ajouter_liens(x: Any) -> Any:
    """Ajoute un champ « lien » à côté de chaque « id » Légifrance reconnu (en place)."""
    if isinstance(x, dict):
        lien = lien_legifrance(x.get("id"))
        if not lien:  # entrées de concordance / citation : articleId, à défaut textCid
            lien = lien_legifrance(x.get("articleId")) or (
                None if x.get("id") else lien_legifrance(x.get("textCid")))
        if lien and "lien" not in x:
            x["lien"] = lien
        for v in list(x.values()):
            ajouter_liens(v)
    elif isinstance(x, list):
        for v in x:
            ajouter_liens(v)
    return x


def ajouter_tous_liens(x: Any) -> Any:
    """Liens Légifrance et Judilibre, en place, sur une réponse d'outil."""
    return ajouter_liens_judilibre(ajouter_liens(x))


_BASE_JUDILIBRE = "https://www.courdecassation.fr/decision"
_MOTIF_ID_JUDILIBRE = re.compile(r"^[0-9a-f]{24}$")


def ajouter_liens_judilibre(x: Any) -> Any:
    """Ajoute un champ « lien » (page de la décision sur courdecassation.fr) à côté de
    chaque « id » Judilibre (24 caractères hexadécimaux), en place."""
    if isinstance(x, dict):
        ident = x.get("id")
        if isinstance(ident, str) and _MOTIF_ID_JUDILIBRE.match(ident) and "lien" not in x:
            x["lien"] = f"{_BASE_JUDILIBRE}/{ident}"
        for v in list(x.values()):
            ajouter_liens_judilibre(v)
    elif isinstance(x, list):
        for v in x:
            ajouter_liens_judilibre(v)
    return x

