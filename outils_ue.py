# -*- coding: utf-8 -*-
"""
Outils sur le droit de l'Union européenne (EUR-Lex, base Cellar).

Source publique de l'Office des publications de l'Union européenne : aucune clé
ni compte (voir api_eurlex.py). Les textes sont désignés par leur numéro CELEX
(ex. 32016R0679 pour le RGPD) ou par une référence usuelle (« règlement (UE)
2016/679 », « directive 2019/790 », « C-311/18 »), que ces outils convertissent.
"""

import re
import time
from typing import Any, Callable, Dict, List, Optional

from fastmcp.exceptions import ToolError

import api_eurlex as api
from nettoyage import morceau
from outils_communs import normaliser as _norm, verifier_date as _date

# ---------------------------------------------------------------------------
# Lecture des références
# ---------------------------------------------------------------------------

_ARRET = re.compile(r"(?i)\b([CTF])\s*[-‑–]\s*(\d{1,4})\s*/\s*(\d{2,4})\b")
_ACTE = re.compile(
    r"(?i)\b(r[eè]glement|directive|d[eé]cision)"
    r"(?:\s+(?:d['’]\s?ex[eé]cution|d[eé]l[eé]gu[eé]e?))?"
    r"\s*(?:\(\s*(UE|CE|CEE|PESC|Euratom|CECA)\s*\))?\s*(?:n[°o]\s*)?"
    r"(\d{1,4})\s*/\s*(\d{1,4})(?:\s*/\s*(UE|CE|CEE|PESC|Euratom))?"
)
_LETTRE = {"reglement": "R", "directive": "L", "decision": "D"}
_NATURES = {"C": ("CJ", "CO", "CC"), "T": ("TJ", "TO"), "F": ("FJ", "FO")}
_NUM_CELEX = re.compile(r"^[0-9A-Z]\d{4}[A-Z]{1,3}[0-9A-Za-z()_.\-]{1,20}$")


def _annee_acte(a: str) -> str:
    """Année d'un acte : « 95 » -> 1995 (les actes de l'an 2000 et après s'écrivent sur 4 chiffres)."""
    return a if len(a) == 4 else "19" + a.zfill(2)


def _annee_affaire(a: str) -> str:
    """Année d'une affaire : « 18 » -> 2018, « 90 » -> 1990."""
    if len(a) == 4:
        return a
    return ("19" if int(a) >= 54 else "20") + a.zfill(2)


def candidats(reference: str) -> List[str]:
    """
    Numéros CELEX possibles pour une référence : CELEX déjà fourni, « règlement (UE) 2016/679 »,
    « directive 95/46/CE », « C-311/18 » (arrêt, ordonnance, conclusions). Lève une erreur si rien n'est reconnu.
    """
    r = (reference or "").strip()
    if not r:
        raise ToolError("Indiquer une référence : numéro CELEX (32016R0679), « règlement (UE) 2016/679 » ou « C-311/18 ».")
    brut = r.upper().replace("CELEX:", "").strip()
    if _NUM_CELEX.match(brut) and brut[0].isdigit():
        return [api.celex_valide(brut)]
    m = _ARRET.search(r)
    if m:
        lettre, num, an = m.group(1).upper(), m.group(2), _annee_affaire(m.group(3))
        return [f"6{an}{nat}{num.zfill(4)}" for nat in _NATURES[lettre]]
    m = _ACTE.search(r)
    if m:
        genre = _LETTRE[_norm(m.group(1))]
        organisme = (m.group(2) or m.group(5) or "").upper()
        a, b = m.group(3), m.group(4)
        if genre == "L":
            an, num = _annee_acte(a), b
        elif organisme in ("UE", "PESC"):
            an, num = _annee_acte(a), b
        elif len(b) == 4:
            an, num = b, a
        elif len(a) == 4 and 1951 <= int(a) <= 2100 and len(b) != 2:
            an, num = a, b
        else:
            an, num = _annee_acte(b), a
        return [f"3{an}{genre}{num.zfill(4)}"]
    raise ToolError(f"Référence non reconnue : « {reference} ». Utiliser le numéro CELEX (ex. 32016R0679), "
                    "« règlement (UE) 2016/679 », « directive 2019/790 » ou « C-311/18 ».")


# ---------------------------------------------------------------------------
# Requêtes communes
# ---------------------------------------------------------------------------

_TITRE = ("OPTIONAL {{ ?e cdm:expression_belongs_to_work {w} ; cdm:expression_uses_language <{lang}> ; "
          "cdm:expression_title {t} }} ")
_CELEX_USUEL = r"^[0-9A-Z][0-9]{4}[A-Z]{1,3}[0-9]{1,5}(-[0-9]{8})?$"


def _d(v: Optional[str]) -> Optional[str]:
    return (v or "")[:10] or None


def _lien(celex: str) -> str:
    return api.LIEN_EURLEX + celex


def _vigueur(v: Optional[str]) -> Optional[bool]:
    if v is None:
        return None
    return str(v).strip().lower() in ("1", "true")


