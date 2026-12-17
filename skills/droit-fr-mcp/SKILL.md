---
name: droit-fr-mcp
description: "Méthodes pour utiliser le serveur MCP droit-fr-mcp (Légifrance,
  Judilibre, EUR-Lex) : article à une date, versions et numéros d'un article,
  citations d'un article, suivi de décision, dossier, convention collective,
  veille, histoire d'une loi, contrôle des citations, droit de l'UE. À utiliser
  pour toute recherche de droit français officiel avec ce serveur."
---

# droit-fr-mcp : méthodes de recherche

Règles de base (valables pour toutes les méthodes) :
- Chercher par 2 à 4 mots-clés, jamais par phrase entière.
- Avant de dire qu'un texte ou une décision n'existe pas, réessayer avec d'autres mots ou des synonymes.
- Ne citer que ce que les outils ont renvoyé. Ne jamais inventer un numéro d'article ou une référence de décision.
- Si les clés PISTE manquent, suivre le message de l'outil. Ne jamais demander de clé dans la conversation.
- Si Légifrance répond 429 (quota ou blocage PISTE) : ne relancer aucun appel vers Légifrance, car chaque essai peut prolonger le blocage. Lire le délai de reprise indiqué dans le message et le communiquer à l'utilisateur. Passer à EUR-Lex (méthode 9) ou Judilibre si la demande le permet, et dire quelle partie n'a pas pu être vérifiée.
- Le serveur compte 44 outils. Ne jamais citer un outil supprimé.

## Méthode 1 : un article tel qu'il était à une date (date des faits)

1. `article_de_code(code="Code civil", numero="1240", date="AAAA-MM-JJ")` donne la version en vigueur à cette date. Sans `date` : version d'aujourd'hui.
2. Pour voir ce qui a changé entre deux dates : `versions_article(code=..., numero=..., date_avant="AAAA-MM-JJ", date_apres="AAAA-MM-JJ")`. Le « - » marque ce qui a été retiré, le « + » ce qui a été ajouté.
3. Pour savoir si un article a été modifié depuis une date : `versions_article(code=..., numero=..., modifie_depuis="AAAA-MM-JJ")`.
4. Pour un code ou une loi entière à une date : `version_texte_a_date(texte_id, date)`, puis `plan_texte`. L'identifiant du texte (LEGITEXT) vient de `lister_codes`.
5. Si le numéro a changé après une recodification (ex. 1382 devenu 1240) : `versions_article(code=..., numero=..., numeros=True)`. Il donne l'ancien et le nouveau numéro et les autres articles ayant porté le même numéro. Le champ `meme_numero` est absent quand il n'y en a pas : ce n'est pas une erreur.
6. Dire à l'utilisateur quelle version et quelle période de validité ont été utilisées.

## Méthode 2 : suivre une décision de justice

1. Trouver la décision avec `rechercher_jurisprudence_judilibre` (mots-clés, filtres de juridiction ou de date).
2. Relever son champ `id`, puis lire le texte avec `consulter_decision_judilibre`.
3. `chaine_decisions(decision_id, profondeur=5)` donne la décision attaquée (appel, cassation) en amont, les décisions suivantes en aval, et les rapprochements.
4. Quand Judilibre ne donne pas l'identifiant d'une décision liée, le dire : ne pas deviner.
5. Pour les décisions qui appliquent un article : `article_et_jurisprudence`.

## Méthode 3 : travailler en dossier (une affaire OU une recherche)

Un dossier peut être une affaire (« Bail Dupont ») ou une simple recherche sur un sujet (« Prescription des dommages corporels »). Dans les deux cas, ouvrir un dossier dès que la recherche demandera plusieurs appels.

1. `dossier(action="ouvrir", nom="Bail Dupont")` ou `dossier(action="ouvrir", nom="Prescription dommages corporels")` au début. Les réponses y sont gardées sans limite de temps, donc relire ne coûte plus de quota PISTE.
2. Les textes servis depuis un dossier sont des copies datées. Pour la version du jour : `dossier(action="actualiser")`.
3. `dossier(action="voir")` liste les dossiers. `fermer` à la fin.
4. `etat_quota_piste` donne les appels du jour et les blocages en cours. Il ne donne pas le quota restant : ne pas annoncer de chiffre de quota restant à partir de lui.
5. Si un outil échoue ou donne un résultat trompeur, le noter : `carnet_difficultes(action="noter", outil=..., probleme=..., piste=...)`. Ne jamais y écrire de secret ni de donnée personnelle d'un client.

## Méthode 4 : droit du travail d'une entreprise

1. Trouver le numéro IDCC de la convention collective (il figure sur la fiche de paie). Sans IDCC : `convention_collective(titre="bureaux d'études")` ou `convention_collective(mots_cles="BATIMENT")` liste les conventions qui correspondent.
2. `convention_collective(idcc="1486")` donne la convention, ses textes de base, ses avenants et son plan. Pour un point précis : `convention_collective(idcc="1486", recherche="préavis")`.
3. Lire un article ou une section avec `consulter_legifrance` (identifiant KALIARTI ou KALISCTA).
4. Avenants et accords de branche récents : `bulletins_conventions_collectives(idcc="1486", publie_du="AAAA-MM-JJ")`.
5. Accords propres à l'entreprise (télétravail, salaires, temps de travail) : `accords_entreprise(entreprise="nom ou SIRET")`, puis `consulter_legifrance` (identifiant ACCOTEXT).
6. Rappeler que l'accord d'entreprise, la convention de branche et le Code du travail s'articulent : citer chaque niveau trouvé, sans trancher seul leur ordre d'application.

## Méthode 5 : veille (ce qui a changé depuis une date)

