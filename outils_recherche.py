# -*- coding: utf-8 -*-
"""
Outils de recherche et de lecture Légifrance, état du quota et dossiers.

Outils : options_recherche, rechercher_legifrance, consulter_legifrance,
article_de_code, etat_quota_piste, dossier.
"""

import json
from typing import Any, Optional

from fastmcp.exceptions import ToolError

from api_legifrance import FACETTE_DATE, FONDS
from documentation_filtres import textes_par_base
from nettoyage import en_texte, morceau, plan
from outils_communs import verifier_date as _verifier_date
from outils_consultation import consulter_reference
from outils_plus import TAILLE_MAX  # au-delà, consulter_legifrance renvoie une table des matières
import options_legifrance
import piste_http

OPTIONS_RECHERCHE = textes_par_base()

LIRE_PAR_MORCEAUX = ("Pour lire le texte intégral : rappeler consulter_legifrance avec debut=0, "
                     "puis avec debut égal au champ « suite » de chaque réponse.")


def _sans_titre(texte: str) -> str:
    return "\n".join(l.strip() for l in texte.strip().splitlines() if l.strip() and not l.startswith("#"))


def _lire_par_morceaux(legifranceapi, ident: str, date: Optional[str], debut: int) -> Any:
    brute = consulter_reference(legifranceapi.appel, ident, True)
    if brute is None:
        brute = legifranceapi.consulter(ident.upper(), clean=False, date_version=_verifier_date(date, "date"))
    try:
        partie = morceau(en_texte(brute), debut)
    except ValueError as e:
        raise ToolError(str(e))
    racine = brute if isinstance(brute, dict) else {}
    # Le titre est à la racine, ou un niveau plus bas (ex. {"circulaire": {...}}).
    titre = next((n.get("title") or n.get("titre") for n in [racine, *racine.values()]
                  if isinstance(n, dict) and isinstance(n.get("title") or n.get("titre"), str)), None)
    if partie["suite"] is not None:
        partie["remarque"] = f"Suite : consulter_legifrance(id, debut={partie['suite']})."
    return {"id": ident, **({"titre": titre} if titre else {}), **partie}


