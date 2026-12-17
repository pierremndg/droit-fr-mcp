# -*- coding: utf-8 -*-
"""
Documentation des valeurs acceptées par les filtres de recherche (ressources MCP).

Chaque ligne de DOCUMENTATION : adresse de la ressource, nom, description, base, option, texte.
Les textes sont servis tels quels par les ressources et, sans leur titre, par l'outil options_recherche.
"""

from typing import Dict

DOCUMENTATION = (
    ('legifrance://documentation/fonds', 'documentation_fonds_legifrance', 'Fonds de recherche Légifrance disponibles.',
     'legifrance', 'fonds',
     """
# FONDS LÉGIFRANCE

**ALL** (défaut): Tous les fonds | **CODE_ETAT/CODE_DATE**: Codes consolidés | **LODA_ETAT/LODA_DATE**: Lois, Ordonnances, Décrets, Arrêtés | **JORF**: Journal Officiel | **JURI**: Jurisprudence judiciaire | **CETAT**: Conseil d'État | **JUFI**: Cour des comptes | **CONSTIT**: Conseil Constitutionnel | **KALI**: Conventions collectives | **ACCO**: Accords d'entreprise | **CIRC**: Circulaires | **CNIL**: CNIL
"""),
    ('legifrance://documentation/champs', 'documentation_champs_legifrance', 'Types de champs de recherche Légifrance.',
     'legifrance', 'champs',
     """
# CHAMPS DE RECHERCHE

**ALL** (défaut): Tous les champs | **TITLE**: Titre | **ARTICLE**: Contenu articles | **TEXTE**: Texte complet | **NUM_ARTICLE**: N° article | **NOR**: N° ordre réglementaire | **NUM**: N° texte | **RESUMES**: Résumés jurisprudence | **MINISTERE**: Ministère | **IDCC**: Convention collective | **MOTS_CLES**: Mots-clés
"""),
    ('legifrance://documentation/types-recherche', 'documentation_types_recherche_legifrance', 'Types de recherche Légifrance.',
     'legifrance', 'types_recherche',
     """
# TYPES DE RECHERCHE

**TOUS_LES_MOTS_DANS_UN_CHAMP** (défaut): Tous les mots présents (ET) | **EXACTE**: Expression exacte | **UN_DES_MOTS**: Au moins un mot (OU) | **AUCUN_DES_MOTS**: Exclusion de mots | **AUCUNE_CORRESPONDANCE_A_CETTE_EXPRESSION**: Exclusion expression exacte
"""),
    ('legifrance://documentation/options-tri', 'documentation_options_tri_legifrance', 'Options de tri Légifrance.',
     'legifrance', 'tri',
     """
# TRI DES RÉSULTATS

Chaque fonds a ses propres valeurs (_DESC : du plus récent au plus ancien) :
**PERTINENCE** (tous les fonds ; seul tri possible pour ALL, CODE_ETAT, CODE_DATE)
**JORF, LODA_ETAT, LODA_DATE**: PUBLICATION_DATE_DESC/ASC, SIGNATURE_DATE_DESC/ASC
**JURI, CETAT, CONSTIT, JUFI, ACCO**: DATE_DESC/ASC (date de décision ou de signature)
**KALI**: SIGNATURE_DATE_DESC/ASC, MODIFICATION_DATE_DESC | **CIRC**: PUBLI_DATE_DESC/ASC, SIGNATURE_DATE_DESC/ASC | **CNIL**: DATE_DECISION_DESC/ASC
Un tri par date d'un autre fonds (ex. DATE_DESC sur LODA_ETAT) est converti automatiquement, avec une remarque.
"""),
    ('legifrance://documentation/filtres-dates', 'documentation_filtres_dates_legifrance', 'Filtres de dates Légifrance.',
     'legifrance', 'filtres_dates',
     """
# FILTRES DE DATES

Format: YYYY-MM-DD (date_debut obligatoire, date_fin optionnel)

⚠️ **FONDS COMPATIBLES**: JORF, LODA_DATE, LODA_ETAT (DATE_PUBLICATION) | JURI, CETAT, JUFI, CONSTIT (DATE_DECISION) | KALI, CIRC, ACCO (DATE_SIGNATURE)

❌ **INCOMPATIBLES**: ALL, CODE_DATE, CODE_ETAT, CNIL (filtres ignorés avec avertissement)

**En vigueur**: pour CODE_ETAT et LODA_ETAT, seuls les articles en vigueur sont cherchés par défaut. Mettre `en_vigueur_seulement=False` pour inclure les versions abrogées ou modifiées.

Note: DATE_PUBLICATION ≠ DATE_DECISION ≠ DATE_SIGNATURE. Pour jurisprudence: date de décision, pas de mise en ligne.
"""),
    ('judilibre://documentation/juridictions', 'documentation_juridictions_judilibre', 'Juridictions Judilibre.',
     'judilibre', 'juridictions',
     """
# JURIDICTIONS

**cc**: Cour de cassation | **ca**: Cours d'appel | **tj**: Tribunaux judiciaires | **tcom**: Tribunaux de commerce

Judilibre ne couvre que l'ordre judiciaire. Pour le Conseil d'État, les CAA et les TA : `rechercher_legifrance` avec fond="CETAT".
"""),
    ('judilibre://documentation/chambres', 'documentation_chambres_judilibre', 'Chambres Cour de cassation.',
     'judilibre', 'chambres',
     """
# CHAMBRES (Cour de cassation)

**pl**: Assemblée plénière | **mi**: Chambre mixte | **civ1**: 1ère civ. | **civ2**: 2e civ. | **civ3**: 3e civ. | **comm**: Commerciale | **soc**: Sociale | **cr**: Criminelle | **creun**: Chambres réunies | **ordo**: Ordonnance | **allciv**: Toutes civ. | **other**: Autre

Note : l'IA convertit automatiquement les noms complets en codes.
"""),
    ('judilibre://documentation/solutions', 'documentation_solutions_judilibre', 'Solutions des décisions.',
     'judilibre', 'solutions',
     """
# SOLUTIONS

**cassation**: Cassation | **cassation_partielle**: Cassation partielle | **rejet**: Rejet | **annulation**: Annulation | **irrecevabilite**: Irrecevabilité | **desistement**: Désistement | **non-lieu**: Non-lieu | **qpc**: QPC
"""),
    ('judilibre://documentation/localisations', 'documentation_localisations_judilibre', 'Localisations (sièges de juridictions).',
     'judilibre', 'localisations',
     """
# LOCALISATIONS

**Cours d'appel**: ca_<ville> (ex: ca_paris, ca_lyon) | **Tribunaux judiciaires**: tj<INSEE> (ex: tj75101=Paris, tj69123=Lyon) | **Tribunaux commerce**: tcom<INSEE>

Utiliser `obtenir_taxonomie_judilibre(taxonomy_id="location", context_value="ca|tj|tcom")` pour liste complète. L'IA convertit automatiquement les noms de villes.
"""),
    ('judilibre://documentation/types-decision', 'documentation_types_decision_judilibre', 'Types de décision.',
     'judilibre', 'types_decision',
     """
# TYPES DE DÉCISION

**arret**: Juridictions collégiales (cc, ca) | **ordonnance**: Juge unique, référés | **qpc**: QPC (cc) | **saisie**: Saisies (tj uniquement)

Liste exacte : `obtenir_taxonomie_judilibre(taxonomy_id="type")`.
"""),
    ('judilibre://documentation/themes', 'documentation_themes_judilibre', 'Thèmes juridiques.',
     'judilibre', 'themes',
     """
# THÈMES (Matières juridiques)

Liste longue (centaines). Catégories: **Civil** (responsabilité, contrats, famille, successions) | **Commercial** (sociétés, concurrence, PI, proc. collectives) | **Travail** (licenciement, salaires, sécurité sociale) | **Pénal** (infractions, procédure, peines) | **Admin** (fonction publique, urbanisme) | **Fiscal** (IR, TVA, IS)

Utiliser `obtenir_taxonomie_judilibre(taxonomy_id="theme")` pour codes exacts. Explorer sans filtre puis affiner.
"""),
    ('judilibre://documentation/options-tri', 'documentation_options_tri_judilibre', 'Options de tri Judilibre.',
     'judilibre', 'tri',
     """
# TRI

**scorepub** (défaut, recommandé): Pertinence + publication (Bulletin>Rapport>Lettre>Communiqué>Non publié) | **score**: Pertinence seule | **date**: Date décision

**Ordre**: desc (défaut, récent→ancien) | asc (ancien→récent)
"""),
)


def textes_par_base() -> Dict[str, Dict[str, str]]:
    """{base: {option: texte}} dans l'ordre de déclaration (utilisé par options_recherche)."""
    sortie: Dict[str, Dict[str, str]] = {}
    for _, _, _, base, option, texte in DOCUMENTATION:
        sortie.setdefault(base, {})[option] = texte
    return sortie


def _lecteur(texte: str):
    def lire() -> str:
        return texte

    return lire


def enregistrer(mcp) -> None:
    """Déclare les 12 ressources de documentation sur le serveur MCP."""
    for uri, nom, description, _, _, texte in DOCUMENTATION:
        mcp.resource(uri, name=nom, description=description)(_lecteur(texte))
