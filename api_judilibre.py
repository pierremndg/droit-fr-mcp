#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Client pour l'API JudiLibre via PISTE.
Documentation de l'API JudiLibre : https://piste.gouv.fr/api-judilibre/

Copyright (c) 2025 Jean-Michel Tanguy
Licensed under the MIT License (see LICENSE file)

Remarques :
   Certaines parties de ce code ont été développées avec l’aide de Vibe Coding
   et d’outils d’intelligence artificielle.
"""

import requests
from piste_http import ErreurApi, statut_de
from client_piste import ClientPiste
from nettoyage import ajouter_liens_judilibre
from typing import Any, Dict, List, Optional

# Zones d'une décision que l'on peut lire séparément
PARTIES = ("introduction", "expose", "moyens", "motivations", "dispositif", "annexes")


def verifier_parties(parties: List[str]) -> None:
    """Lève ValueError si une partie demandée n'existe pas."""
    inconnues = [p for p in parties if p not in PARTIES]
    if inconnues:
        raise ValueError(
            f"Partie(s) inconnue(s) : {', '.join(inconnues)}. Valeurs possibles : {', '.join(PARTIES)}."
        )


# Taxonomies connues et leur description (renvoyé par taxonomie() sans argument)
TAXONOMY_DESCRIPTIONS = {
    "type": "Types de décision (arrêt, ordonnance, QPC, etc.)",
    "jurisdiction": "Juridictions (Cour de cassation, cours d'appel, tribunaux, etc.)",
    "chamber": "Chambres de la Cour de cassation (civile, sociale, criminelle, etc.)",
    "formation": "Formations des juridictions",
    "publication": "Niveaux de publication (bulletin, rapport, lettre, etc.)",
    "theme": "Matières juridiques (nomenclature Cour de cassation)",
    "solution": "Types de solution (cassation, rejet, annulation, etc.)",
    "field": "Champs et zones de contenu (exposé, moyens, motivations, dispositif, etc.)",
    "zones": "Zones de contenu des décisions",
    "location": "Codes des sièges de juridiction (cours d'appel, tribunaux)",
    "filetype": "Types de documents associés (rapports, avis, communiqués, etc.)",
}


