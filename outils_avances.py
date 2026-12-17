# -*- coding: utf-8 -*-
"""
Outils avancés : appel libre (« joker ») d'une fonction de lecture de Légifrance,
gros export Judilibre par curseur (/scan, au-delà de 10 000 décisions), et carnet
local des difficultés rencontrées par l'IA avec ce serveur.

Le joker n'accepte que les fonctions de lecture
listées dans la documentation officielle (Légifrance.json, hors tests de
disponibilité) ; tout passe par piste_http (mémoire, rythme, coupe-circuit).
Le carnet reste sur cet ordinateur : rien n'est envoyé ailleurs.
"""

import json
import os
import re
import sqlite3
import urllib.parse
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastmcp.exceptions import ToolError

from outils_communs import liste as _liste, verifier_date as _date
from outils_judilibre import _resume
from outils_plus import reponse
import piste_http

# Fonctions de lecture de l'API Légifrance (documentation officielle), avec leur méthode.
FONCTIONS_LEGIFRANCE = {
    "/chrono/textCid": "POST",
    "/chrono/textCid/{textCid}": "GET",
    "/chrono/textCidAndElementCid": "POST",
    "/consult/acco": "POST",
    "/consult/circulaire": "POST",
    "/consult/cnil": "POST",
    "/consult/code": "POST",
    "/consult/code/tableMatieres": "POST",
    "/consult/concordanceLinksArticle": "POST",
    "/consult/debat": "POST",
    "/consult/dossierLegislatif": "POST",
    "/consult/eliAndAliasRedirectionTexte": "POST",
    "/consult/getArticle": "POST",
    "/consult/getArticleByCid": "POST",
    "/consult/getArticleWithIdAndNum": "POST",
    "/consult/getArticleWithIdEliOrAlias": "POST",
    "/consult/getBoccTextPdfMetadata": "POST",
    "/consult/getCnilWithAncienId": "POST",
    "/consult/getCodeWithAncienId": "POST",
    "/consult/getJoWithNor": "POST",
    "/consult/getJuriPlanClassement": "POST",
    "/consult/getJuriWithAncienId": "POST",
    "/consult/getSectionByCid": "POST",
    "/consult/getTables": "POST",
    "/consult/hasServicePublicLinksArticle": "POST",
    "/consult/jorf": "POST",
    "/consult/jorfCont": "POST",
    "/consult/jorfPart": "POST",
    "/consult/juri": "POST",
    "/consult/kaliArticle": "POST",
    "/consult/kaliCont": "POST",
    "/consult/kaliContIdcc": "POST",
    "/consult/kaliSection": "POST",
    "/consult/kaliText": "POST",
    "/consult/lastNJo": "POST",
    "/consult/lawDecree": "POST",
    "/consult/legi/tableMatieres": "POST",
    "/consult/legiPart": "POST",
    "/consult/relatedLinksArticle": "POST",
    "/consult/sameNumArticle": "POST",
    "/consult/servicePublicLinksArticle": "POST",
    "/list/bocc": "POST",
    "/list/boccTexts": "POST",
    "/list/boccsAndTexts": "POST",
    "/list/bodmr": "POST",
    "/list/code": "POST",
    "/list/conventions": "POST",
    "/list/debatsParlementaires": "POST",
    "/list/docsAdmins": "POST",
    "/list/dossiersLegislatifs": "POST",
    "/list/legislatures": "POST",
    "/list/loda": "POST",
    "/list/questionsEcritesParlementaires": "POST",
    "/misc/datesWithoutJo": "GET",
    "/misc/yearsWithoutTable": "GET",
    "/search": "POST",
    "/search/canonicalArticleVersion": "POST",
    "/search/canonicalVersion": "POST",
    "/search/nearestVersion": "POST",
    "/suggest": "POST",
    "/suggest/acco": "POST",
    "/suggest/pdc": "POST",
}
_SEGMENT = re.compile(r"^[A-Za-z0-9_.\-]+$")