def _langue_uri(langue: str) -> str:
    return api.LANGUE_URI + langue.upper()


def fiche(celex: str, langue: str = "fra") -> Optional[Dict[str, Any]]:
    """Fiche d'un texte ou d'un arrêt (titre, dates, état, ECLI) ; None s'il n'existe pas dans Cellar."""
    c, langue = api.celex_valide(celex), api.langue_valide(langue)
    lignes = api.sparql(
        'SELECT ?titre ?date ?vigueur ?entree ?fin ?ecli ?eli WHERE { '
        f'?w cdm:resource_legal_id_celex "{c}"^^xsd:string . '
        + _TITRE.format(w="?w", lang=_langue_uri(langue), t="?titre")
        + "OPTIONAL { ?w cdm:work_date_document ?date } "
          "OPTIONAL { ?w cdm:resource_legal_in-force ?vigueur } "
          "OPTIONAL { ?w cdm:resource_legal_date_entry-into-force ?entree } "
          "OPTIONAL { ?w cdm:resource_legal_date_end-of-validity ?fin } "
          "OPTIONAL { ?w cdm:case-law_ecli ?ecli } "
          "OPTIONAL { ?w cdm:resource_legal_eli ?eli } } LIMIT 60"
    )
    if not lignes:
        return None
    entrees = sorted({_d(l.get("entree")) for l in lignes if l.get("entree")})
    fin = next((_d(l["fin"]) for l in lignes if l.get("fin")), None)
    vig = next((_vigueur(l["vigueur"]) for l in lignes if l.get("vigueur") is not None), None)
    sortie = {
        "celex": c,
        "titre": next((l["titre"] for l in lignes if l.get("titre")), None),
        "date_du_texte": _d(next((l["date"] for l in lignes if l.get("date")), None)),
        "en_vigueur": vig,
        "entree_en_vigueur": entrees or None,
        "fin_de_validite": None if fin == "9999-12-31" else fin,
        "ecli": next((l["ecli"] for l in lignes if l.get("ecli")), None),
        "eli": next((l["eli"] for l in lignes if l.get("eli")), None),
        "lien_eurlex": _lien(c),
    }
    return {k: v for k, v in sortie.items() if v is not None}


def _premiere_fiche(reference: str, langue: str) -> Dict[str, Any]:
    """Fiche du premier numéro CELEX qui existe pour cette référence."""
    liste = candidats(reference)
    for c in liste:
        f = fiche(c, langue)
        if f:
            return f
    raise ToolError(f"« {reference} » est introuvable dans EUR-Lex (essayé : {', '.join(liste)}). "
                    "Vérifier le numéro ou chercher avec rechercher_droit_ue ou jurisprudence_cjue.")


def _mots(texte: Optional[str]) -> List[str]:
    m = [w for w in re.split(r"\s+", (texte or "").lower().replace('"', " ")) if len(w) >= 2]
    if not m:
        raise ToolError("mots : indiquer 1 à 4 mots-clés (avec les accents, ex. « intelligence artificielle »).")
    # Après l'échappement, un mot peut être vide (ex. un guillemet seul) : une condition vide serait toujours vraie.
    propres = [w for w in (api.texte_sparql(w) for w in m[:4]) if w]
    if not propres:
        raise ToolError("mots : indiquer 1 à 4 mots-clés (avec les accents, ex. « intelligence artificielle »).")
    return propres


def _parcourir_annees(annee_debut: Optional[int], annees: int, faire: Callable[[int, int], List[Dict[str, str]]],
                      limite: int, budget: float = 40.0):
    """Interroge année par année (de la plus récente à la plus ancienne) : une requête sur une seule année est rapide."""
    debut = api.annee_valide(annee_debut)
    n = max(1, min(int(annees or 2), 6))
    trouves: List[Dict[str, str]] = []
    parcourues: List[int] = []
    t0 = time.monotonic()
    for a in range(debut, debut - n, -1):
        if a < 1951:
            break
        if parcourues and time.monotonic() - t0 > budget:
            break
        trouves += faire(a, limite - len(trouves))
        parcourues.append(a)
        if len(trouves) >= limite:
            break
    return trouves, parcourues


def _dedoublonner(lignes: List[Dict[str, str]], cle: str = "c") -> List[Dict[str, str]]:
    vus, sortie = set(), []
    for l in lignes:
        if l.get(cle) and l[cle] not in vus:
            vus.add(l[cle])
            sortie.append(l)
    return sortie


def _suite(parcourues: List[int], trouves: int, limite: int) -> Optional[str]:
    if parcourues and trouves < limite and parcourues[-1] > 1951:
        return f"Pour chercher plus loin : annee_debut={parcourues[-1] - 1}."
    return None


def _limite(valeur: int, defaut: int = 20, maxi: int = 50) -> int:
    try:
        return max(1, min(int(valeur), maxi))
    except (TypeError, ValueError):
        return defaut


# ---------------------------------------------------------------------------
# Références européennes citées dans un texte (pour verifier_citations)
# ---------------------------------------------------------------------------

MAX_REFS_UE = 10


