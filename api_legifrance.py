#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Client pour l'API Légifrance via PISTE.
Documentation de l'API Légifrance : https://piste.gouv.fr/api-dila-legifrance/

Copyright (c) 2025 Jean-Michel Tanguy
Licensed under the MIT License (see LICENSE file)

Remarques :
   Certaines parties de ce code ont été développées avec l’aide de Vibe Coding
   et d’outils d’intelligence artificielle.
"""

import re

import requests
import piste_http
from piste_http import ErreurApi, statut_de
from client_piste import ClientPiste
from nettoyage import ajouter_liens, dates_lisibles, date_iso
from options_legifrance import construire_filtres, normaliser_tri
from outils_communs import normaliser, normaliser_numero, trouver
from datetime import date
from typing import Any, Dict, List, Optional

FONDS = (
    "ALL", "JORF", "CNIL", "CETAT", "JURI", "JUFI", "CONSTIT", "KALI", "CODE_DATE",
    "CODE_ETAT", "LODA_DATE", "LODA_ETAT", "CIRC", "ACCO",
)
TYPES_RECHERCHE = (
    "UN_DES_MOTS", "EXACTE", "TOUS_LES_MOTS_DANS_UN_CHAMP", "AUCUN_DES_MOTS",
    "AUCUNE_CORRESPONDANCE_A_CETTE_EXPRESSION",
)
TYPES_CHAMP = (
    "ALL", "TITLE", "TABLE", "NOR", "NUM", "ADVANCED_TEXTE_ID", "NUM_DELIB", "NUM_DEC",
    "NUM_ARTICLE", "ARTICLE", "MINISTERE", "VISA", "NOTICE", "VISA_NOTICE", "TRAVAUX_PREP",
    "SIGNATURE", "NOTA", "NUM_AFFAIRE", "ABSTRATS", "RESUMES", "TEXTE", "ECLI", "NUM_LOI_DEF",
    "TYPE_DECISION", "NUMERO_INTERNE", "REF_PUBLI", "RESUME_CIRC", "TEXTE_REF",
    "TITRE_LOI_DEF", "RAISON_SOCIALE", "MOTS_CLES", "IDCC",
)
# Facette de date à utiliser selon le fonds (les autres fonds ignorent les dates).
FACETTE_DATE = {
    **dict.fromkeys(("JORF", "LODA_DATE", "LODA_ETAT"), "DATE_PUBLICATION"),
    **dict.fromkeys(("JURI", "CETAT", "JUFI", "CONSTIT"), "DATE_DECISION"),
    **dict.fromkeys(("KALI", "CIRC", "ACCO"), "DATE_SIGNATURE"),
}


def construire_requete_recherche(query, fond, field_type, search_type, code, filters,
                                 date_start, date_end, page_number, page_size, sort,
                                 operator, advanced_search, en_vigueur_seulement) -> Dict[str, Any]:
    """Construit le corps JSON de la requête POST /search de Légifrance."""
    fond = fond or "ALL"
    if fond not in FONDS:
        raise ValueError(f"Fond invalide. Utilisez une des valeurs: {list(FONDS)}")
    if search_type not in TYPES_RECHERCHE:
        raise ValueError(f"Type de recherche invalide. Utilisez une des valeurs: {list(TYPES_RECHERCHE)}")
    if field_type not in TYPES_CHAMP:
        raise ValueError(f"Type de champ invalide. Utilisez une des valeurs: {list(TYPES_CHAMP)}")
    if operator not in ("ET", "OU"):
        raise ValueError("L'opérateur doit être 'ET' ou 'OU'")

    filtres: List[Dict[str, Any]] = []
    if fond in ("CODE_ETAT", "CODE_DATE") and code:
        # Constaté sur l'API réelle : CODE_DATE n'accepte que NOM_CODE (TEXT_NOM_CODE y provoque
        # une erreur 500) ; CODE_ETAT ne filtre bien qu'avec TEXT_NOM_CODE.
        facette = "NOM_CODE" if fond == "CODE_DATE" else "TEXT_NOM_CODE"
        filtres.append({"facette": facette, "valeurs": [code]})
    filtres += construire_filtres(fond, filters)
    if date_start and fond in FACETTE_DATE:
        dates = {"start": date_start}
        if date_end is not None:
            dates["end"] = date_end
        filtres.append({"facette": FACETTE_DATE[fond], "dates": dates})
    # Filtre « en vigueur » : seulement pour les fonds par état juridique, et
    # désactivable. (L'original le forçait aussi pour JORF et *_DATE, ce qui
    # rendait introuvables les versions passées et les textes abrogés.)
    if en_vigueur_seulement and fond in ("CODE_ETAT", "LODA_ETAT"):
        filtres.append({"facette": "ARTICLE_LEGAL_STATUS", "valeurs": ["VIGUEUR"]})

    recherche: Dict[str, Any] = {
        "champs": [{
            "typeChamp": field_type,
            "criteres": [{"valeur": query, "typeRecherche": search_type, "operateur": "ET"}],
            "operateur": "ET",
        }],
        "filtres": filtres,
        "pageNumber": page_number,
        "pageSize": max(1, min(page_size, 50)),
        "operateur": operator,
        "sort": normaliser_tri(fond, sort)[0],
        "secondSort": "DATE_DESC",
        "typePagination": "DEFAUT",
    }
    if advanced_search:
        recherche["fromAdvancedRecherche"] = True
    return {"fond": fond, "recherche": recherche}


# Identifiant (début) -> (chemin de consultation, nom du paramètre qui porte l'identifiant).
# L'ordre compte seulement si deux préfixes peuvent se recouvrir (ce n'est pas le cas
# aujourd'hui) ; JORFSCTA est traité à part dans consulter.
PREFIXES_CONSULTATION = (
    (("LEGIARTI", "JORFARTI", "KALIARTI"), "/consult/getArticle", "id"),  # article
    (("LEGITEXT",), "/consult/legiPart", "textId"),  # texte consolidé
    # Jurisprudence : judiciaire, Conseil d'État, Conseil constitutionnel, juridictions financières
    (("JURITEXT", "CETATEXT", "CONSTEXT", "JUFITEXT"), "/consult/juri", "textId"),
    (("LEGISCTA",), "/consult/getSectionByCid", "cid"),  # section (toutes ses versions)
    (("CNILTEXT",), "/consult/cnil", "textId"),
    (("KALITEXT",), "/consult/kaliText", "id"),
    (("ACCOTEXT",), "/consult/acco", "id"),
    (("JORFTEXT", "JORFCONT"), "/consult/jorf", "textCid"),
)


class LegifranceAPI(ClientPiste):
    """
    Client pour l'API Légifrance (textes, codes, jurisprudence, JORF). Jeton,
    en-têtes et appels authentifiés : voir client_piste.ClientPiste.
    """

    SOUS_CHEMIN_API = "/dila/legifrance/lf-engine-app"
    ENTETES_JETON = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }
    ENTETES_API = {"Content-Type": "application/json", "Accept": "application/json"}

    def rechercher(
        self,
        query: Optional[str] = None,
        fond: Optional[str] = "ALL",
        field_type: str = "ALL",
        search_type: str = "TOUS_LES_MOTS_DANS_UN_CHAMP",
        code: Optional[str] = None,
        filters: Optional[Dict[str, List[str]]] = None,
        date_start: Optional[str] = None,
        date_end: Optional[str] = None,
        page_number: int = 0,
        page_size: int = 10,
        sort: Optional[str] = None,
        operator: str = "ET",
        advanced_search: bool = False,
        clean: bool = True,
        en_vigueur_seulement: bool = True,
        ) -> Any:
        """
        Recherche dans l'API Légifrance (POST /search).

        Les valeurs permises par fonds (facettes, tris, champs) se lisent avec l'outil MCP
        options_recherche et dans options_legifrance ; l'API complète est décrite par
        Légifrance.json. Une valeur hors liste lève ValueError avant tout appel.

        Args:
            query: Termes recherchés (obligatoire).
            fond: ALL (défaut), JORF, CNIL, CETAT, JURI, JUFI, CONSTIT, KALI, CODE_DATE,
                CODE_ETAT, LODA_DATE, LODA_ETAT, CIRC ou ACCO.
            field_type: Champ visé (ALL par défaut, TITLE, ARTICLE, NOR, NUM, IDCC…) :
                voir TYPES_CHAMP.
            search_type: TOUS_LES_MOTS_DANS_UN_CHAMP (défaut), UN_DES_MOTS, EXACTE,
                AUCUN_DES_MOTS ou AUCUNE_CORRESPONDANCE_A_CETTE_EXPRESSION.
            code: Nom du code (« Code civil »), seulement pour CODE_DATE et CODE_ETAT.
            filters: Facettes propres au fonds : {"NATURE": ["LOI", "ORDONNANCE"]} ou, pour
                une période, {"facette": {"debut": "AAAA-MM-JJ", "fin": "AAAA-MM-JJ"}}.
                Une facette inconnue du fonds lève ValueError (Légifrance répondrait 500).
            date_start: Date AAAA-MM-JJ de début ou de référence ; sans effet hors des fonds
                qui ont une facette de date (JORF, LODA_*, JURI, CETAT, JUFI, CONSTIT, KALI,
                CIRC, ACCO).
            date_end: Fin de l'intervalle (avec date_start).
            page_number: Numéro de page, la première vaut 0.
            page_size: Résultats par page, plafonné à 50 (défaut 10).
            sort: Tri propre au fonds (PERTINENCE si None) ; un tri par date d'un autre
                fonds est converti.
            operator: ET (défaut) ou OU, entre les champs de recherche.
            advanced_search: True : mode recherche avancée.
            clean: True (défaut) : réponse allégée (voir clean) ; False : réponse brute.
            en_vigueur_seulement: True (défaut) : seulement les articles en vigueur, pour
                CODE_ETAT et LODA_ETAT (les fonds *_DATE et JORF servent à retrouver les
                versions passées ou abrogées).

        Returns:
            Dict de la réponse (totalResultNumber, results…). Si la réponse est vide :
            {"totalResultNumber": 0, "results": []}.

        Raises:
            ValueError: query absent, ou fond, type, champ, opérateur, facette ou tri invalide.
            ErreurApi: erreur de l'API ou du réseau (attribut statut : code HTTP s'il existe).
        """
        endpoint = f"{self.api_url}/search"

        # Mode simple : construire la requête à partir des paramètres
        if query is None:
            raise ValueError("Le paramètre 'recherche' doit être fourni")

        payload = construire_requete_recherche(
            query, fond, field_type, search_type, code, filters, date_start, date_end,
            page_number, page_size, sort, operator, advanced_search, en_vigueur_seulement,
        )

        try:
            response = self._requete("POST", endpoint, json=payload)
            response.raise_for_status()
            donnees = response.json()
            summary = self.clean(donnees) if clean else donnees
            return summary if summary else {"totalResultNumber": 0, "results": []}

        except requests.exceptions.RequestException as e:
            raise ErreurApi(f"Erreur lors de la recherche: {e}", statut_de(e)) from e

    def consulter(self, id_: str, clean: bool = True, date_version: Optional[str] = None) -> Any:
        """
        Récupère un article spécifique.
        Voir la documentation pour les types d'identifiants supportés.

        Args:
            id_: Identifiant (LEGIARTI, LEGITEXT, LEGISCTA, JURITEXT, etc.)
            clean: Alléger la réponse (True) ou la renvoyer brute (False)
            date_version: Date AAAA-MM-JJ. Pour un LEGITEXT : texte dans sa version à
                cette date. Pour un article (LEGIARTI) : version de l'article en vigueur
                à cette date. Défaut : aujourd'hui.

        Returns:
            Données de l'article ou du texte
        """
        # Identifiant daté (ex. LEGITEXT000006069565_31-12-2006) : le suffixe JJ-MM-AAAA
        # devient la date de version, sauf si une date est déjà demandée.
        if "_" in id_:
            id_, _, suffixe = id_.partition("_")
            m = re.fullmatch(r"(\d{2})-(\d{2})-(\d{4})", suffixe)
            if m and not date_version:
                date_version = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"

        if date_version and id_.startswith("LEGIARTI"):
            try:
                article = self._article_a_date(self._article_brut(id_), date_version)
            except requests.exceptions.RequestException as e:
                raise ErreurApi(f"Erreur lors de la récupération de l'article : {e}", statut_de(e)) from e
            return self.clean(article) if clean else article

        # Section d'un texte du Journal officiel : l'API renvoie le texte entier,
        # on n'en garde que la section demandée.
        if id_.startswith("JORFSCTA"):
            try:
                texte = self._requete("POST", f"{self.api_url}/consult/jorfPart",
                                      json={"textCid": id_}).json() or {}
            except requests.exceptions.RequestException as e:
                raise ErreurApi(f"Erreur lors de la récupération de l'article : {e}", statut_de(e)) from e
            section = trouver(texte.get("sections") or [], id_)
            resultat = {
                "texte": {k: texte.get(k) for k in ("cid", "title", "nor", "dateTexte", "dateParution", "eli")},
                "section": section if section is not None else texte,
            }
            if section is None:
                resultat["remarque"] = "Section introuvable dans la réponse : texte entier renvoyé."
            return self.clean(resultat) if clean else resultat

        for prefixes, chemin, cle in PREFIXES_CONSULTATION:
            if id_.startswith(prefixes):
                endpoint = f"{self.api_url}{chemin}"
                params = {cle: id_}
                break
        else:
            # L'original envoyait tout identifiant inconnu (dont LEGISCTA) vers le JO,
            # ce qui échouait sans explication claire.
            raise ValueError(
                f"Identifiant '{id_}' non pris en charge. Préfixes acceptés : LEGIARTI, "
                "JORFARTI, KALIARTI (articles), LEGITEXT (texte consolidé), LEGISCTA "
                "(section), JORFSCTA (section du JO), JURITEXT, CETATEXT, CONSTEXT, JUFITEXT (jurisprudence), "
                "CNILTEXT, KALITEXT, ACCOTEXT, JORFTEXT, JORFCONT."
            )
        if chemin == "/consult/legiPart":
            # Texte consolidé (code ou loi) : version du jour, ou à la date demandée
            params["date"] = date_version or date.today().isoformat()

        try:
            response = self._requete("POST", endpoint, json=params)
            response.raise_for_status()
            api_response = self.clean( response.json() ) if clean else response.json()
            return api_response

        except requests.exceptions.RequestException as e:
            raise ErreurApi(f"Erreur lors de la récupération de l'article : {e}", statut_de(e)) from e



    # ------------------------------------------------------------------
    # Ajouts locaux : article par code et numéro, versions à une date
    # ------------------------------------------------------------------

    @staticmethod
    def _normaliser(texte: str) -> str:
        return normaliser(texte, apostrophe=" ")

    normaliser_numero = staticmethod(normaliser_numero)

    @staticmethod
    def _versions(article: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Résumé des versions d'un article (id, état, début, fin)."""
        return [
            {"id": v.get("id"), "etat": v.get("etat"),
             "debut": date_iso(v.get("dateDebut")), "fin": date_iso(v.get("dateFin"))}
            for v in (article.get("articleVersions") or [])
        ]

    def appel(self, chemin: str, corps: Optional[Dict[str, Any]] = None, methode: str = "POST") -> Any:
        """Appel brut d'une fonction de l'API Légifrance (POST avec corps JSON, ou GET)."""
        if methode == "GET":
            response = self._requete("GET", f"{self.api_url}{chemin}")
        else:
            response = self._requete("POST", f"{self.api_url}{chemin}", json=corps or {})
        return response.json()

    def trouver_code(self, nom: str) -> Dict[str, Any]:
        """
        Trouve un code par son nom (ex. « Code civil ») via /list/code.
        Renvoie {"id", "titre", "etat"}. Lève ValueError si le nom est ambigu ou inconnu.
        """
        response = self._requete(
            "POST", f"{self.api_url}/list/code",
            json={"codeName": nom, "pageNumber": 1, "pageSize": 50},
        )
        resultats = (response.json() or {}).get("results") or []
        cible = self._normaliser(nom)
        exacts = [r for r in resultats if self._normaliser(r.get("titre", "")) == cible]
        choix = exacts or (resultats if len(resultats) == 1 else [])
        if choix:
            # Plusieurs codes de même nom : préférer celui en vigueur
            choix.sort(key=lambda r: 0 if r.get("etat") == "VIGUEUR" else 1)
            r = choix[0]
            return {"id": r.get("id") or r.get("cid"), "titre": r.get("titre"), "etat": r.get("etat")}
        if not resultats:
            raise ValueError(f"Aucun code ne correspond à « {nom} ». Vérifier son nom exact (ex. « Code civil »).")
        noms = sorted({r.get("titre", "") for r in resultats})[:15]
        raise ValueError(f"Nom de code ambigu « {nom} ». Codes possibles : " + " ; ".join(noms))

    def _article_brut(self, article_id: str) -> Dict[str, Any]:
        response = self._requete("POST", f"{self.api_url}/consult/getArticle", json={"id": article_id})
        article = (response.json() or {}).get("article")
        if not article:
            raise ValueError(f"Article {article_id} introuvable.")
        return article

    def _article_a_date(self, article: Dict[str, Any], jour: str) -> Dict[str, Any]:
        """Renvoie la version de l'article en vigueur à la date jour (AAAA-MM-JJ)."""
        versions = article.get("articleVersions") or []
        for v in versions:
            debut = date_iso(v.get("dateDebut")) or "0000-00-00"
            fin = date_iso(v.get("dateFin")) or "9999-12-31"
            if debut <= jour < fin:
                if v.get("id") and v["id"] != article.get("id"):
                    return self._article_brut(v["id"])
                return article
        raise ValueError(
            f"Aucune version de cet article n'était en vigueur le {jour}. "
            f"Versions connues : {self._versions(article)}"
        )

    def article_de_code(self, code: str, numero: str, date_version: Optional[str] = None,
                        clean: bool = True) -> Dict[str, Any]:
        """
        Article d'un code par son numéro (ex. code="Code civil", numero="1240").
        Sans date : version en vigueur aujourd'hui (ou, à défaut, la dernière connue,
        signalée comme telle). Avec date (AAAA-MM-JJ) : version en vigueur à cette date.
        """
        numero = numero.strip()
        if numero.lower().startswith("article "):
            numero = numero[8:].strip()
        numero = self.normaliser_numero(numero)
        code_info = self.trouver_code(code)
        article = None
        remarque = None

        # 1. Article en vigueur aujourd'hui (méthode directe de l'API)
        try:
            response = self._requete(
                "POST", f"{self.api_url}/consult/getArticleWithIdAndNum",
                json={"id": code_info["id"], "num": numero},
            )
            article = (response.json() or {}).get("article")
        except piste_http.PisteErreur as e:
            if e.response is None or e.response.status_code not in (400, 404):
                raise

        # 2. Sinon (article abrogé ou en vigueur différée) : recherche par numéro
        if not article:
            brut = self.rechercher(
                query=numero, fond="CODE_ETAT", field_type="NUM_ARTICLE",
                search_type="EXACTE", code=code_info["titre"],
                en_vigueur_seulement=False, clean=False, page_size=20,
            )
            candidats = []

            def parcourir(n):
                if isinstance(n, dict):
                    if str(n.get("id", "")).startswith("LEGIARTI") and str(n.get("num", "")).strip() == numero:
                        candidats.append(n["id"])
                    for v in n.values():
                        parcourir(v)
                elif isinstance(n, list):
                    for v in n:
                        parcourir(v)

            parcourir(brut)
            if not candidats:
                raise ValueError(
                    f"Article {numero} introuvable dans « {code_info['titre']} » (ni en vigueur, ni abrogé)."
                )
            article = self._article_brut(candidats[0])
            if not date_version:
                remarque = (
                    "Cet article n'a pas de version en vigueur aujourd'hui (abrogé, ou entrée en "
                    "vigueur différée). Vérifier son état (etat) et ses versions."
                )

        if date_version:
            article = self._article_a_date(article, date_version)

        versions = ajouter_liens(self._versions(article))
        resultat = {
            "code": code_info["titre"],
            "code_id": code_info["id"],
            "date_demandee": date_version or "aujourd'hui",
            "article": self.clean(article) if clean else article,
            "toutes_les_versions": versions,
        }
        if remarque:
            resultat["remarque"] = remarque
        return resultat

    # Clés gardées par clean(). Élargi localement : l'original supprimait le
    # numéro d'article, l'état (en vigueur / abrogé), les dates de version,
    # l'ECLI et le nombre total de résultats.
    CLES_GARDEES = frozenset({
        # identification
        "id", "cid", "idTexte", "textCid", "nor", "ecli", "num", "numero",
        "numeroAffaire", "numParution", "idcc",
        # titres et contenu
        "title", "titre", "titreTexte", "text", "texte", "content", "values",
        "nota", "sommaire", "resume", "intitule",
        # nature et état
        "nature", "type", "etat", "legalStatus", "origine", "origin",
        # dates
        "date", "dateTexte", "datePublication", "dateSignature", "dateDecision",
        "dateDebut", "dateFin", "dateVersion", "startDate", "endDate",
        "dateParution",
        # jurisprudence
        "juridiction", "natureJuridiction", "formation", "solution",
        "president", "avocats", "rapporteur", "commissaireGvt", "siegeAppel",
        # versions et contexte
        "version", "cidTexte", "sectionParentTitre", "fullSectionsTitre", "surtitre",
        "versionArticle", "dateDebutVersion", "dateFinVersion", "textAbroge", "eli",
        "lastUpdate", "modifDate", "jurisDate", "jurisState", "visa", "signers",
        # recherche
        "totalResultNumber",
    })

    def _preparer(self, x):
        """Après allègement : dates lisibles et lien Légifrance à côté de chaque identifiant."""
        return ajouter_liens(dates_lisibles(x))
