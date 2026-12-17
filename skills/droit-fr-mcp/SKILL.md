---
name: droit-fr-mcp
description: "Méthodes pour utiliser le serveur MCP droit-fr-mcp (Légifrance,
  Judilibre, EUR-Lex) : consultation complète, article à une date, historique
  complet d'un article (versions et anciens numéros), trouver un texte, dates et
  délais, jurisprudence judiciaire, administrative et constitutionnelle, état de
  la jurisprudence, veille, contrôle des citations, convention collective,
  droit de l'UE, dossier. À utiliser pour toute recherche de droit français
  officiel avec ce serveur."
---

# droit-fr-mcp : méthodes de recherche

## Règles de base (valables pour toutes les méthodes)
- Chercher par 2 à 4 mots-clés, jamais par phrase entière.
- Avant de dire qu'un texte ou une décision n'existe pas, réessayer avec d'autres mots ou des synonymes.
- Ne citer que ce que les outils ont renvoyé. Ne jamais inventer un numéro d'article ou une référence de décision.
- Liens : chaque résultat Légifrance ou Judilibre qui porte un identifiant (`id`) contient un champ `lien`. Citer TOUJOURS un article ou une décision sous forme de lien cliquable, jamais par son identifiant seul (LEGIARTI000…, JURITEXT000…, CETATEXT000…, `id` Judilibre de 24 caractères). Sans champ `lien`, ne pas fabriquer d'adresse soi-même.
- Filtres : avant toute recherche de jurisprudence (Judilibre ou Légifrance), demander à l'utilisateur quels filtres et quel tri appliquer, en proposant « aucun filtre ». Puis annoncer dans la réponse les filtres réellement appliqués. Détail : méthode 7.
- Si les clés PISTE manquent, suivre le message de l'outil. Ne jamais demander de clé dans la conversation.
- Si Légifrance répond 429 (quota ou blocage PISTE) : ne relancer aucun appel vers Légifrance, car chaque essai peut prolonger le blocage. Lire le délai de reprise indiqué dans le message et le communiquer à l'utilisateur. Passer à EUR-Lex (méthode 14) ou Judilibre si la demande le permet, et dire quelle partie n'a pas pu être vérifiée.
- Le serveur compte 44 outils. Ne jamais citer un outil supprimé.
- Toute question sur les modifications, les versions ou « ce que disait » un article déclenche la méthode 2 (historique complet), pas seulement la méthode 1.
- Une vraie question de droit (cas, consultation, note) suit la méthode 15 (consultation complète), qui enchaîne les autres.

## Quelle méthode pour quel besoin ?

