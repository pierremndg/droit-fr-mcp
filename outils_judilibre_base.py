# -*- coding: utf-8 -*-
"""
Outils Judilibre de base : taxonomie, recherche de jurisprudence, lecture d'une décision.

Outils : obtenir_taxonomie_judilibre, rechercher_jurisprudence_judilibre,
consulter_decision_judilibre.
"""

from typing import Any, Optional

from fastmcp.exceptions import ToolError

import api_judilibre
from outils_communs import liste as _liste, verifier_date as _verifier_date
from outils_judilibre import ID_JUDILIBRE, chercher_par_numero, documents


def enregistrer(mcp, aides) -> None:
    """Déclare les outils de ce module sur le serveur MCP."""

    @mcp.tool
    def obtenir_taxonomie_judilibre(
        taxonomy_id: Optional[str] = None,
        key: Optional[str] = None,
        value: Optional[str] = None,
        context_value: Optional[str] = None,
    ) -> Any:
        """
        Récupère les valeurs valides pour les filtres de recherche Judilibre (juridictions, chambres, solutions, etc.).
        Utiliser les ressources en priorité pour connaître les valeurs possibles avant d'utiliser cette fonction.

        Args:
            taxonomy_id: Type de taxonomie (jurisdiction, chamber, solution, theme, location, etc.)
            key: Clé pour obtenir l'intitulé complet
            value: Intitulé pour obtenir la clé
            context_value: Contexte pour certaines taxonomies (cc, ca, tj)

        Returns:
            Données de taxonomie (liste ou dict selon les paramètres)

        Exemples d'usage:
            - obtenir_taxonomie_judilibre() → toutes les taxonomies
            - obtenir_taxonomie_judilibre(taxonomy_id="chamber", context_value="cc") → chambres Cour de cassation
            - obtenir_taxonomie_judilibre(taxonomy_id="location", context_value="ca") → cours d'appel

        Valeurs possibles : outil options_recherche, ou ressources :
            - judilibre://documentation/juridictions - Juridictions disponibles
            - judilibre://documentation/chambres - Chambres de la Cour de cassation
            - judilibre://documentation/solutions - Types de solutions
        """
        aides.logger.debug(
            "APPEL: obtenir_taxonomie_judilibre(taxonomy_id=%r, key=%r, value=%r, context_value=%r)",
            taxonomy_id, key, value, context_value,
        )

        judilibreapi = aides.judi()

        try:
            return judilibreapi.taxonomie(
                taxonomy_id=taxonomy_id, key=key, value=value, context_value=context_value
            )
        except Exception as e:
            aides.logger.error("Erreur lors de la récupération de la taxonomie : %s", type(e).__name__)
            raise ToolError(f"Erreur taxonomie Judilibre : {e}")

    @mcp.tool
    def rechercher_jurisprudence_judilibre(
        recherche: Optional[str] = None,
        juridiction: Optional[str] = None,
        localisation: Optional[str] = None,
        chambre: Optional[str] = None,
        type_decision: Optional[str] = None,
        theme: Optional[str] = None,
        solution: Optional[str] = None,
        date_debut: Optional[str] = None,
        date_fin: Optional[str] = None,
        tri: str = "scorepub",
        ordre: str = "desc",
        nombre_resultats: int = 20,
        page: int = 0,
        publication: Optional[str] = None,
        operateur: str = "and",
        champs: Optional[str] = None,
        interet_particulier: bool = False,
        avec_documents: Optional[str] = None,
        brut: bool = False,
    ) -> Any:
        """
        Recherche de jurisprudence dans la base Judilibre (décisions des juridictions JUDICIAIRES :
        Cour de cassation, cours d'appel, tribunaux judiciaires, tribunaux de commerce).
        Pour la justice administrative (Conseil d'État, CAA, TA), utiliser rechercher_legifrance avec fond="CETAT".
        À utiliser en priorité pour la recherche jurisprudentielle.

        Args:
            recherche: Texte de recherche
            juridiction: Code juridiction (cc, ca, tj, tcom). Défaut : None (recherche dans toutes les juridictions)
            localisation: Code siège. Format varie selon juridiction (très nombreux, donc à utiliser que si nécessaire). Défaut : None
                Exemples: "ca_paris", "tj06088" (Nice), "ca_lyon"
                Utiliser obtenir_taxonomie_judilibre(taxonomy_id="location", context_value="ca" ou "tj")
            chambre: Code chambre - CLÉS: "pl", "mi", "civ1", "civ2", "civ3", "comm", "soc", "cr" Défaut : None
                ⚠️ Utiliser les CLÉS, pas les noms complets
            type_decision: Type de décision. Valeurs: arret, ordonnance, qpc, saisie. Défaut : None
            theme: Code matière juridique (très nombreux, donc à utiliser que si nécessaire). Défaut : None
                Utiliser obtenir_taxonomie_judilibre(taxonomy_id="theme") pour la liste
            solution: Solution (cassation, rejet, annulation, etc.). Défaut : None
            date_debut: Date début ISO (ex: 2023-01-15). Défaut : None
            date_fin: Date fin ISO (ex: 2023-12-15). Défaut : None
            tri: Ordre de tri. Valeurs: scorepub, score, date. Défaut: "scorepub"
                ⚠️ scorepub classe les arrêts publiés avant les non publiés : pour chercher du récent,
                utiliser "date", et dire quel tri est utilisé.
            ordre: Sens du tri (desc, asc). Défaut: "desc"
            nombre_resultats: Résultats par page (max 50). Défaut: 20
            page: Numéro de page (commence à 0). Défaut : 0
            publication: Niveau(x) de publication, séparés par des virgules : b (Bulletin),
                r (Rapport), l (Lettres de chambre), c (Communiqué), n (non publié).
                ⚠️ Ce filtre écarte tous les autres niveaux, y compris les arrêts récents non publiés :
                demander à l'utilisateur avant de l'utiliser, puis l'annoncer. Défaut : None (aucun filtre)
            operateur: Combinaison des mots : "and" (tous), "or" (au moins un), "exact"
                (expression exacte). Défaut : "and"
            champs: Chercher seulement dans certaines parties, séparées par des virgules :
                themes, text, introduction, expose, moyens, motivations, dispositif, annexes,
                visa, summary. Ex. "motivations,dispositif". Défaut : tout le texte
            interet_particulier: True pour ne garder que les décisions signalées comme
                présentant un intérêt particulier. Défaut : False
            avec_documents: Ne garder que les décisions accompagnées de documents, séparés par
                des virgules : prep_rapp (rapport du rapporteur), prep_avis (avis de l'avocat
                général), prep_oral, comm_comm (communiqué), comm_note (note explicative),
                comm_nora, comm_lett, comm_trad. Défaut : None
            brut: True pour recevoir la réponse complète de l'API, sans allègement. Défaut: False

        Returns:
            total (nombre de décisions trouvées), next_page, et la liste des décisions
            (id, ecli, number, decision_date, solution, summary, highlights…).
            Utiliser consulter_decision_judilibre(id) pour le texte complet.

        Valeurs possibles : outil options_recherche, ou ressources :
            - judilibre://documentation/juridictions - Codes de juridictions
            - judilibre://documentation/chambres - Codes de chambres
            - judilibre://documentation/localisations - Codes de localisations (sièges)
            - judilibre://documentation/types-decision - Types de décision
            - judilibre://documentation/themes - Thèmes (matières juridiques)
            - judilibre://documentation/solutions - Types de solutions
            - judilibre://documentation/options-tri - Options de tri (tri + ordre)
        """

        judilibreapi = aides.judi()

        # Dates contrôlées avant l'envoi : un appel refusé par l'API gâcherait du quota.
        date_debut = _verifier_date(date_debut, "date_debut")
        date_fin = _verifier_date(date_fin, "date_fin")

        try:
            # Conversion des paramètres en listes si fournis
            jurisdiction_list = [juridiction] if juridiction else ["cc", "ca", "tj", "tcom"] # Par défaut toutes les juridictions
            location_list = [localisation] if localisation else None
            chamber_list = [chambre] if chambre else None
            type_list = [type_decision] if type_decision else None
            theme_list = [theme] if theme else None
            solution_list = [solution] if solution else None

            results = judilibreapi.rechercher(
                query=recherche,
                jurisdiction=jurisdiction_list,
                location=location_list,
                chamber=chamber_list,
                type=type_list,
                theme=theme_list,
                solution=solution_list,
                date_start=date_debut,
                date_end=date_fin,
                sort=tri,
                order=ordre,
                page_size=nombre_resultats,
                page=page,
                resolve_references=True,  # Obtenir les intitulés complets
                publication=_liste(publication),
                operator=operateur,
                field=_liste(champs),
                particularInterest=interet_particulier,
                withFileOfType=_liste(avec_documents),
                clean=not brut,
            )
        except Exception as e:
            aides.logger.error("Erreur lors de la recherche Judilibre : %s", type(e).__name__)
            raise ToolError(f"Erreur lors de la recherche Judilibre : {e}")

        # Filtres réellement envoyés, affichés dans chaque réponse pour que rien ne soit écarté en silence.
        filtres = {nom: val for nom, val in (
            ("juridiction", juridiction), ("localisation", localisation), ("chambre", chambre),
            ("type_decision", type_decision), ("theme", theme), ("solution", solution),
            ("date_debut", date_debut), ("date_fin", date_fin), ("publication", publication),
            ("champs", champs), ("avec_documents", avec_documents)) if val}
        if interet_particulier:
            filtres["interet_particulier"] = True
        info = {"filtres": filtres or "aucun",
                "tri": f"{tri} ({ordre})",
                "note_tri": ("scorepub : arrêts publiés classés avant les non publiés" if tri == "scorepub"
                             else "tri sans priorité de publication")}
        if not isinstance(results, dict) or not results:
            results = {"total": 0, "results": []}
        return {"filtres_appliques": info, **results}

    @mcp.tool
    def consulter_decision_judilibre(
        decision_id: str,
        parties: Optional[str] = None,
        documents_seulement: bool = False,
        juridiction: Optional[str] = None,
        brut: bool = False,
    ) -> Any:
        """
        Lit une décision de justice dans Judilibre à partir de n'importe quelle référence.

        Cette fonction est la DEUXIÈME ÉTAPE après rechercher_jurisprudence_judilibre() pour obtenir
        le texte complet, et sert aussi à vérifier une référence citée.

        Args:
            decision_id: La référence de la décision, au choix :
                - identifiant Judilibre (champ 'id' des résultats de recherche) ;
                - numéro de pourvoi (ex. « 21-19.900 », « 2119900 ») ;
                - numéro de rôle RG d'une cour d'appel ou d'un tribunal (ex. « 14/04722 ») ;
                - ECLI (ex. « ECLI:FR:CCASS:2022:C300735 »).
                Si plusieurs décisions portent le même numéro, renvoie leur liste (avec leur id).
            parties: Optionnel. Ne renvoyer que certaines parties du texte, séparées par des
                virgules : introduction, expose (faits et procédure), moyens, motivations,
                dispositif, annexes. Ex. "motivations,dispositif" : réponse bien plus courte.
                Défaut : texte intégral
            documents_seulement: True pour ne recevoir que les documents joints à l'arrêt
                (rapport du conseiller, avis de l'avocat général, communiqué, note explicative,
                arrêt traduit…) avec leur lien PDF. Défaut : False
            juridiction: Optionnel, pour une recherche par numéro : cc, ca, tj ou tcom.
            brut: True pour recevoir la réponse complète de l'API, sans allègement. Défaut: False

        Returns:
            La décision complète : texte, ecli, number, solution, summary, visa (textes appliqués),
            rapprochements, documents associés (files).

        """
        aides.logger.debug("APPEL: consulter_decision_judilibre(decision_id=%r)", decision_id)

        if not decision_id or not decision_id.strip():
            raise ToolError("L'identifiant de la décision ne peut pas être vide.")

        judilibreapi = aides.judi()

        try:
            liste_parties = _liste(parties)
            if liste_parties:
                api_judilibre.verifier_parties(liste_parties)  # avant tout appel : ne coûte pas de quota
            ident = decision_id.strip()
            reference = None
            if not ID_JUDILIBRE.match(ident):
                trouve = chercher_par_numero(judilibreapi, ident, juridiction)
                if not trouve["trouve"] or len(trouve["decisions"]) > 1:
                    return trouve
                reference, ident = trouve["numero_cherche"], trouve["decisions"][0]["id"]

            if documents_seulement:
                d = judilibreapi.consulter(decision_id=ident, clean=False) or {}
                docs = documents(d.get("files"))
                return {"decision": {k: d.get(k) for k in ("id", "number", "ecli", "decision_date", "chamber")},
                        "nombre": len(docs), "documents": docs,
                        **({} if docs else {"remarque": "Aucun document joint publié pour cette décision."})}

            if not liste_parties:
                resultat = judilibreapi.consulter(decision_id=ident, clean=not brut)
                if reference and isinstance(resultat, dict):
                    resultat = {"reference_cherchee": reference, **resultat}
                return resultat
            brute = judilibreapi.consulter(decision_id=ident, clean=False) or {}
            extrait = judilibreapi.extraire_parties(brute, liste_parties)
            if brut:
                meta = {k: v for k, v in brute.items() if k not in ("text", "zones")}
            else:
                meta = judilibreapi.clean({k: v for k, v in brute.items() if k not in ("text", "zones")}) or {}
            meta.update(extrait)
            return meta
        except ToolError:
            raise
        except Exception as e:
            aides.logger.error("Erreur lors de la récupération de la décision : %s", type(e).__name__)
            raise ToolError(f"Erreur récupération décision Judilibre : {e}")