1. Un article précis : `versions_article(code=..., numero=..., modifie_depuis="AAAA-MM-JJ")`.
2. Un code ou une loi entière : `chronologie_texte(texte_id, annee_debut=...)` (identifiant LEGITEXT via `lister_codes`).
3. Nouvelles décisions : `veille_jurisprudence(depuis="AAAA-MM-JJ", juridiction="cc", chambre="soc", publication="b")`. Lire ensuite une décision avec `consulter_decision_judilibre(id)`.
4. Journal officiel : `journal_officiel()` donne les derniers numéros ; `journal_officiel(jo_id=..., recherche="mots")` cherche dans un numéro.
5. Donner la période couverte et dire clairement quand rien n'a changé.

## Méthode 6 : histoire d'une loi (comprendre d'où vient un texte)

1. `chronologie_texte(texte_id, element_id=...)` : quels textes ont modifié l'article ou la section, et quand.
2. `lister_dossiers_legislatifs(legislature=17, type_dossier="LOI_PUBLIEE")` : travaux préparatoires. Sans législature, la réponse donne la liste des législatures avec leurs dates. Lire un dossier avec `consulter_legifrance` (identifiant JORFDOLE).
3. `lister_debats_parlementaires(du="AAAA-MM-JJ", au="AAAA-MM-JJ")` : comptes rendus des débats sur la période du vote.
4. `lister_questions_ecrites(du=..., au=...)` : les réponses des ministres éclairent souvent l'interprétation d'un texte.
5. Présenter ces sources comme des éléments d'interprétation, pas comme la règle elle-même.

## Méthode 7 : ce que cite un article (textes français et européens)

1. `citations_article(code="Code de la propriété intellectuelle", numero="L137-1")` : liste les articles de code, les textes européens et les lois, ordonnances ou décrets numérotés cités dans l'article, chacun vérifié (existe-t-il, en vigueur ?). Il ajoute les textes qui citent l'article et les fiches Service-Public qui y renvoient. Ces fiches sont comprises dans le même appel : inutile d'en faire un autre.
2. Une citation sans nom de code est rattachée au code de l'article ; le champ `code_deduit` le signale. Le vérifier avant de conclure.
3. Une plage « L. 137-2 à L. 137-4 » est développée article par article (au plus 10 articles), pour les numéros à tiret seulement.
4. Un article cité à l'intérieur d'un texte hors code n'est pas vérifié ; l'existence du texte l'est (voir `textes_numerotes`). Le dire tel quel.
5. Toujours rappeler : « cité » ne dit pas le lien entre l'article et le texte (application, renvoi, transposition, modification). Ne pas en conclure plus que ce qui est écrit.
6. Pour savoir quelle directive un texte français transpose, partir de la directive avec `transposition_directive`, et non de l'article.

## Méthode 8 : contrôler un texte rédigé (note, conclusions, réponse d'un bot)

1. `verifier_citations(texte)` : chaque article cité existe-t-il, et est-il en vigueur aujourd'hui ? Il contrôle aussi les références européennes et les lois, ordonnances et décrets numérotés (champ `textes_numerotes`). 15 citations au plus par appel : découper un long texte. Une référence qui ressemble à un code d'erreur (ex. « L429-1 ») est un article, pas une erreur à signaler.
2. Un texte libre n'a pas de code de référence : une citation sans code n'est pas rattachée à un code. Le signaler plutôt que de deviner.
3. Pour un article cité « pas en vigueur aujourd'hui » : vérifier s'il l'était à la date des faits (méthode 1) avant de le signaler comme une erreur.
4. Pour un article « introuvable » : chercher un renumérotage avec `versions_article(..., numeros=True)`. Si la référence est datée, vérifier aussi la version à cette date.
5. Pour appuyer un argument : `article_et_jurisprudence(code=..., numero=..., publiees_seulement=True)` donne les arrêts de la Cour de cassation rendus au visa de l'article.
6. Rendre un tableau : citation, statut, correction proposée.

## Méthode 9 : droit de l'Union européenne (EUR-Lex, sans clé)

1. Un texte connu : `texte_ue(reference="règlement (UE) 2016/679")` (aussi un CELEX, « directive 2019/790 » ou « C-311/18 ») donne titre, dates, en vigueur ou non ; `lire=True` lit le texte par morceaux.
2. Un fait ancien : `texte_ue_a_date(reference, date)` donne la version consolidée applicable à cette date.
3. Un texte à jour ? `liens_texte_ue(reference)` : modifié par, abrogé par, base juridique, versions consolidées.
4. Une directive : `transposition_directive(reference)` liste les mesures françaises notifiées. Une liste vide ne prouve pas l'absence de transposition : vérifier sur Légifrance.
5. Jurisprudence : `arrets_sur_texte_ue(reference)` (arrêts qui interprètent ou invalident un texte, pour le texte entier et pas par article) ; `jurisprudence_cjue(reference="C-311/18")` ou par mots du titre.
6. Chercher par mots : `rechercher_droit_ue` et `jurisprudence_cjue(mots=...)` fonctionnent année par année et sont lents (jusqu'à 40 s) : toujours donner `annee_debut` ; pour un arrêt, c'est l'année de l'affaire (2018 pour C-311/18). Suivre l'indication « suite » pour remonter dans le temps.
7. Pour un article français qui cite du droit européen : `citations_article` (méthode 7). Si Légifrance est bloqué, le dire : la vérification est alors incomplète.

## À ne pas faire
- Présenter une version d'article d'aujourd'hui comme celle des faits sans l'avoir vérifié avec la date.
- Conclure à l'absence d'une décision après une seule recherche.
- Relancer Légifrance pendant un blocage 429, ou annoncer un quota restant à partir de `etat_quota_piste`.
- Affirmer qu'un texte transpose un autre à partir d'une simple citation.