| Besoin | Méthode |
|---|---|
| Répondre à une question de droit complète (cas, note, consultation) | 15 |
| Un article à une date précise | 1 |
| Toutes les versions d'un article, ses modifications, ses anciens numéros | 2 |
| Retrouver un texte dont on ne connaît pas le titre exact, une circulaire | 3 |
| Ce qu'un article cite, et ce qui le cite | 4 |
| D'où vient une loi (travaux préparatoires) | 5 |
| Date de publication, d'entrée en vigueur, calcul de délai | 6 |
| Trouver et suivre une décision judiciaire (Cour de cassation, cours d'appel, tribunaux) | 7 |
| Décision du Conseil d'État, d'une juridiction administrative, du Conseil constitutionnel, de la CNIL, des juridictions financières | 8 |
| État de la jurisprudence sur une question | 9 |
| Compter ou exporter des décisions en volume | 10 |
| Ce qui a changé depuis une date (articles, codes, lois et décrets, décisions, JO) | 11 |
| Vérifier les citations d'un texte rédigé | 12 |
| Droit du travail d'une entreprise (convention, accords) | 13 |
| Droit de l'Union européenne | 14 |
| Garder les réponses d'une recherche ou d'une affaire | 16 |
| Besoin qu'aucune méthode ne couvre | Annexe |

---

# A. Articles et textes de loi

## Méthode 1 : un article tel qu'il était à une date (date des faits)

1. `article_de_code(code="Code civil", numero="1240", date="AAAA-MM-JJ")` donne la version en vigueur à cette date. Sans `date` : version d'aujourd'hui.
2. Pour voir ce qui a changé entre deux dates : `versions_article(code=..., numero=..., date_avant="AAAA-MM-JJ", date_apres="AAAA-MM-JJ")`. Le « - » marque ce qui a été retiré, le « + » ce qui a été ajouté.
3. Pour un code ou une loi entière à une date : `version_texte_a_date(texte_id, date)`, puis `plan_texte`. L'identifiant du texte (LEGITEXT) vient de `lister_codes`, ou de la méthode 3 pour un texte hors code.
4. Si la date des faits est antérieure à une recodification, ou si l'article semble absent à cette date : passer par la méthode 2 (ancienne numérotation).
5. Dire à l'utilisateur quelle version et quelle période de validité ont été utilisées.

## Méthode 2 : historique complet d'un article (versions + anciennes numérotations)

À suivre à chaque demande sur les modifications, les versions, l'évolution ou l'origine d'un article. Ne jamais s'arrêter au numéro actuel : un article a souvent porté un autre numéro avant une recodification (ex. 1382 devenu 1240 au Code civil). Sans cette vérification, l'historique est incomplet.

1. **Point de départ.** `article_de_code(code=..., numero=...)` : confirmer que l'article existe, noter son état (en vigueur, abrogé, modifié) et son identifiant.
2. **Anciens numéros, toujours.** `versions_article(code=..., numero=..., numeros=True)` : relever les anciens et les nouveaux numéros, et les autres articles ayant porté le même numéro. Le champ `meme_numero` est absent quand il n'y en a pas : ce n'est pas une erreur. Aucun ancien numéro trouvé : le dire expressément (« aucune ancienne numérotation trouvée »), sans le laisser sous-entendu.
3. **Versions du numéro actuel.** `versions_article(code=..., numero=...)` (sans autre option) donne toutes les versions avec leur texte, leur état et leurs dates.
4. **Versions de chaque ancien numéro.** Pour chaque ancien numéro relevé à l'étape 2, relancer l'étape 3 avec ce numéro (ou avec son `article_id` LEGIARTI). Puis relancer l'étape 2 sur cet ancien numéro : il peut lui-même avoir un prédécesseur. Continuer jusqu'à ce qu'aucun nouvel ancien numéro n'apparaisse. Garder la liste des numéros déjà traités pour ne pas tourner en boucle.
5. **Articles ayant porté le même numéro.** Les signaler à part : ce sont d'autres textes, pas des versions de l'article suivi. Ne pas les mélanger à la chronologie.
6. **Comparer les versions clés.** Pour les moments où le contenu a changé : `versions_article(code=..., numero=..., date_avant=..., date_apres=...)` donne ce qui a été retiré (« - ») et ajouté (« + »).
7. **Textes modificateurs (facultatif).** `chronologie_texte(texte_id, element_id=...)` dit quels textes ont modifié l'article et quand. Pour comprendre une modification : méthode 5.
8. **Article d'une loi hors code.** `versions_article` vise surtout les articles de code. Pour une loi ou un décret non codifié : `chronologie_texte(texte_id, element_id=...)`, et `rechercher_legifrance(recherche=..., fond="LODA_ETAT", en_vigueur_seulement=False)` pour retrouver aussi les versions abrogées ou modifiées (sinon elles n'apparaissent pas).
9. **Présenter une chronologie unique**, du plus ancien au plus récent, en tableau : période de validité, numéro porté, état, nature du changement, lien. Marquer clairement les changements de numéro.
10. **Dire les limites.** Si une période n'est pas couverte par les données renvoyées, l'écrire (« historique disponible à partir de … »). Ne jamais combler un trou par une supposition.

## Méthode 3 : retrouver un texte dont on ne connaît pas le titre exact

Pour « la loi Pacte », « le décret sur le télétravail », une ordonnance, une circulaire.