def enregistrer(mcp, aides) -> None:
    """Déclare les outils de ce module sur le serveur MCP."""

    @mcp.tool
    def options_recherche(base: Optional[str] = None) -> Any:
        """
        Donne les valeurs acceptées par les outils de recherche : fonds, champs, types de
        recherche, tri et filtres de Légifrance (tris, filtres et champs de chaque fonds) ; juridictions, chambres, solutions,
        localisations, types de décision, thèmes et tri de Judilibre.
        À consulter avant une recherche dont on ne connaît pas les filtres possibles.

        Args:
            base: "legifrance", "judilibre", ou rien pour les deux.

        Returns:
            Pour chaque base, chaque option et ses valeurs. Listes complètes et à jour des
            valeurs Judilibre (sièges, thèmes) : obtenir_taxonomie_judilibre.
        """
        choix = (base or "").strip().lower()
        if choix and choix not in OPTIONS_RECHERCHE:
            raise ToolError("base doit valoir « legifrance » ou « judilibre » (ou rester vide).")
        reponse = {nom: {option: _sans_titre(texte) for option, texte in options.items()}
                   for nom, options in OPTIONS_RECHERCHE.items() if not choix or nom == choix}
        if "legifrance" in reponse:
            reponse["legifrance"]["par_fonds"] = options_legifrance.description_par_fond()
            reponse["legifrance"]["filtres"] = (
                "Paramètre filtres de rechercher_legifrance : {nom: [valeurs]} ou, pour une période, "
                "{nom: {\"debut\": \"AAAA-MM-JJ\", \"fin\": \"AAAA-MM-JJ\"}}. Noms par fonds : par_fonds. "
                "Valeurs possibles d'un filtre : relancer la recherche avec voir_filtres=True.")
        return reponse

    @mcp.tool
    def rechercher_legifrance(
        recherche: str,
        fond: str = "ALL",
        type_champ: str = "ALL",
        type_recherche: str = "TOUS_LES_MOTS_DANS_UN_CHAMP",
        code: Optional[str] = None,
        date_debut: Optional[str] = None,
        date_fin: Optional[str] = None,
        page: int = 0,
        page_taille: int = 20,
        tri: Optional[str] = "PERTINENCE",
        operateur: str = "ET",
        en_vigueur_seulement: bool = True,
        filtres: Optional[dict] = None,
        voir_filtres: bool = False,
        brut: bool = False,
    ) -> Any:
        """
        Recherche avancée dans la base juridique Légifrance (codes, lois, jurisprudence, conventions).

        Args:
            recherche: Terme(s) de recherche. Ex: "mariage", "responsabilité civile"
            fond: Fonds (ALL, CODE_ETAT, LODA_ETAT, JORF, JURI, KALI, etc.). Défaut: "ALL"
            type_champ: Champ de recherche (ALL, TITLE, ARTICLE, etc.). Défaut: "ALL"
            type_recherche: Type de recherche : EXACTE, TOUS_LES_MOTS_DANS_UN_CHAMP, UN_DES_MOTS, AUCUN_DES_MOTS, AUCUNE_CORRESPONDANCE_A_CETTE_EXPRESSION. Défaut: "TOUS_LES_MOTS_DANS_UN_CHAMP"
            code: Nom du code (ex: "Code civil") pour fonds CODE_ETAT/CODE_DATE. Défaut : None
            date_debut: Date de début pour filtres dates (YYYY-MM-DD) avec les fonds: JORF, LODA_DATE, LODA_ETAT, JURI, CETAT, JUFI, CONSTIT, KALI, CIRC, ACCO. Défaut : None
            date_fin: Date de fin pour filtres dates (YYYY-MM-DD) avec les fonds: JORF, LODA_DATE, LODA_ETAT, JURI, CETAT, JUFI, CONSTIT, KALI, CIRC, ACCO : Défaut : None
            page: Numéro de page. Défaut: 0
            page_taille: Résultats par page (max 50). Défaut: 20
            tri: PERTINENCE, ou tri par date propre au fonds : PUBLICATION_DATE_DESC/ASC (JORF, LODA), DATE_DESC/ASC (JURI, CETAT, CONSTIT, JUFI, ACCO), SIGNATURE_DATE_DESC/ASC (KALI, CIRC, LODA), PUBLI_DATE_DESC/ASC (CIRC), DATE_DECISION_DESC/ASC (CNIL). Un tri par date d'un autre fonds est converti. Défaut: PERTINENCE
            operateur: Opérateur entre champs (ET, OU). Défaut: "ET"
            en_vigueur_seulement: Pour CODE_ETAT et LODA_ETAT, ne garder que les articles en vigueur. Mettre False pour retrouver aussi les versions abrogées ou modifiées. Sans effet sur les autres fonds. Défaut: True
            filtres: Filtres avancés propres au fonds, {nom: [valeurs]} ou {nom: {"debut": "AAAA-MM-JJ", "fin": "AAAA-MM-JJ"}}. Sous-valeurs : {nom: {valeur: [sous-valeurs]}}. Ex. JURI : {"CASSATION_FORMATION": ["CHAMBRE_SOCIALE"]} ; CETAT : {"JURIDICTION_NATURE": ["CONSEIL_ETAT"]} ou {"JURIDICTION_NATURE": {"COURS_APPEL": ["Nantes"]}} ; LODA_ETAT : {"NATURE": ["LOI"]}. Noms par fonds : options_recherche("legifrance"). Défaut : None
            voir_filtres: True pour recevoir aussi les valeurs possibles de chaque filtre avec leur nombre de résultats (utile avant de filtrer). Défaut: False
            brut: True pour recevoir la réponse complète de l'API, sans allègement (plus long). Défaut: False

        Returns:
            Résultats avec métadonnées (dont totalResultNumber, num, etat, dateDebut, dateFin). Utiliser l'outil consulter_legifrance(id) pour le contenu complet.
            Une liste vide signifie vraiment « aucun résultat » : les pannes et les quotas épuisés sont signalés comme des erreurs.

        Valeurs possibles : outil options_recherche, ou ressources :
            - legifrance://documentation/fonds - Liste des fonds disponibles
            - legifrance://documentation/champs - Types de champs de recherche
            - legifrance://documentation/types-recherche - Valeurs pour type_recherche
            - legifrance://documentation/filtres-dates - Guide sur les filtres de dates
            - legifrance://documentation/options-tri - Valeurs pour tri
        """

        if not recherche or not recherche.strip():
            raise ToolError("Le paramètre 'recherche' est vide : indiquer au moins un mot.")

        legifranceapi = aides.legi()

        # Le fond d'abord : sinon un fond inconnu recevrait un message sur les dates.
        if fond not in FONDS:
            raise ToolError(f"Fond invalide. Utilisez une des valeurs: {list(FONDS)}")

        # Validation des filtres de dates selon le fond
        FONDS_AVEC_FILTRE_DATE = list(FACETTE_DATE)  # mêmes fonds que la facette de date

        avertissements = []
        if (date_debut or date_fin) and fond not in FONDS_AVEC_FILTRE_DATE:
            avertissements.append(
                f"Les filtres de dates (date_debut/date_fin) sont ignorés pour le fond '{fond}'. "
                f"Ils ne fonctionnent que pour les fonds : {', '.join(FONDS_AVEC_FILTRE_DATE)}"
            )
            date_debut = None
            date_fin = None

        if en_vigueur_seulement and fond in ["CODE_ETAT", "LODA_ETAT"]:
            avertissements.append(
                "Seuls les articles EN VIGUEUR sont cherchés. Si rien n'est trouvé, relancer avec "
                "en_vigueur_seulement=False avant de conclure qu'un texte n'existe pas."
            )

        try:
            tri, remarque_tri = options_legifrance.normaliser_tri(fond, tri)
            options_legifrance.construire_filtres(fond, filtres)
        except ValueError as e:
            raise ToolError(str(e))
        if remarque_tri:
            avertissements.append(remarque_tri)

        try:
            search_results = legifranceapi.rechercher(
                query=recherche,
                fond=fond,
                field_type=type_champ,
                search_type=type_recherche,
                code=code,
                date_start=date_debut,
                date_end=date_fin,
                page_number=page,
                page_size=page_taille,
                sort=tri,
                operator=operateur,
                en_vigueur_seulement=en_vigueur_seulement,
                filters=filtres,
                clean=not brut and not voir_filtres,
            )
        except Exception as e:
            aides.logger.error("Erreur lors de la recherche Légifrance : %s", type(e).__name__)
            raise ToolError(f"Erreur lors de la recherche Légifrance : {e}")

        valeurs_filtres = None
        if voir_filtres:
            valeurs_filtres = options_legifrance.facettes_compactes(search_results)
            if not brut:
                search_results = legifranceapi.clean(search_results) or {"totalResultNumber": 0, "results": []}
        if avertissements or voir_filtres:
            reponse = {"resultats": search_results}
            if avertissements:
                reponse["avertissements"] = avertissements
            if voir_filtres:
                reponse["valeurs_des_filtres"] = valeurs_filtres
            return reponse
        return search_results

    @mcp.tool
    def consulter_legifrance(id: str, date: Optional[str] = None, debut: Optional[int] = None,
                             brut: bool = False) -> Any:
        """
        Lit n'importe quel document Légifrance à partir de sa référence : article, texte,
        décision, convention collective, circulaire, dossier législatif, débat parlementaire.

        Cette fonction est la DEUXIÈME ÉTAPE après toute recherche pour obtenir le contenu complet.

        Args:
            id: La référence. Formes reconnues automatiquement :
                - identifiant Légifrance (champ 'id' des recherches) : LEGIARTI, JORFARTI (articles),
                  LEGITEXT (texte consolidé), LEGISCTA (section d'un code), JURITEXT, CETATEXT,
                  CONSTEXT, JUFITEXT (décisions), CNILTEXT, ACCOTEXT, JORFTEXT, JORFCONT,
                  JORFSCTA (section d'un texte du Journal officiel) ;
                - convention collective : KALICONT (convention entière), KALITEXT, KALIARTI ou
                  KALISCTA (un article ou une section, avec le titre de la convention) ;
                - numéro NOR (ex. « JUSC1732516D ») ;
                - adresse ELI (ex. « /eli/decret/2018/2/13/JUSC1732516D/jo/texte », ou
                  « …/jo/article_1 » pour un article) ;
                - numéro de circulaire (chiffres seuls, ex. « 44599 ») ;
                - dossier législatif JORFDOLE (voir lister_dossiers_legislatifs) ;
                - compte rendu de débat : nom du fichier (champ attachmentUrl de
                  lister_debats_parlementaires, ex. « AN_2024-004.pdf ») ;
                - ancien identifiant Légifrance (ex. « JG_L_2006_09_000000269553 », « MCN97020008A »,
                  « CASSURAL » pour un code : renvoie alors son identifiant actuel).
            date: Optionnel, AAAA-MM-JJ. Pour un LEGITEXT : le texte tel qu'il était à cette date.
                Pour un article LEGIARTI : la version de l'article en vigueur à cette date.
            debut: Optionnel. Lecture par morceaux d'un texte long : renvoie environ 20 000
                caractères de texte lisible à partir de cette position, et le champ « suite »
                (position du morceau suivant, ou null à la fin). Commencer par debut=0.
            brut: True pour recevoir la réponse complète de l'API, sans allègement. Défaut: False

        Returns:
            Le contenu juridique, avec num, etat, dateDebut et dateFin pour un article.
            Pour un texte très long (ex. : un code entier), renvoie une table des matières
            (id, num, titre, etat) : consulter ensuite l'article voulu par son id LEGIARTI,
            ou lire tout le texte par morceaux avec debut.
        """
        if not id or not id.strip():
            raise ToolError("L'identifiant ne peut pas être vide.")

        legifranceapi = aides.legi()

        try:
            if debut is not None:
                return _lire_par_morceaux(legifranceapi, id.strip(), date, debut)
            autre = consulter_reference(legifranceapi.appel, id.strip(), brut)
            if autre is not None:
                if isinstance(autre, dict) and "plan" in autre:
                    autre["avertissement"] = (autre.get("avertissement") or "") + " " + LIRE_PAR_MORCEAUX
                return autre
            article = legifranceapi.consulter(
                id.strip().upper(), clean=not brut, date_version=_verifier_date(date, "date")
            )
        except ToolError:
            raise
        except Exception as e:
            aides.logger.error("Erreur lors de la récupération Légifrance : %s", type(e).__name__)
            raise ToolError(f"Erreur de récupération Légifrance : {e}")

        taille = len(json.dumps(article, ensure_ascii=False, default=str))
        if taille > TAILLE_MAX:
            return {
                "avertissement": (
                    f"Texte trop long pour être renvoyé en entier ({taille} caractères). "
                    "Voici sa table des matières : consulter l'article voulu par son id. "
                    + LIRE_PAR_MORCEAUX
                ),
                "table_des_matieres": plan(article),
            }
        return article

    @mcp.tool
    def article_de_code(code: str, numero: str, date: Optional[str] = None, brut: bool = False) -> Any:
        """
        Donne directement un article d'un code par son numéro, en un seul appel.
        Exemple : article_de_code(code="Code civil", numero="1240").

        Args:
            code: Nom du code tel qu'il figure sur Légifrance (ex. « Code civil »,
                « Code du travail », « Code de commerce »). Accents et majuscules indifférents.
            numero: Numéro de l'article (ex. « 1240 », « L. 1234-1 », « R123-4 »).
            date: Optionnel, AAAA-MM-JJ : version de l'article en vigueur à cette date
                (utile pour un fait ancien). Sans date : version en vigueur aujourd'hui.
            brut: True pour la réponse complète de l'API. Défaut : False

        Returns:
            code, code_id, date_demandee, article (texte, num, etat, dateDebut, dateFin…)
            et toutes_les_versions (id, etat, début, fin) de l'article.
        """
        if not code or not code.strip() or not numero or not numero.strip():
            raise ToolError("Indiquer le nom du code et le numéro de l'article.")
        legifranceapi = aides.legi()
        try:
            return legifranceapi.article_de_code(
                code.strip(), numero.strip(), date_version=_verifier_date(date, "date"), clean=not brut
            )
        except ToolError:
            raise
        except Exception as e:
            aides.logger.error("Erreur article_de_code : %s", type(e).__name__)
            raise ToolError(f"Erreur Légifrance : {e}")

    @mcp.tool
    def etat_quota_piste() -> Any:
        """
        Indique l'usage de PISTE par ce serveur : appels du jour par API (Légifrance,
        Judilibre), réponses servies depuis la mémoire, erreurs, refus pour quota (429),
        et blocages en cours avec l'heure de reprise prévue.
        Ne compte que les appels passés par ce serveur local, pas ceux d'autres connecteurs.
        """
        try:
            return piste_http.etat()
        except Exception as e:
            raise ToolError(f"Impossible de lire l'état du quota : {e}")

    @mcp.tool
    def dossier(action: str = "voir", nom: Optional[str] = None) -> Any:
        """
        Range les recherches dans un dossier (une affaire, un sujet). Tant qu'un dossier
        est ouvert, chaque réponse de Légifrance ou Judilibre y est gardée SANS limite de
        temps : relire un article ou une décision du dossier ne coûte plus de quota.
        Hors dossier, la mémoire ne dure qu'une heure. Le dossier ouvert le reste jusqu'à
        « fermer », même après un redémarrage, pour tous les clients d'IA.

        Attention : les textes servis depuis un dossier sont des copies datées (voir
        plus_ancienne_copie). Pour obtenir la version du jour, « actualiser ».

        Args:
            action: ouvrir (avec nom), fermer, voir (dossier ouvert et liste des dossiers),
                    actualiser (efface les copies du dossier nommé ou ouvert : la prochaine
                    lecture interroge PISTE), supprimer (avec nom). Défaut : voir
            nom: Nom du dossier, ex. "Bail Dupont". 100 caractères au plus.
        """
        try:
            return piste_http.dossiers(action, nom)
        except ValueError as e:
            raise ToolError(str(e))
        except Exception as e:
            raise ToolError(f"Impossible de gérer le dossier : {e}")