class JudilibreAPI(ClientPiste):
    """
    Client pour l'API Judilibre (décisions de la Cour de cassation et des juridictions
    judiciaires). Jeton, en-têtes et appels authentifiés : voir client_piste.ClientPiste.
    """

    SOUS_CHEMIN_API = "/cassation/judilibre/v1.0"
    ENTETES_JETON = {"Accept": "application/json"}
    ENTETES_API = {}

    def rechercher(
        self,
        query: Optional[str] = None,
        field: Optional[List[str]] = None,
        operator: str = "and",
        type: Optional[List[str]] = None,
        theme: Optional[List[str]] = None,
        chamber: Optional[List[str]] = None,
        formation: Optional[List[str]] = None,
        jurisdiction: Optional[List[str]] = None,  # None : toutes les juridictions judiciaires
        location: Optional[List[str]] = None,
        publication: Optional[List[str]] = None,
        solution: Optional[List[str]] = None,
        date_start: Optional[str] = None,
        date_end: Optional[str] = None,
        sort: str = "scorepub",
        order: str = "desc",
        page_size: int = 50,
        page: int = 0,
        resolve_references: bool = True,
        withFileOfType: Optional[List[str]] = None,
        particularInterest: bool = False,
        clean: bool = True,
    ) -> Any:
        """
        Recherche dans les décisions de la Cour de cassation et des juridictions
        judiciaires (Judilibre).

        Les valeurs acceptées par les filtres se lisent avec taxonomie() ; les clés des
        chambres (civ1, soc, cr, comm…) sont décrites par l'outil MCP options_recherche.

        Args:
            query: Termes recherchés. Vide : l'API renvoie un résultat vide.
            field: Zones ciblées (expose, moyens, motivations, dispositif, annexes, sommaire,
                titrage, visa…). Défaut : tout le texte, sans les métadonnées.
            operator: « and » (tous les termes, défaut), « or » (un des termes) ou « exact »
                (expression exacte).
            type: Natures de décision (arret, qpc, ordonnance…).
            theme: Matières (nomenclature de la Cour de cassation).
            chamber: CLÉS des chambres (civ1, civ2, civ3, comm, soc, cr, pl, mi…), pas leurs intitulés.
            formation: Formations de jugement.
            jurisdiction: Juridictions (cc, ca, tj, tcom). Défaut : None, soit les quatre.
                Une liste vide n'envoie aucun filtre.
            location: Codes de sièges (ex. tj33063), voir taxonomie("location", context_value="ca" ou "tj").
            publication: Niveaux de publication (b, r, l, c…).
            solution: Solutions (cassation, rejet, annulation, irrecevabilite…).
            date_start, date_end: Intervalle de dates (AAAA-MM-JJ ou ISO 8601 complet).
            sort: « scorepub » (pertinence puis publication, défaut), « score » ou « date ».
            order: « desc » (défaut) ou « asc ».
            page_size: Résultats par page (50 au maximum, défaut 50).
            page: Numéro de page, la première vaut 0.
            resolve_references: True (défaut) : l'API joint l'intitulé complet des clés.
            withFileOfType: Types de documents associés (prep_rapp, prep_avis, comm_comm…).
            particularInterest: True : seulement les décisions d'intérêt particulier.
            clean: True (défaut) : réponse allégée (voir clean) ; False : réponse brute.

        Returns:
            Page de résultats (searchPage de l'API) : dict avec total, page, results…

        Raises:
            ValueError: operator, sort ou order invalide.
            ErreurApi: erreur de l'API ou du réseau (attribut statut : code HTTP s'il existe).
        """
       
        page_size = max(1, min(page_size, 50))  # entre 1 et le plafond de 50

        if operator not in ["or", "and", "exact"]:
            raise ValueError("operator doit être 'or', 'and' ou 'exact'")

        if sort not in ["score", "scorepub", "date"]:
            raise ValueError("sort doit être 'score', 'scorepub' ou 'date'")

        if order not in ["asc", "desc"]:
            raise ValueError("order doit être 'asc' ou 'desc'")

        # Construction de l'URL et des paramètres
        endpoint = f"{self.api_url}/search"

        # Paramètres de requête
        params = {
            "operator": operator,
            "sort": sort,
            "order": order,
            "page_size": page_size,
            "page": page,
            "resolve_references": "true" if resolve_references else "false",
            "particularInterest": "true" if particularInterest else "false",
        }

        # Paramètres facultatifs, dans l'ordre d'envoi
        if jurisdiction is None:
            jurisdiction = ["cc", "ca", "tj", "tcom"]  # défaut : toutes les juridictions
        for cle, valeur in (
            ("query", query), ("field", field), ("type", type), ("theme", theme),
            ("chamber", chamber), ("formation", formation), ("jurisdiction", jurisdiction),
            ("location", location), ("publication", publication), ("solution", solution),
            ("date_start", date_start), ("date_end", date_end),
            ("withFileOfType", withFileOfType),
        ):
            if valeur:
                params[cle] = valeur

        try:
            response = self._requete("GET", endpoint, params=params)
            response.raise_for_status()
            donnees = response.json()
            return self.clean(donnees) if clean else donnees

        except requests.exceptions.RequestException as e:
            raise ErreurApi(f"Erreur lors de la recherche Judilibre : {e}", statut_de(e)) from e
        except (ValueError, ErreurApi):
            raise  # paramètre invalide ou erreur déjà qualifiée : on garde le message
        except Exception as e:
            raise ErreurApi(f"Erreur inattendue lors de la recherche : {e}") from e

    def consulter(
        self,
        decision_id: str,
        resolve_references: bool = False,
        query: Optional[str] = None,
        operator: str = "and",
        clean: bool = True,
    ) -> Any:
        """
        Contenu intégral d'une décision : métadonnées (juridiction, chambre, formation,
        numéro de pourvoi, ECLI, publication, solution, date), texte et délimitation de ses
        zones (introduction, exposé, moyens, motivations, dispositif, annexes), titrage,
        sommaire, documents associés, textes appliqués et rapprochements.

        Args:
            decision_id: Identifiant de la décision (obligatoire).
            resolve_references: True : l'API joint l'intitulé complet des clés (défaut False).
            query: Termes à surligner dans le texte (balises <em>).
            operator: « and » (défaut), « or » ou « exact », pour les termes de query.
            clean: True (défaut) : réponse allégée (voir clean) ; False : réponse brute.

        Returns:
            La décision complète (decisionFull de l'API).

        Raises:
            ValueError: decision_id vide ou operator invalide.
            ErreurApi: erreur de l'API ou du réseau (attribut statut : code HTTP s'il existe).

        Exemple :
            decision = api.consulter("5fca1a2b1f63b92bb0f2d1c4", resolve_references=True)
        """
        if not decision_id or not decision_id.strip():
            raise ValueError(
                "L'identifiant de la décision est obligatoire et ne peut pas être vide"
            )

        if operator not in ["or", "and", "exact"]:
            raise ValueError("operator doit être 'or', 'and' ou 'exact'")

        endpoint = f"{self.api_url}/decision"
        params = {
            "id": decision_id,
            "resolve_references": "true" if resolve_references else "false",
        }

        # Ajouter les paramètres optionnels de recherche
        if query:
            params["query"] = query
            params["operator"] = operator

        try:
            response = self._requete("GET", endpoint, params=params)
            response.raise_for_status()
            donnees = response.json()
            return self.clean(donnees) if clean else donnees

        except requests.exceptions.RequestException as e:
            raise ErreurApi(
                f"Erreur lors de la récupération de la décision '{decision_id}' : {e}", statut_de(e)
            ) from e
        except (ValueError, ErreurApi):
            raise
        except Exception as e:
            raise ErreurApi(f"Erreur inattendue lors de la récupération de la décision : {e}") from e


    def taxonomie(
        self,
        taxonomy_id: Optional[str] = None,
        key: Optional[str] = None,
        value: Optional[str] = None,
        context_value: Optional[str] = None,
    ) -> Any:
        """
        Listes de termes qui servent de filtres à la recherche (taxonomies de Judilibre).

        Taxonomies : type, jurisdiction, chamber, formation, publication, theme, solution,
        field, zones, location, filetype. Judilibre ne couvre pas l'ordre administratif.

        Args:
            taxonomy_id: Taxonomie à lire. Omis : renvoie le dict TAXONOMY_DESCRIPTIONS
                {nom de taxonomie: description}, sans appel à l'API.
            key: Clé dont on veut l'intitulé (exige taxonomy_id).
            value: Intitulé dont on veut la clé (exige taxonomy_id) ; exclusif avec key.
            context_value: Contexte de certaines taxonomies : chamber (cc ou ca) et
                location (ca ou tj). Transmis tel quel, sans valeur par défaut.

        Returns:
            Ce que renvoie l'API : la liste des termes de la taxonomie, ou le terme
            demandé avec key ou value.

        Raises:
            ValueError: key et value ensemble, ou key/value sans taxonomy_id.
            ErreurApi: erreur de l'API ou du réseau (attribut statut : code HTTP s'il existe).

        Exemples :
            api.taxonomie("jurisdiction")
            api.taxonomie("jurisdiction", key="cc")
            api.taxonomie("jurisdiction", value="cour de cassation")
            api.taxonomie("location", context_value="tj")
        """
        endpoint = f"{self.api_url}/taxonomy"
        params = {}

        # Validation des paramètres
        if key and value:
            raise ValueError("Les paramètres 'key' et 'value' sont mutuellement exclusifs")

        if (key or value) and not taxonomy_id:
            raise ValueError("Le paramètre 'taxonomy_id' est requis avec 'key' ou 'value'")

        # Construction des paramètres
        if taxonomy_id:
            params["id"] = taxonomy_id

        if key:
            params["key"] = key

        if value:
            params["value"] = value

        if context_value:
            params["context_value"] = context_value

        if not params:
            # Aucun paramètre : liste des taxonomies, sans appel à l'API
            return dict(TAXONOMY_DESCRIPTIONS)

        try:
            response = self._requete("GET", endpoint, params=params)
            response.raise_for_status()
            donnees = response.json()
            # Le résultat est dans « result » quand l'API l'enveloppe ; sinon la réponse entière
            return donnees.get("result", donnees) if isinstance(donnees, dict) else donnees

        except requests.exceptions.RequestException as e:
            if taxonomy_id:
                raise ErreurApi(
                    f"Erreur lors de la récupération de la taxonomie '{taxonomy_id}': {e}",
                    statut_de(e),
                ) from e
            else:
                raise ErreurApi(
                    f"Erreur lors de la récupération des taxonomies: {e}", statut_de(e)
                ) from e


    # Clés gardées par clean(). Élargi localement : l'original supprimait l'ECLI,
    # le numéro de pourvoi, le sommaire, les textes visés, les rapprochements,
    # les documents associés et le nombre total de résultats.
    CLES_GARDEES = frozenset({
        # recherche
        "total", "page", "page_size", "next_page", "previous_page", "score",
        # identification
        "id", "ecli", "number", "numbers", "nac", "portalis",
        # juridiction et décision
        "jurisdiction", "chamber", "formation", "location", "type", "theme",
        "publication", "decision_date", "update_date", "solution",
        "solution_alt", "particularInterest", "source", "partial",
        # contenu
        "text", "summary", "title", "visa", "rapprochements", "forward",
        "titlesAndSummaries", "highlights",
        # documents associés et historique
        "files", "name", "url", "date", "timeline",
    })

    def _preparer(self, x):
        """Après allègement : lien de la décision à côté de chaque identifiant Judilibre."""
        return ajouter_liens_judilibre(x)

    # Lecture d'une partie seulement d'une décision
    @classmethod
    def extraire_parties(cls, decision: Dict[str, Any], parties: List[str]) -> Dict[str, Any]:
        """
        Découpe le texte d'une décision brute selon ses zones (introduction, expose,
        moyens, motivations, dispositif, annexes). Renvoie {"parties": {...}} et,
        si le découpage n'existe pas pour cette décision, le texte entier avec un avertissement.
        """
        verifier_parties(parties)
        texte = decision.get("text") or ""
        zones = decision.get("zones") or {}
        if not isinstance(zones, dict) or not zones:
            return {
                "avertissement": "Découpage en parties indisponible pour cette décision (souvent les "
                                 "décisions anciennes) : texte intégral renvoyé.",
                "texte_integral": texte,
            }
        resultat = {}
        for partie in parties:
            segments = zones.get(partie) or []
            if isinstance(segments, dict):
                segments = [segments]
            morceaux = [
                texte[s["start"]:s["end"]].strip()
                for s in segments
                if isinstance(s, dict) and isinstance(s.get("start"), int) and isinstance(s.get("end"), int)
            ]
            resultat[partie] = "\n\n".join(m for m in morceaux if m) or None
        absentes = [p for p, v in resultat.items() if v is None]
        sortie = {"parties": resultat}
        if absentes:
            sortie["remarque"] = f"Partie(s) absente(s) de cette décision : {', '.join(absentes)}."
        return sortie