1. `suggestions_legifrance(texte="loi pacte")` propose des titres, comme l'autocomplétion du site. On peut viser un fonds : `fonds="LODA_LIST"` (lois et décrets), `"CODE_LIST"`, `"CIRC"` (circulaires), `"KALI"`, `"ARTICLE"`.
2. Sinon : `rechercher_legifrance(recherche="2 à 4 mots", fond=...)`. Fonds utiles : `LODA_ETAT` (lois et décrets en vigueur), `JORF` (Journal officiel), `CODE_ETAT`, `CIRC` (circulaires et instructions), `KALI`, `ACCO`. `type_champ="TITLE"` cherche dans le titre seulement. `type_recherche="EXACTE"` pour une expression exacte.
3. Avec une référence partielle : `consulter_legifrance` accepte aussi un numéro NOR, une adresse ELI ou un numéro de circulaire.
4. Ne connaissant pas les valeurs de filtres d'un fonds : `options_recherche("legifrance")`, ou `rechercher_legifrance(..., voir_filtres=True)` qui donne les valeurs possibles avec leur nombre de résultats.
5. Une circulaire exprime la position de l'administration, pas la règle elle-même : le dire.
6. Lire le texte trouvé avec `consulter_legifrance(id)`, puis continuer avec la méthode 1 ou 2.

## Méthode 4 : ce que cite un article (textes français et européens)

1. `citations_article(code="Code de la propriété intellectuelle", numero="L137-1")` : liste les articles de code, les textes européens et les lois, ordonnances ou décrets numérotés cités dans l'article, chacun vérifié (existe-t-il, en vigueur ?). Il ajoute les textes qui citent l'article et les fiches Service-Public qui y renvoient. Ces fiches sont comprises dans le même appel : inutile d'en faire un autre.
2. Une citation sans nom de code est rattachée au code de l'article ; le champ `code_deduit` le signale. Le vérifier avant de conclure.
3. Une plage « L. 137-2 à L. 137-4 » est développée article par article (au plus 10 articles), pour les numéros à tiret seulement.
4. Un article cité à l'intérieur d'un texte hors code n'est pas vérifié ; l'existence du texte l'est (voir `textes_numerotes`). Le dire tel quel.
5. Toujours rappeler : « cité » ne dit pas le lien entre l'article et le texte (application, renvoi, transposition, modification). Ne pas en conclure plus que ce qui est écrit.
6. Pour savoir quelle directive un texte français transpose, partir de la directive avec `transposition_directive`, et non de l'article.

## Méthode 5 : histoire d'une loi (comprendre d'où vient un texte)

1. `chronologie_texte(texte_id, element_id=...)` : quels textes ont modifié l'article ou la section, et quand.
2. `lister_dossiers_legislatifs(legislature=17, type_dossier="LOI_PUBLIEE")` : travaux préparatoires. Sans législature, la réponse donne la liste des législatures avec leurs dates. Lire un dossier avec `consulter_legifrance` (identifiant JORFDOLE).
3. `lister_debats_parlementaires(du="AAAA-MM-JJ", au="AAAA-MM-JJ")` : comptes rendus des débats sur la période du vote.
4. `lister_questions_ecrites(du=..., au=...)` : les réponses des ministres éclairent souvent l'interprétation d'un texte.
5. Présenter ces sources comme des éléments d'interprétation, pas comme la règle elle-même.

## Méthode 6 : dates (publication, entrée en vigueur, délais)

1. Lire le texte avec `consulter_legifrance(id)` : relever sa date de signature, sa date de publication au Journal officiel et les dispositions qui fixent son entrée en vigueur (souvent à la fin du texte). Les citer telles qu'elles sont écrites.
2. Un Journal officiel précis : `journal_officiel()` donne les derniers numéros ; `journal_officiel(jo_id=..., recherche="mots")` cherche dans un numéro.
3. `dates_sans_journal_officiel(annee=AAAA)` : jours de l'année sans Journal officiel. Utile pour contrôler une date de publication annoncée ou un calcul de délai.
4. Pour savoir quelle version s'appliquait à un jour donné : `version_texte_a_date(texte_id, date)` ou `article_de_code(..., date=...)` (méthode 1).
5. Ne jamais déduire seul une règle de computation des délais : chercher le texte qui la fixe (méthode 3) et le citer. Si le texte ne fixe pas de date d'entrée en vigueur, le dire.