# Carnet des difficultés
FICHIER_CARNET = "carnet_difficultes.jsonl"
TAILLE_MAX_NOTE = 2000
CARNET_MAX_LIGNES = 1000
_JETON_LONG = re.compile(r"[A-Za-z0-9_\-+/=.]{31,}[A-Za-z0-9_\-+/=]")
_ADRESSE = re.compile(r"(?i)(?:[a-z][a-z0-9+.\-]*://|www\.|/|\.{1,2}/|[a-z]:[\\/]|eli/)")
_MOT_DE_PASSE = re.compile(r"(?i)\b(token|jeton|secret|password|mot de passe|client_secret|bearer)\b\s*[:=]\s*\S+")


def methode_autorisee(chemin: str) -> Optional[str]:
    """Méthode HTTP de cette fonction Légifrance si elle est autorisée, sinon None."""
    if chemin in FONCTIONS_LEGIFRANCE:
        return FONCTIONS_LEGIFRANCE[chemin]
    for modele, methode in FONCTIONS_LEGIFRANCE.items():
        if "{" not in modele:
            continue
        prefixe = modele.split("{")[0]
        reste = chemin[len(prefixe):]
        if (chemin.startswith(prefixe) and reste and "/" not in reste
                and reste.strip(".") and _SEGMENT.match(reste)):
            return methode
    return None


def suite_scan(next_batch: Optional[str]) -> Optional[str]:
    """Extrait le curseur searchAfter de l'adresse « next_batch » renvoyée par /scan."""
    if not next_batch:
        return None
    return dict(urllib.parse.parse_qsl(next_batch.lstrip("?"))).get("searchAfter")


def masquer_secrets(texte: str) -> str:
    """Remplace ce qui ressemble à un jeton, une clé ou un mot de passe par [masqué]."""
    texte = _MOT_DE_PASSE.sub(lambda m: m.group(1) + " [masqué]", texte)

    def mot(m):
        # Une vraie adresse ou un chemin (http://, ftp://, /chemin, ./x, C:\, eli/…) n'est pas un secret.
        # Un jeton, même avec des « . » ou des « / » à l'intérieur (JWT, base64), reste masqué.
        coeur = m.group(0).lstrip("(\"'").rstrip(".,;:!?)\"'")
        if _ADRESSE.match(coeur):
            return m.group(0)
        return _JETON_LONG.sub("[masqué]", m.group(0))

    return re.sub(r"\S+", mot, texte)


def _fichier_carnet() -> str:
    return os.path.join(piste_http._dossier_etat(), FICHIER_CARNET)