def _numero_directive(celex: str) -> Optional[str]:
    """32019L0790 -> « 2019/790 » ; 31995L0046 -> « 95/46 » (forme usitée avant 2000)."""
    m = re.fullmatch(r"3(\d{4})L(\d{4})", celex or "")
    if not m:
        return None
    annee, n = m.group(1), str(int(m.group(2)))
    return f"{annee[2:] if int(annee) < 2000 else annee}/{n}"


def _recouper_legifrance(aides, celex: str, mesures: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Cherche dans Légifrance les textes dont le titre cite la directive et les compare aux mesures de Cellar."""
    num = _numero_directive(celex)
    if not num:
        return {"statut": "non fait : numéro de directive non reconnu"}
    try:
        r = aides.legi_rechercher(query=f"directive {num}", fond="LODA_DATE", search_type="EXACTE", page_size=30)
    except Exception as e:  # le recoupement est un plus : il ne doit jamais faire échouer l'outil
        return {"statut": f"indisponible : {str(e)[:150]}"}
    connus = " ".join(" ".join(str(v) for v in m.values()) for m in mesures).lower()
    seuls, communs = [], []
    for x in (r or {}).get("results") or []:
        titre = re.sub(r"</?mark>", "", ((x.get("titles") or [{}])[0] or {}).get("title") or "")
        nor = x.get("nor")
        if not titre:
            continue
        n = re.search(r"n°\s*([\d]{2,4}-[\d]+)", titre)
        ligne = {k: v for k, v in {"intitule": titre[:200], "nor": nor, "nature": x.get("nature"),
                                   "date_de_publication": x.get("datePublication"),
                                   "etat": x.get("etat")}.items() if v}
        retrouve = bool((nor and nor.lower() in connus) or (n and n.group(1) in connus))
        (communs if retrouve else seuls).append(ligne)
    return {
        "statut": "fait",
        "dans_les_deux_sources": communs,
        "dans_legifrance_seulement": seuls,
        "remarque": "Recoupement par le titre : ni Cellar ni Légifrance ne garantit la liste complète. "
                    "Un texte qui transpose sans nommer la directive n'apparaît pas.",
    }


REMARQUE_REFS_UE_COUPEES = (
    f"Seules les {MAX_REFS_UE} premières références européennes ont été vérifiées : "
    "relancer sur un extrait plus court pour contrôler les autres."
)


def references_ue(texte: str) -> List[Dict[str, Any]]:
    """Repère les actes de l'Union (règlement, directive, décision) et les affaires C-/T- cités dans un texte."""
    return _toutes_references_ue(texte)[:MAX_REFS_UE]


def remarque_references_coupees(texte: str) -> Optional[str]:
    """Message à joindre à la réponse si references_ue a coupé la liste à MAX_REFS_UE, sinon None."""
    return REMARQUE_REFS_UE_COUPEES if len(_toutes_references_ue(texte)) > MAX_REFS_UE else None


def _toutes_references_ue(texte: str) -> List[Dict[str, Any]]:
    vues, sortie = set(), []
    for motif in (_ACTE, _ARRET):
        for m in motif.finditer(texte or ""):
            try:
                cand = candidats(m.group(0))
            except ToolError:
                continue
            if cand[0] in vues:
                continue
            vues.add(cand[0])
            sortie.append({"citation": " ".join(m.group(0).split())[:100], "candidats": cand})
    return sortie


def verifier_references_ue(refs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Dit, pour chaque référence européenne, si elle existe dans EUR-Lex et si le texte est en vigueur."""
    if not refs:
        return []
    tous = [c for r in refs for c in r["candidats"]]
    try:
        valeurs = " ".join(f'"{api.celex_valide(c)}"^^xsd:string' for c in tous)
        lignes = api.sparql(
            "SELECT ?c ?v ?t WHERE { VALUES ?c { " + valeurs + " } ?w cdm:resource_legal_id_celex ?c . "
            "OPTIONAL { ?w cdm:resource_legal_in-force ?v } "
            + _TITRE.format(w="?w", lang=_langue_uri("fra"), t="?t") + "}"
        )
    except ToolError as e:
        return [{"citation": r["citation"], "statut": f"non vérifié : {e}"} for r in refs]
    trouve: Dict[str, Dict[str, str]] = {}
    for l in lignes:
        trouve.setdefault(l["c"], l)
    sortie = []
    for r in refs:
        ligne: Dict[str, Any] = {"citation": r["citation"]}
        c = next((c for c in r["candidats"] if c in trouve), None)
        if not c:
            ligne["statut"] = "introuvable dans EUR-Lex : vérifier le numéro"
        else:
            vig = _vigueur(trouve[c].get("v"))
            ligne["statut"] = ("existe, en vigueur" if vig else
                               "existe, n'est plus en vigueur" if vig is False else "existe")
            ligne["celex"] = c
            if trouve[c].get("t"):
                ligne["titre"] = trouve[c]["t"][:200]
        sortie.append(ligne)
    return sortie


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------

RELATIONS = {
    "modifie_par": ("?x cdm:resource_legal_amends_resource_legal ?w", "textes qui modifient celui-ci"),
    "modifie": ("?w cdm:resource_legal_amends_resource_legal ?x", "textes que celui-ci modifie"),
    "abroge_par": ("?x cdm:resource_legal_repeals_resource_legal ?w", "textes qui abrogent celui-ci"),
    "abroge": ("?w cdm:resource_legal_repeals_resource_legal ?x", "textes que celui-ci abroge"),
    "corrige_par": ("?x cdm:resource_legal_corrects_resource_legal ?w", "rectificatifs"),
    "base_juridique": ("?w cdm:resource_legal_based_on_resource_legal ?x", "textes sur lesquels celui-ci est fondé"),
    "sert_de_base_a": ("?x cdm:resource_legal_based_on_resource_legal ?w", "textes pris sur le fondement de celui-ci"),
    "cite": ("?w cdm:work_cites_work ?x", "textes cités par celui-ci"),
    "cite_par": ("?x cdm:work_cites_work ?w", "textes qui citent celui-ci"),
    "consolidations": ("?x cdm:act_consolidated_consolidates_resource_legal ?w", "versions consolidées"),
}
RELATIONS_DEFAUT = ("modifie_par", "abroge_par", "corrige_par", "modifie", "abroge", "base_juridique", "consolidations")

ARRETS = {
    "interprete": "case-law_interpretes_resource_legal",
    "confirme": "case-law_confirms_resource_legal",
    "valide": "case-law_declares_valid_resource_legal",
    "invalide": "case-law_declares_void_by_preliminary_ruling_resource_legal",
    "annule": "case-law_declares_void_resource_legal",
    "manquement": "case-law_states_failure_concerning_resource_legal",
}
ARRETS_SENS = {
    "interprete": "arrêts qui interprètent le texte (renvois préjudiciels)",
    "confirme": "arrêts qui confirment le texte",
    "valide": "arrêts qui déclarent le texte valide",
    "invalide": "arrêts qui déclarent le texte invalide (renvoi préjudiciel)",
    "annule": "arrêts qui annulent le texte",
    "manquement": "arrêts constatant un manquement à ce texte",
}
TYPES_ACTE = {"reglement": "R", "directive": "L", "decision": "D", "recommandation": "H", "avis": "A"}
JURIDICTIONS = {"cjue": "C", "cour": "C", "tribunal": "T", "tous": "[CT]"}
NATURES = {"arret": "J", "ordonnance": "O", "conclusions": "C", "tous": "[JOC]"}


def enregistrer(mcp, aides=None) -> None:
    """Déclare les outils du droit de l'Union européenne sur le serveur MCP."""

    @mcp.tool
    def texte_ue(reference: str, langue: str = "fra", lire: bool = False, debut: int = 0,
                 taille: int = 20000) -> Any:
        """
        Un texte de l'Union européenne (règlement, directive, décision) ou un arrêt de la CJUE,
        par son numéro : titre, date, en vigueur ou non, lien officiel. Avec lire=True, le texte
        intégral est lu par morceaux. Source : EUR-Lex (publique, sans clé).

        Args:
            reference: Numéro CELEX (ex. 32016R0679), « règlement (UE) 2016/679 », « directive 2019/790 »
                ou « C-311/18 ».
            langue: Langue du texte sur 3 lettres. Défaut : fra (français) ; eng, deu, spa…
            lire: True pour lire le texte intégral (par morceaux).
            debut: Avec lire : position du premier caractère (la réponse donne « suite » pour continuer).
            taille: Avec lire : taille du morceau (1 000 à 60 000 caractères). Défaut : 20 000
        """
        f = _premiere_fiche(reference, langue)
        if not lire:
            f["pour_lire_le_texte"] = "Relancer avec lire=True ; le champ « suite » donne la position du morceau suivant."
            return f
        texte = api.texte_integral(f["celex"], langue)
        try:
            f["lecture"] = morceau(texte, max(0, int(debut)), max(1000, min(int(taille), 60000)))
        except ValueError as e:
            raise ToolError(str(e))
        return f

    @mcp.tool
    def texte_ue_a_date(reference: str, date: str, lire: bool = False, langue: str = "fra", debut: int = 0,
                        taille: int = 20000) -> Any:
        """
        Version consolidée (texte à jour de ses modifications) d'un acte de l'Union européenne
        qui s'appliquait à une date donnée. Utile pour un fait ancien : quelle version du
        règlement ou de la directive s'appliquait alors ?

        Args:
            reference: Numéro CELEX (ex. 32006L0112), « directive 2006/112/CE », « règlement (UE) 2016/679 ».
            date: Date AAAA-MM-JJ.
            lire: True pour lire le texte de cette version (par morceaux).
            langue: Langue sur 3 lettres. Défaut : fra
            debut: Avec lire : position du premier caractère.
            taille: Avec lire : taille du morceau. Défaut : 20 000
        """
        jour = _date(date, "date")
        if not jour:
            raise ToolError("date obligatoire (format AAAA-MM-JJ).")
        base = _premiere_fiche(reference, langue)
        c = base["celex"]
        lignes = api.sparql(
            "SELECT DISTINCT ?kc WHERE { "
            f'?w cdm:resource_legal_id_celex "{c}"^^xsd:string . '
            "?k cdm:act_consolidated_consolidates_resource_legal ?w . ?k cdm:resource_legal_id_celex ?kc } LIMIT 500"
        )
        versions = []
        for l in lignes:
            m = re.match(r"^0" + re.escape(c[1:]) + r"-(\d{4})(\d{2})(\d{2})$", l.get("kc") or "")
            if m:
                versions.append({"celex": l["kc"], "en_vigueur_depuis": f"{m.group(1)}-{m.group(2)}-{m.group(3)}"})
        versions.sort(key=lambda v: v["en_vigueur_depuis"])
        sortie: Dict[str, Any] = {"texte": {k: base.get(k) for k in ("celex", "titre", "date_du_texte", "en_vigueur")
                                            if base.get(k) is not None},
                                  "date_demandee": jour}
        entree = min(base.get("entree_en_vigueur") or [""]) or None
        if entree and jour < entree and not any(v["en_vigueur_depuis"] <= jour for v in versions):
            sortie["remarque"] = f"Ce texte n'était pas encore en vigueur à cette date (entrée en vigueur : {entree})."
            return sortie
        applicable = [v for v in versions if v["en_vigueur_depuis"] <= jour]
        if base.get("fin_de_validite") and base["fin_de_validite"] <= jour:
            sortie["avertissement"] = f"Ce texte avait cessé d'être valable le {base['fin_de_validite']}."
        if applicable:
            choisie = applicable[-1]
            sortie["version_applicable"] = {**choisie, "lien_eurlex": _lien(choisie["celex"])}
        else:
            sortie["remarque"] = ("Aucune version consolidée avant cette date : c'est le texte d'origine "
                                  "(sans modifications ultérieures) qui s'appliquait.")
            sortie["version_applicable"] = {"celex": c, "texte_d_origine": True, "lien_eurlex": _lien(c)}
        sortie["versions_consolidees_connues"] = [v["en_vigueur_depuis"] for v in versions]
        if lire:
            texte = api.texte_integral(sortie["version_applicable"]["celex"], langue)
            try:
                sortie["lecture"] = morceau(texte, max(0, int(debut)), max(1000, min(int(taille), 60000)))
            except ValueError as e:
                raise ToolError(str(e))
        return sortie

    @mcp.tool
    def rechercher_droit_ue(mots: str, type_texte: Optional[str] = None, annee_debut: Optional[int] = None,
                            annees: int = 2, langue: str = "fra", limite: int = 20,
                            en_vigueur_seulement: bool = False) -> Any:
        """
        Cherche des textes de l'Union européenne (règlements, directives, décisions…) dont le TITRE
        contient tous les mots-clés. La recherche se fait année par année, de la plus récente à la
        plus ancienne (une recherche sur toutes les années serait trop lente).

        Args:
            mots: 1 à 4 mots-clés présents dans le titre, avec les accents (ex. « intelligence artificielle »).
            type_texte: reglement, directive, decision, recommandation, avis. Défaut : tous.
            annee_debut: Année par laquelle commencer (on remonte ensuite). Défaut : l'année en cours.
            annees: Nombre d'années parcourues vers le passé (1 à 6). La recherche s'arrête après environ
                40 secondes et indique où reprendre. Défaut : 2
            langue: Langue du titre sur 3 lettres. Défaut : fra
            limite: Nombre maximum de résultats (50 max). Défaut : 20
            en_vigueur_seulement: True pour écarter les textes qui ne sont plus en vigueur.
        """
        langue = api.langue_valide(langue)
        liste_mots = _mots(mots)
        t = _norm(type_texte or "tous")
        if t not in TYPES_ACTE and t != "tous":
            raise ToolError("type_texte : reglement, directive, decision, recommandation, avis ou tous.")
        lettre = TYPES_ACTE.get(t, "[A-Z]")
        n = _limite(limite)
        conditions = " && ".join(f'CONTAINS(LCASE(STR(?t)), "{m}")' for m in liste_mots)
        filtre_vig = 'FILTER(STR(?v) IN ("1", "true")) ' if en_vigueur_seulement else ""

        def par_annee(annee: int, reste: int) -> List[Dict[str, str]]:
            return api.sparql(
                "SELECT ?c ?t ?d ?v WHERE { ?w cdm:resource_legal_id_celex ?c . "
                f'FILTER(REGEX(STR(?c), "^3{annee}{lettre}[0-9]{{4,5}}$")) '
                f"?e cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language <{_langue_uri(langue)}> ; "
                f"cdm:expression_title ?t . FILTER({conditions}) "
                "OPTIONAL { ?w cdm:work_date_document ?d } "
                + ("?w cdm:resource_legal_in-force ?v . " + filtre_vig if en_vigueur_seulement
                   else "OPTIONAL { ?w cdm:resource_legal_in-force ?v } ")
                + f"}} ORDER BY DESC(?d) LIMIT {max(1, reste)}"
            )

        trouves, parcourues = _parcourir_annees(annee_debut, annees, par_annee, n)
        trouves = _dedoublonner(trouves)[:n]
        sortie: Dict[str, Any] = {
            "mots": liste_mots,
            "annees_parcourues": parcourues,
            "resultats": [{"celex": l["c"], "titre": l.get("t"), "date": _d(l.get("d")),
                           "en_vigueur": _vigueur(l.get("v")), "lien_eurlex": _lien(l["c"])} for l in trouves],
        }
        if not trouves:
            sortie["remarque"] = ("Aucun titre ne contient tous ces mots sur ces années. Essayer d'autres mots "
                                  "(avec accents, singulier ou pluriel) ou d'autres années.")
        suite = _suite(parcourues, len(trouves), n)
        if suite:
            sortie["suite"] = suite
        return sortie

    @mcp.tool
    def jurisprudence_cjue(reference: Optional[str] = None, mots: Optional[str] = None,
                           juridiction: str = "cjue", nature: str = "tous", annee_debut: Optional[int] = None,
                           annees: int = 2, langue: str = "fra", limite: int = 20) -> Any:
        """
        Arrêts, ordonnances et conclusions de la Cour de justice de l'Union européenne (CJUE)
        et du Tribunal, par numéro d'affaire ou par mots du titre (souvent le nom des parties).
        Lire ensuite un arrêt avec texte_ue(reference, lire=True).

        Args:
            reference: Numéro d'affaire, ex. « C-311/18 » (ou numéro CELEX 62018CJ0311). Prioritaire sur mots.
            mots: 1 à 4 mots du titre (ex. « Schrems Facebook »), avec les accents.
            juridiction: cjue (Cour de justice, défaut), tribunal ou tous.
            nature: arret, ordonnance, conclusions (de l'avocat général) ou tous (défaut).
            annee_debut: Avec mots : année de l'AFFAIRE (celle du numéro : 2018 pour C-311/18, jugée en 2020),
                par laquelle commencer ; on remonte ensuite. Défaut : l'année en cours.
            annees: Avec mots : nombre d'années parcourues vers le passé (1 à 6). La recherche s'arrête
                après environ 40 secondes et indique où reprendre. Défaut : 2
            langue: Langue sur 3 lettres. Défaut : fra
            limite: Avec mots : nombre maximum de résultats (50 max). Défaut : 20
        """
        langue = api.langue_valide(langue)
        if reference:
            trouvees = [f for f in (fiche(c, langue) for c in candidats(reference)) if f]
            if not trouvees:
                raise ToolError(f"Affaire « {reference} » introuvable dans EUR-Lex (Cellar). Vérifier le numéro "
                                "ou chercher avec mots=.")
            return {"reference": reference, "decisions": trouvees}
        liste_mots = _mots(mots)
        j = JURIDICTIONS.get(_norm(juridiction or "cjue"))
        nat = NATURES.get(_norm(nature or "tous"))
        if j is None:
            raise ToolError("juridiction : cjue, tribunal ou tous.")
        if nat is None:
            raise ToolError("nature : arret, ordonnance, conclusions ou tous.")
        n = _limite(limite)
        conditions = " && ".join(f'CONTAINS(LCASE(STR(?t)), "{m}")' for m in liste_mots)

        def par_annee(annee: int, reste: int) -> List[Dict[str, str]]:
            return api.sparql(
                "SELECT ?c ?t ?d ?ecli WHERE { ?w cdm:resource_legal_id_celex ?c . "
                f'FILTER(REGEX(STR(?c), "^6{annee}{j}{nat}[0-9]{{4}}$")) '
                f"?e cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language <{_langue_uri(langue)}> ; "
                f"cdm:expression_title ?t . FILTER({conditions}) "
                "OPTIONAL { ?w cdm:work_date_document ?d } OPTIONAL { ?w cdm:case-law_ecli ?ecli } "
                f"}} ORDER BY DESC(?d) LIMIT {max(1, reste)}"
            )

        trouves, parcourues = _parcourir_annees(annee_debut, annees, par_annee, n)
        trouves = _dedoublonner(trouves)[:n]
        sortie: Dict[str, Any] = {
            "mots": liste_mots,
            "annees_parcourues": parcourues,
            "decisions": [{"celex": l["c"], "titre": l.get("t"), "date": _d(l.get("d")), "ecli": l.get("ecli"),
                           "lien_eurlex": _lien(l["c"])} for l in trouves],
        }
        if not trouves:
            sortie["remarque"] = ("Aucune décision dont le titre contient ces mots sur ces années. Le titre cite "
                                  "souvent les parties : essayer un nom propre, ou une autre période.")
        suite = _suite(parcourues, len(trouves), n)
        if suite:
            sortie["suite"] = suite
        return sortie

    @mcp.tool
    def arrets_sur_texte_ue(reference: str, relations: str = "toutes", limite: int = 10, langue: str = "fra") -> Any:
        """
        Arrêts de la CJUE liés à un texte de l'Union européenne : ceux qui l'interprètent
        (renvois préjudiciels), le confirment, le déclarent valide ou invalide, l'annulent, ou
        constatent un manquement à ce texte. Le lien est établi pour le texte entier, pas par article.

        Args:
            reference: Numéro CELEX (ex. 32016R0679), « règlement (UE) 2016/679 » ou « directive 2019/790 ».
            relations: toutes (défaut) ou une liste parmi : interprete, confirme, valide, invalide, annule,
                manquement (séparées par des virgules).
            limite: Nombre maximum d'arrêts par relation (50 max). Défaut : 10
            langue: Langue des titres sur 3 lettres. Défaut : fra
        """
        base = _premiere_fiche(reference, langue)
        choix = [r.strip() for r in _norm(relations or "toutes").split(",") if r.strip()]
        if not choix or "toutes" in choix or "tous" in choix:
            choix = list(ARRETS)
        inconnues = [r for r in choix if r not in ARRETS]
        if inconnues:
            raise ToolError(f"relations inconnues : {', '.join(inconnues)}. Possibles : {', '.join(ARRETS)}.")
        n = _limite(limite, 10)
        sortie: Dict[str, Any] = {"texte": {k: base.get(k) for k in ("celex", "titre", "date_du_texte", "en_vigueur")
                                            if base.get(k) is not None}, "arrets": {}}
        for rel in choix:
            lignes = api.sparql(
                "SELECT ?c ?d ?ecli ?t WHERE { "
                f'?w cdm:resource_legal_id_celex "{base["celex"]}"^^xsd:string . '
                f"?a cdm:{ARRETS[rel]} ?w . ?a cdm:resource_legal_id_celex ?c . "
                'FILTER(REGEX(STR(?c), "^6[0-9]{4}[A-Z]{2}[0-9]{4}$")) '
                "OPTIONAL { ?a cdm:work_date_document ?d } OPTIONAL { ?a cdm:case-law_ecli ?ecli } "
                + _TITRE.format(w="?a", lang=_langue_uri(api.langue_valide(langue)), t="?t")
                + f"}} ORDER BY DESC(?d) LIMIT {n + 1}"
            )
            lignes = _dedoublonner(lignes)
            if lignes:
                sortie["arrets"][rel] = {
                    "sens": ARRETS_SENS[rel],
                    "plus_anciens_non_affiches": len(lignes) > n,
                    "decisions": [{"celex": l["c"], "date": _d(l.get("d")), "ecli": l.get("ecli"),
                                   "titre": l.get("t"), "lien_eurlex": _lien(l["c"])} for l in lignes[:n]],
                }
        if not sortie["arrets"]:
            sortie["remarque"] = "Aucun arrêt lié à ce texte n'est enregistré dans Cellar pour ces relations."
        return sortie

    @mcp.tool
    def liens_texte_ue(reference: str, relations: Optional[str] = None, limite: int = 15, langue: str = "fra") -> Any:
        """
        Les liens d'un texte de l'Union européenne avec les autres : qui le modifie, l'abroge ou le corrige,
        quels textes il modifie ou abroge, sa base juridique, ses versions consolidées. Utile pour savoir
        si un règlement ou une directive est toujours à jour.

        Args:
            reference: Numéro CELEX (ex. 32006L0112), « directive 2006/112/CE », « règlement (UE) 2016/679 ».
            relations: Liste (séparée par des virgules) parmi : modifie_par, modifie, abroge_par, abroge,
                corrige_par, base_juridique, sert_de_base_a, cite, cite_par, consolidations ; ou toutes.
                Défaut : modifie_par, abroge_par, corrige_par, modifie, abroge, base_juridique, consolidations.
            limite: Nombre maximum de textes par relation (50 max), les plus récents d'abord. Défaut : 15
            langue: Langue des titres sur 3 lettres. Défaut : fra
        """
        base = _premiere_fiche(reference, langue)
        demandees = [r.strip() for r in _norm(relations or "").split(",") if r.strip()]
        if not demandees:
            demandees = list(RELATIONS_DEFAUT)
        elif "toutes" in demandees or "tous" in demandees:
            demandees = list(RELATIONS)
        inconnues = [r for r in demandees if r not in RELATIONS]
        if inconnues:
            raise ToolError(f"relations inconnues : {', '.join(inconnues)}. Possibles : {', '.join(RELATIONS)}.")
        n = _limite(limite, 15)
        sortie: Dict[str, Any] = {"texte": {k: base.get(k) for k in ("celex", "titre", "date_du_texte", "en_vigueur",
                                                                      "fin_de_validite") if base.get(k) is not None},
                                  "liens": {}}
        for rel in demandees:
            lignes = api.sparql(
                "SELECT ?c ?d ?t WHERE { "
                f'?w cdm:resource_legal_id_celex "{base["celex"]}"^^xsd:string . '
                f"{RELATIONS[rel][0]} . ?x cdm:resource_legal_id_celex ?c . "
                f'FILTER(REGEX(STR(?c), "{_CELEX_USUEL}")) '
                "OPTIONAL { ?x cdm:work_date_document ?d } "
                + _TITRE.format(w="?x", lang=_langue_uri(api.langue_valide(langue)), t="?t")
                + f"}} ORDER BY DESC(?d) LIMIT {n + 1}"
            )
            lignes = _dedoublonner(lignes)
            if lignes:
                sortie["liens"][rel] = {
                    "sens": RELATIONS[rel][1],
                    "plus_anciens_non_affiches": len(lignes) > n,
                    "textes": [{"celex": l["c"], "date": _d(l.get("d")), "titre": l.get("t"),
                                "lien_eurlex": _lien(l["c"])} for l in lignes[:n]],
                }
        if not sortie["liens"]:
            sortie["remarque"] = "Aucun lien enregistré dans Cellar pour ces relations."
        return sortie

    @mcp.tool
    def transposition_directive(reference: str, pays: str = "FRA", limite: int = 40, langue: str = "fra",
                                croiser_legifrance: bool = True) -> Any:
        """
        Les textes nationaux (lois, ordonnances, décrets, arrêtés) que la France a notifiés à la Commission
        pour transposer une directive européenne, avec leur numéro et leur date de publication.
        Lire ensuite le texte français avec rechercher_legifrance (par son numéro).

        Args:
            reference: Numéro CELEX (ex. 32019L0790) ou « directive 2019/790 ».
            pays: Code pays sur 3 lettres. Défaut : FRA (France) ; DEU, ESP, ITA… ou « tous ».
            limite: Nombre maximum de mesures (100 max). Défaut : 40
            langue: Langue de la directive sur 3 lettres. Défaut : fra
            croiser_legifrance: Pour la France : cherche aussi dans Légifrance les textes dont le titre cite la
                directive et signale ceux que Cellar n'a pas notifiés. Aucune des deux sources n'est complète.
                Défaut : True
        """
        base = _premiere_fiche(reference, langue)
        p = api.pays_valide(pays)
        n = _limite(limite, 40, 100)
        lignes = api.sparql(
            "SELECT ?c ?titre ?local ?jo ?notif ?type ?nor ?pays ?delai WHERE { "
            f'?d cdm:resource_legal_id_celex "{base["celex"]}"^^xsd:string . '
            "?n (cdm:measure_national_implementing_implements_resource_legal|"
            "cdm:measure_national_implementing_implements_directive) ?d . "
            "?n cdm:resource_legal_id_celex ?c . "
            "?n cdm:measure_national_implementing_implemented_by_country ?pays . "
            + (f"FILTER(?pays = <{api.PAYS_URI}{p}>) " if p else "")
            + "OPTIONAL { ?n cdm:work_title ?titre } OPTIONAL { ?n cdm:resource_legal_id_local ?local } "
              "OPTIONAL { ?n cdm:measure_national_implementing_date_official_journal ?jo } "
              "OPTIONAL { ?n cdm:measure_national_implementing_date_notification ?notif } "
              "OPTIONAL { ?n cdm:measure_national_implementing_type_act ?type } "
              "OPTIONAL { ?n cdm:measure_national_implementing_reference_member-state ?nor } "
              "OPTIONAL { ?d cdm:directive_date_transposition ?delai } "
              f"}} ORDER BY DESC(?jo) LIMIT {n * 2}"
        )
        for l in lignes:
            l["cle"] = f"{l.get('pays')}|{l.get('local') or l.get('titre') or l['c']}"
        mesures = _dedoublonner(lignes, "cle")[:n]
        delai = next((_d(l["delai"]) for l in lignes if l.get("delai")), None)
        sortie: Dict[str, Any] = {
            "directive": {k: base.get(k) for k in ("celex", "titre", "date_du_texte", "en_vigueur")
                          if base.get(k) is not None},
            "date_limite_de_transposition": delai,
            "pays": p or "tous",
            "mesures_nationales": [
                {k: v for k, v in {
                    "pays": (l.get("pays") or "").rsplit("/", 1)[-1] or None,
                    "intitule": l.get("titre"), "numero": l.get("local"), "type_d_acte": l.get("type"),
                    "date_de_publication": _d(l.get("jo")), "date_de_notification": _d(l.get("notif")),
                    "reference_nationale_ou_nor": l.get("nor"), "celex": l["c"],
                }.items() if v is not None} for l in mesures
            ],
        }
        if not mesures:
            sortie["remarque"] = (
                "Aucune mesure de transposition notifiée trouvée dans Cellar pour ce pays. Cela ne veut pas dire "
                "que la directive n'est pas transposée : les notifications peuvent manquer ou être récentes. "
                "Vérifier sur Légifrance (rechercher_legifrance) avec le nom de la directive."
            )
        elif p == "FRA":
            sortie["pour_lire"] = "Chercher le texte français avec rechercher_legifrance en donnant son numéro."
        if p == "FRA" and croiser_legifrance and aides is not None:
            sortie["recoupement_legifrance"] = _recouper_legifrance(aides, base["celex"], sortie["mesures_nationales"])
        return sortie