---

# B. Jurisprudence

## Méthode 7 : trouver et suivre une décision judiciaire (Judilibre)

Judilibre couvre la Cour de cassation, les cours d'appel, les tribunaux judiciaires et les tribunaux de commerce. Pour les autres juridictions : méthode 8.

1. **Connaître les filtres possibles.** `options_recherche("judilibre")` (ou `obtenir_taxonomie_judilibre(taxonomy_id="chamber", context_value="cc")`, `"location"`, `"theme"`, `"solution"`) donne les vraies valeurs. S'en servir pour proposer des choix concrets à l'utilisateur, plutôt que de deviner des codes.
2. **Filtres et tri : toujours les demander, puis les annoncer.** Avant toute recherche, demander à l'utilisateur quels filtres appliquer (juridiction, chambre, publication, dates, thème) et quel tri, en proposant « aucun filtre » comme option. Ne pas chercher avant sa réponse, sauf s'il les a déjà donnés. Recopier ensuite le champ `filtres_appliques` de la réponse. `publication="b"` écarte tous les arrêts non publiés, y compris les plus récents. Le tri par défaut `scorepub` place les arrêts publiés en premier : pour chercher du récent, utiliser `tri="date"`.
3. Chercher avec `rechercher_jurisprudence_judilibre` (mots-clés seulement). Avant de conclure qu'une décision manque, relancer sans filtre.
4. Relever son champ `id`, puis lire le texte avec `consulter_decision_judilibre`.
5. `chaine_decisions(decision_id, profondeur=5)` donne la décision attaquée (appel, cassation) en amont, les décisions suivantes en aval, et les rapprochements.
6. Quand Judilibre ne donne pas l'identifiant d'une décision liée, le dire : ne pas deviner.
7. Pour les décisions qui appliquent un article : `article_et_jurisprudence`. Si l'article a changé de numéro, chercher aussi sous l'ancien numéro (méthode 2).

## Méthode 8 : jurisprudence administrative, constitutionnelle, CNIL, financière (Légifrance)

Judilibre ne contient pas ces décisions. Elles se cherchent dans Légifrance avec `rechercher_legifrance`, en choisissant le fonds :

| Juridiction | Fonds | Identifiant des décisions |
|---|---|---|
| Conseil d'État, cours administratives d'appel, tribunaux administratifs | `CETAT` | CETATEXT |
| Conseil constitutionnel (dont QPC) | `CONSTIT` | CONSTEXT |
| CNIL | `CNIL` | CNILTEXT |
| Cour des comptes, chambres régionales des comptes | `JUFI` | JUFITEXT |
| Jurisprudence judiciaire ancienne ou complémentaire | `JURI` | JURITEXT |

1. **Filtres possibles.** `options_recherche("legifrance")` donne les filtres de chaque fonds ; `rechercher_legifrance(..., voir_filtres=True)` donne leurs valeurs avec le nombre de résultats.
2. **Demander les filtres et le tri à l'utilisateur** (règle de base), en proposant « aucun filtre ». Exemples : `filtres={"JURIDICTION_NATURE": ["CONSEIL_ETAT"]}` ; une cour administrative d'appel : `filtres={"JURIDICTION_NATURE": {"COURS_APPEL": ["Nantes"]}}` ; période : `date_debut`, `date_fin`.
3. Chercher : `rechercher_legifrance(recherche="2 à 4 mots", fond="CETAT", filtres=..., tri="DATE_DESC")` pour le récent, `tri="PERTINENCE"` sinon. Cet outil ne renvoie pas de champ `filtres_appliques` : annoncer soi-même dans la réponse le fonds, les filtres et le tri utilisés.
4. Lire une décision : `consulter_legifrance(id)` (CETATEXT, CONSTEXT, CNILTEXT, JUFITEXT, JURITEXT).
5. Avant de conclure qu'une décision manque : relancer sans filtre, avec d'autres mots, et vérifier qu'on cherche dans le bon fonds.