def noter(outil: str, probleme: str, piste: Optional[str] = None) -> Dict[str, Any]:
    entree = {"date": datetime.now().strftime("%Y-%m-%d %H:%M"),
              "outil": masquer_secrets((outil or "").strip())[:100],
              "probleme": masquer_secrets(probleme.strip())[:TAILLE_MAX_NOTE]}
    if piste and piste.strip():
        entree["piste"] = masquer_secrets(piste.strip())[:TAILLE_MAX_NOTE]
    chemin = _fichier_carnet()
    # Verrou entre processus (plusieurs clients d'IA peuvent noter en même temps), puis
    # écriture dans un fichier temporaire remplacé d'un coup : jamais de carnet tronqué.
    with piste_http.verrou():
        lignes: List[str] = []
        if os.path.exists(chemin):
            with open(chemin, encoding="utf-8") as f:
                lignes = f.read().splitlines()
        lignes = (lignes + [json.dumps(entree, ensure_ascii=False)])[-CARNET_MAX_LIGNES:]
        temporaire = chemin + ".tmp"
        with open(temporaire, "w", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        os.replace(temporaire, chemin)
    return entree


def lire(outil: Optional[str] = None, nombre: int = 20) -> List[Dict[str, Any]]:
    chemin = _fichier_carnet()
    if not os.path.exists(chemin):
        return []
    entrees = []
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            try:
                entrees.append(json.loads(ligne))
            except ValueError:
                continue
    if outil:
        entrees = [e for e in entrees if (e.get("outil") or "").lower() == outil.strip().lower()]
    return entrees[-max(1, min(nombre, 200)):][::-1]


def enregistrer(mcp, aides) -> None:
    """Déclare les outils de ce module sur le serveur MCP."""

    @mcp.tool
    def appel_legifrance(fonction: str, corps: Optional[dict] = None, brut: bool = False) -> Any:
        """
        Outil « joker » : appelle directement une fonction de LECTURE de l'API Légifrance,
        pour un besoin qu'aucun autre outil ne couvre (ex. /list/bocc, /list/bodmr,
        /consult/lawDecree, /search/canonicalArticleVersion, /suggest/pdc). Préférer les
        outils dédiés quand ils existent : leurs réponses sont mieux présentées.

        Args:
            fonction: Chemin de la fonction, ex. "/list/bodmr" ou "/chrono/textCid/LEGITEXT000006070721".
                Seules les fonctions de lecture de la documentation officielle sont acceptées.
            corps: Paramètres JSON de la fonction (voir la documentation PISTE de Légifrance).
                Ignoré pour les fonctions appelées en GET. Défaut : {}
            brut: True pour la réponse complète, sans allègement. Défaut : False
        """
        chemin = "/" + (fonction or "").strip().lstrip("/")
        chemin = chemin.split("?")[0].rstrip("/") or "/"
        methode = methode_autorisee(chemin)
        if methode is None:
            raise ToolError(f"Fonction « {fonction} » non autorisée. Fonctions possibles : "
                            + ", ".join(sorted(FONCTIONS_LEGIFRANCE)))
        if corps is not None and not isinstance(corps, dict):
            raise ToolError("corps doit être un objet JSON (dictionnaire).")
        return reponse(aides.appel(chemin, corps or {}, methode), brut)

    @mcp.tool
    def export_judilibre(depuis: Optional[str] = None, jusqu_au: Optional[str] = None,
                         date_de: str = "decision", juridiction: str = "cc",
                         chambre: Optional[str] = None, formation: Optional[str] = None,
                         publication: Optional[str] = None, solution: Optional[str] = None,
                         theme: Optional[str] = None, type_decision: Optional[str] = None,
                         localisation: Optional[str] = None, ordre: str = "desc",
                         nombre: int = 100, suite: Optional[str] = None) -> Any:
        """
        Gros export Judilibre : parcourt TOUTES les décisions qui répondent aux filtres,
        lot après lot, sans la limite de 10 000 résultats de la recherche. Version
        abrégée (sommaire, solution, chambre, documents joints). Pour un suivi des
        nouveautés récentes, veille_jurisprudence suffit ; pour une recherche par mots,
        rechercher_jurisprudence_judilibre.

        Args:
            depuis: Date de début AAAA-MM-JJ. Optionnel.
            jusqu_au: Date de fin AAAA-MM-JJ. Optionnel.
            date_de: decision (date de la décision) ou mise_a_jour (dernière modification dans Judilibre). Défaut : decision
            juridiction: cc, ca, tj, tcom (virgules). Défaut : cc
            chambre: Optionnel : pl, mi, civ1, civ2, civ3, comm, soc, cr… (virgules). Judilibre ignorant ce filtre dans l'export, le tri est fait ici sur des lots de 1000 décisions (nombre est alors ignoré).
            formation: Optionnel : fs, fp, f… (voir obtenir_taxonomie_judilibre("formation")).
            publication: Optionnel : b (Bulletin), r (Rapport), l (Lettre), c (communiqué), n (non publié).
            solution: Optionnel : cassation, rejet, annulation, avis… (virgules).
            theme: Optionnel : matière (voir obtenir_taxonomie_judilibre("theme")).
            type_decision: Optionnel : arret, qpc, ordonnance, saisie, avis… (virgules).
            localisation: Optionnel : siège de cour d'appel ou de tribunal (voir obtenir_taxonomie_judilibre("location")).
            ordre: desc (plus récentes d'abord) ou asc. Défaut : desc
            nombre: Décisions par lot (1 à 1000). Défaut : 100
            suite: Pour le lot suivant : valeur « suite » de la réponse précédente (mêmes filtres).

        Returns:
            total (nombre de décisions concernées), decisions, et suite (None à la fin).
        """
        types_date = {"decision": "creation", "mise_a_jour": "update"}
        if date_de not in types_date:
            raise ToolError("date_de doit valoir decision ou mise_a_jour.")
        if ordre not in ("asc", "desc"):
            raise ToolError("ordre doit valoir asc ou desc.")
        # Chambre triée ici (ignorée par /scan) : on lit alors les plus gros lots possibles.
        params: Dict[str, Any] = {"abridged": "true", "order": ordre,
                                  "batch_size": 1000 if chambre else max(1, min(nombre, 1000))}
        debut, fin = _date(depuis, "depuis"), _date(jusqu_au, "jusqu_au")
        if debut:
            params["date_start"] = debut
        if fin:
            params["date_end"] = fin
        if debut or fin:
            params["date_type"] = types_date[date_de]
        for cle, val in (("jurisdiction", juridiction), ("formation", formation),
                         ("publication", publication), ("solution", solution), ("theme", theme),
                         ("type", type_decision), ("location", localisation)):
            if val:
                params[cle] = _liste(val)
        if suite:
            params["searchAfter"] = suite
        api = aides.judi()
        try:
            r = api.get_json("/scan", params=params) or {}
        except ToolError:
            raise
        except Exception as e:
            aides.logger.error(f"Judilibre /scan : {e}")
            raise ToolError(f"Erreur Judilibre : {e}") from e
        resultats = r.get("results") or []
        prochain = suite_scan(r.get("next_batch")) if resultats else None
        if chambre:
            voulues = set(_liste(chambre))
            resultats = [d for d in resultats if d.get("chamber") in voulues]
        decisions = [_resume(d) for d in resultats]
        sortie = {"total": r.get("total"), "nombre_dans_ce_lot": len(decisions),
                   "decisions": decisions, "suite": prochain}
        if chambre:
            sortie["avertissement"] = (
                "Judilibre ignore le filtre de chambre dans cet export (vérifié le 16/12/2026) : "
                "le tri par chambre est fait ici, sur des lots de 1000 décisions. total compte donc "
                "toutes les chambres, et un lot peut contenir peu de décisions (voire aucune) sans que "
                "l'export soit fini : continuer tant que suite n'est pas vide.")
        if prochain:
            sortie["remarque"] = "Lot suivant : rappeler export_judilibre avec les mêmes filtres et suite=<valeur suite>."
        return sortie

    @mcp.tool
    def carnet_difficultes(action: str = "lire", outil: Optional[str] = None,
                           probleme: Optional[str] = None, piste: Optional[str] = None,
                           nombre: int = 20) -> Any:
        """
        Carnet local des difficultés rencontrées avec ce serveur (outil qui échoue,
        résultat trompeur, paramètre mal compris, donnée manquante), pour améliorer
        les outils plus tard. Noter une difficulté dès qu'elle gêne une recherche.
        Le carnet reste sur cet ordinateur ; ne jamais y écrire de secret ni de
        donnée personnelle d'un client (ce qui ressemble à un jeton est masqué).

        Args:
            action: "noter" (ajouter une difficulté) ou "lire" (dernières difficultés). Défaut : lire
            outil: Outil concerné (ex. rechercher_legifrance). Obligatoire pour noter ; filtre pour lire.
            probleme: Pour noter : ce qui s'est passé, avec les paramètres utilisés (2000 caractères max).
            piste: Pour noter, optionnel : contournement trouvé ou amélioration suggérée.
            nombre: Pour lire : nombre de difficultés (les plus récentes d'abord, 200 max). Défaut : 20
        """
        try:
            if action == "noter":
                if not (outil or "").strip() or not (probleme or "").strip():
                    raise ToolError("Pour noter, indiquer outil et probleme.")
                return {"note": noter(outil, probleme, piste), "fichier": FICHIER_CARNET}
            if action == "lire":
                entrees = lire(outil, nombre)
                return {"difficultes": entrees} if entrees else {"difficultes": [], "remarque": "Carnet vide."}
        except (OSError, sqlite3.Error) as e:
            raise ToolError(f"Carnet illisible ou non modifiable : {e}")
        raise ToolError("action doit valoir noter ou lire.")