## Méthode 9 : état de la jurisprudence sur une question

Pour répondre à « que juge-t-on sur tel point ? ».

1. **Entrée par thème (Cour de cassation).** `plan_classement_jurisprudence(recherche="bail commercial")` donne les rubriques du plan de classement qui contiennent ces mots. Descendre avec `noeud_id` et `niveau` (niveau de la rubrique + 1). Une rubrique finale donne une décision (identifiant JURITEXT), à lire avec `consulter_legifrance`.
2. **Entrée par article.** `article_et_jurisprudence(code=..., numero=..., publiees_seulement=True)` : arrêts de la Cour de cassation rendus au visa de l'article (et sous ses anciens numéros, méthode 2).
3. **Entrée par mots.** Méthode 7 (judiciaire) et méthode 8 (administratif, constitutionnel), avec les filtres demandés à l'utilisateur.
4. **Pour chaque décision importante**, `chaine_decisions` : vérifier si elle a été cassée ou confirmée ensuite.
5. **Classer** les décisions : la plus haute juridiction d'abord, les arrêts publiés avant les non publiés, puis du plus récent au plus ancien. Signaler les décisions contraires.
6. **Rendre un tableau** : décision (lien), date, solution, apport en une phrase. Ne résumer que ce qui a été lu ; ne pas déduire une « jurisprudence constante » de deux décisions.

## Méthode 10 : compter ou exporter des décisions en volume

1. **Compter.** `statistiques_jurisprudence(juridiction="ca", regrouper_par="location", date_debut="AAAA-MM-JJ")` : nombre de décisions par cour, par année, par juridiction. Il compte ce que contient Judilibre, pas toute l'activité des tribunaux : le dire.
2. **Exporter.** `export_judilibre(juridiction=..., depuis=..., jusqu_au=..., chambre=..., solution=..., publication=...)` parcourt toutes les décisions qui répondent aux filtres, lot par lot, sans la limite de 10 000 résultats. Suivre la valeur `suite` pour le lot suivant. Version abrégée : lire le texte complet avec `consulter_decision_judilibre`.
3. Demander d'abord les filtres à l'utilisateur et annoncer ceux utilisés. Prévenir qu'un gros export consomme beaucoup d'appels : ouvrir un dossier (méthode 16).
4. Pour les simples nouveautés récentes, la méthode 11 suffit.

---

# C. Veille et contrôle

## Méthode 11 : veille (ce qui a changé depuis une date)

1. Un article précis : `versions_article(code=..., numero=..., modifie_depuis="AAAA-MM-JJ")`. Pour l'historique complet, méthode 2.
2. Un code ou une loi entière : `chronologie_texte(texte_id, annee_debut=...)` (identifiant LEGITEXT via `lister_codes`).
3. Nouveaux textes : `lister_lois_et_decrets(publie_du="AAAA-MM-JJ", natures="LOI,ORDONNANCE,DECRET")` (ajouter `ARRETE` si besoin), les plus récents d'abord.
4. Nouvelles décisions judiciaires : `veille_jurisprudence(depuis="AAAA-MM-JJ")`. Demander d'abord à l'utilisateur la période et les filtres (`juridiction`, `chambre`, `publication`), puis les recopier depuis `filtres_appliques` (par exemple `publication="b"` écarte tous les arrêts non publiés). Lire ensuite une décision avec `consulter_decision_judilibre(id)`. Décisions administratives ou constitutionnelles : méthode 8 avec `date_debut` et `tri="DATE_DESC"`.
5. Journal officiel : `journal_officiel()` donne les derniers numéros ; `journal_officiel(jo_id=..., recherche="mots")` cherche dans un numéro.
6. Conventions collectives : `bulletins_conventions_collectives` (méthode 13).
7. Donner la période couverte et dire clairement quand rien n'a changé.

## Méthode 12 : contrôler un texte rédigé (note, conclusions, réponse d'un bot)

**Les articles et les textes :**
1. `verifier_citations(texte)` : chaque article cité existe-t-il, et est-il en vigueur aujourd'hui ? Il contrôle aussi les références européennes et les lois, ordonnances et décrets numérotés (champ `textes_numerotes`). 15 citations au plus par appel : découper un long texte. Une référence qui ressemble à un code d'erreur (ex. « L429-1 ») est un article, pas une erreur à signaler.
2. Un texte libre n'a pas de code de référence : une citation sans code n'est pas rattachée à un code. Le signaler plutôt que de deviner.
3. Pour un article cité « pas en vigueur aujourd'hui » : vérifier s'il l'était à la date des faits (méthode 1) avant de le signaler comme une erreur.
4. Pour un article « introuvable » : chercher un renumérotage (méthode 2, étape 2). Si la référence est datée, vérifier aussi la version à cette date.

**Les décisions** (`verifier_citations` ne les contrôle pas) :
5. Pour chaque décision citée : la retrouver (méthode 7 ou 8, par numéro de pourvoi ou de requête, juridiction et date), la lire, et vérifier que la date, la juridiction, la solution et le passage invoqué correspondent.
6. `historique_publications_judilibre(depuis="AAAA-MM-JJ", action="deleted")` (puis `"updated"`) : vérifier qu'une décision judiciaire citée n'a pas été retirée ou corrigée.
7. `chaine_decisions` : signaler une décision citée qui a été cassée depuis.

**Rendu :**
8. Pour appuyer un argument : `article_et_jurisprudence(code=..., numero=..., publiees_seulement=True)` donne les arrêts de la Cour de cassation rendus au visa de l'article.
9. Rendre un tableau : citation, statut (exacte, à corriger, introuvable, non vérifiée), correction proposée, lien.

---

# D. Domaines particuliers

## Méthode 13 : droit du travail d'une entreprise

1. Trouver le numéro IDCC de la convention collective (il figure sur la fiche de paie). Sans IDCC : `convention_collective(titre="bureaux d'études")` ou `convention_collective(mots_cles="BATIMENT")` liste les conventions qui correspondent.
2. `convention_collective(idcc="1486")` donne la convention, ses textes de base, ses avenants et son plan. Pour un point précis : `convention_collective(idcc="1486", recherche="préavis")`.
3. Lire un article ou une section avec `consulter_legifrance` (identifiant KALIARTI ou KALISCTA).
4. Avenants et accords de branche récents : `bulletins_conventions_collectives(idcc="1486", publie_du="AAAA-MM-JJ")`.
5. Accords propres à l'entreprise (télétravail, salaires, temps de travail) : `accords_entreprise(entreprise="nom ou SIRET")`, puis `consulter_legifrance` (identifiant ACCOTEXT).
6. Rappeler que l'accord d'entreprise, la convention de branche et le Code du travail s'articulent : citer chaque niveau trouvé, sans trancher seul leur ordre d'application.

## Méthode 14 : droit de l'Union européenne (EUR-Lex, sans clé)

1. Un texte connu : `texte_ue(reference="règlement (UE) 2016/679")` (aussi un CELEX, « directive 2019/790 » ou « C-311/18 ») donne titre, dates, en vigueur ou non ; `lire=True` lit le texte par morceaux.
2. Un fait ancien : `texte_ue_a_date(reference, date)` donne la version consolidée applicable à cette date.
3. Un texte à jour ? `liens_texte_ue(reference)` : modifié par, abrogé par, base juridique, versions consolidées.
4. Une directive : `transposition_directive(reference)` liste les mesures françaises notifiées. Une liste vide ne prouve pas l'absence de transposition : vérifier sur Légifrance.
5. Jurisprudence : `arrets_sur_texte_ue(reference)` (arrêts qui interprètent ou invalident un texte, pour le texte entier et pas par article) ; `jurisprudence_cjue(reference="C-311/18")` ou par mots du titre.
6. Chercher par mots : `rechercher_droit_ue` et `jurisprudence_cjue(mots=...)` fonctionnent année par année et sont lents (jusqu'à 40 s) : toujours donner `annee_debut` ; pour un arrêt, c'est l'année de l'affaire (2018 pour C-311/18). Suivre l'indication « suite » pour remonter dans le temps.
7. Pour un article français qui cite du droit européen : `citations_article` (méthode 4). Si Légifrance est bloqué, le dire : la vérification est alors incomplète.

---

# E. Organisation du travail

## Méthode 15 : consultation complète (enchaîner les méthodes)

Pour une vraie question de droit : un cas, une consultation, une note. Chaque étape renvoie à sa méthode.

1. **Cadrer.** Reformuler la question, relever la date des faits et la juridiction concernée. Ce qui manque et change la réponse : le demander à l'utilisateur.
2. **Ouvrir un dossier** (méthode 16).
3. **Textes applicables.** Les retrouver (méthode 3 si le titre est inconnu), puis les lire dans leur version à la date des faits (méthode 1).
4. **Historique** des articles clés (méthode 2) : anciens numéros, modifications récentes, et dates d'entrée en vigueur si elles comptent (méthode 6).
5. **Droit de l'UE** s'il intervient (méthode 14) ; convention collective et accords pour une question de droit du travail (méthode 13).
6. **Jurisprudence** : état de la question (méthode 9), avec les filtres demandés à l'utilisateur. Judiciaire : méthode 7 ; administrative ou constitutionnelle : méthode 8.
7. **Interprétation** si le texte est ambigu : travaux préparatoires et réponses ministérielles (méthode 5).
8. **Contrôle final** de la réponse rédigée (méthode 12) avant de la rendre.
9. **Rendre** : la réponse, les textes et décisions en liens cliquables, les filtres utilisés, et ce qui n'a pas pu être vérifié. Pas d'avis tranché sans source.

## Méthode 16 : travailler en dossier (une affaire OU une recherche)

Un dossier peut être une affaire (« Bail Dupont ») ou une simple recherche sur un sujet (« Prescription des dommages corporels »). Dans les deux cas, ouvrir un dossier dès que la recherche demandera plusieurs appels.

1. `dossier(action="ouvrir", nom="Bail Dupont")` ou `dossier(action="ouvrir", nom="Prescription dommages corporels")` au début. Les réponses y sont gardées sans limite de temps, donc relire ne coûte plus de quota PISTE.
2. Les textes servis depuis un dossier sont des copies datées. Pour la version du jour : `dossier(action="actualiser")`.
3. `dossier(action="voir")` liste les dossiers. `fermer` à la fin.
4. `etat_quota_piste` donne les appels du jour et les blocages en cours. Il ne donne pas le quota restant : ne pas annoncer de chiffre de quota restant à partir de lui.
5. Si un outil échoue ou donne un résultat trompeur, le noter : `carnet_difficultes(action="noter", outil=..., probleme=..., piste=...)`. Ne jamais y écrire de secret ni de donnée personnelle d'un client.

---

## Annexe : outils de secours
- `appel_legifrance(fonction="/...")` : outil « joker » qui appelle directement une fonction de lecture de l'API Légifrance, pour un besoin qu'aucun autre outil ne couvre. Préférer les outils dédiés quand ils existent.
- `tables_annuelles(annee_fin=AAAA)` : tables annuelles du Journal officiel (index analytique, chronologique, de correspondance), en PDF.
- `lister_documents_administratifs(annees="2024,2025")` : documents administratifs publiés sur Légifrance.
- `options_recherche` et `obtenir_taxonomie_judilibre` : valeurs acceptées par les filtres, à consulter avant une recherche filtrée.

## À ne pas faire
- Présenter une version d'article d'aujourd'hui comme celle des faits sans l'avoir vérifié avec la date.
- Donner l'historique d'un article sans avoir cherché ses anciens numéros (méthode 2, étape 2).
- Chercher une décision du Conseil d'État ou du Conseil constitutionnel dans Judilibre (méthode 8).
- Conclure à l'absence d'une décision après une seule recherche.
- Valider une décision citée sans l'avoir relue (méthode 12, étapes 5 à 7).
- Relancer Légifrance pendant un blocage 429, ou annoncer un quota restant à partir de `etat_quota_piste`.
- Affirmer qu'un texte transpose un autre à partir d'une simple citation.
