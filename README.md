<div align="center">
<h1>⚖️ droit-fr-mcp</h1>
<p><strong>Donnez à votre IA un accès au droit français officiel.</strong><br>
Légifrance · Judilibre · droit de l'Union européenne</p>
<p>
<img alt="Licence MIT" src="https://img.shields.io/badge/licence-MIT-blue">
<img alt="44 outils" src="https://img.shields.io/badge/outils-44-success">
<img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-informational">
<img alt="Protocole MCP" src="https://img.shields.io/badge/protocole-MCP-8A2BE2">
</p>
<p>
<a href="#-installer">Installer</a> · <a href="#-clés-piste">Clés PISTE</a> · <a href="#-les-44-outils">Les 44 outils</a> · <a href="MODE_D_EMPLOI.md">Mode d'emploi</a>
</p>
</div>

---

Serveur MCP qui donne à une IA un accès au droit français officiel :
**Légifrance** (codes, lois, décrets, conventions collectives, Journal officiel,
dossiers législatifs, débats, circulaires) et **Judilibre** (jurisprudence de la Cour de cassation),
via l'API PISTE de l'État, ainsi que le **droit de l'Union européenne** (EUR-Lex, sans clé). Il compte **44 outils** et fonctionne avec tout client MCP
(toute application d'IA compatible MCP).

**Sommaire**

- [🚀 Installer](#%F0%9F%9A%80%20Installer)
- [🔑 Clés PISTE](#%F0%9F%94%91%20Cl%C3%A9s%20PISTE)
- [🛡️ Protection du quota](#%F0%9F%9B%A1%EF%B8%8F%20Protection%20du%20quota)
- [🧰 Les 44 outils](#%F0%9F%A7%B0%20Les%2044%20outils)
- [🧠 Compétence pour l'IA](#%F0%9F%A7%A0%20Comp%C3%A9tence%20pour%20l%27IA)
- [🔄 Mettre à jour](#%F0%9F%94%84%20Mettre%20%C3%A0%20jour)
- [✅ Tests](#%E2%9C%85%20Tests)

## En un coup d'œil

| Source | Ce que l'IA peut faire | Clés PISTE |
|---|---|---|
| 🏛️ **Légifrance** | Lire un article (même à une date passée), suivre ses versions et ses citations, lire lois, décrets, Journal officiel, conventions collectives, dossiers législatifs | oui, gratuites |
| 👩‍⚖️ **Judilibre** | Chercher et lire les décisions de la Cour de cassation, suivre une affaire d'appel en cassation, faire de la veille | oui, gratuites |
| 🇪🇺 **EUR-Lex** | Lire règlements, directives et arrêts de la CJUE, voir leur transposition en France | non |

```mermaid
flowchart LR
    IA["🤖 Votre IA"] -->|MCP| S["⚖️ droit-fr-mcp<br/>44 outils"]
    S -->|"clés PISTE"| P["API PISTE de l'État"]
    P --> L["Légifrance"]
    P --> J["Judilibre"]
    S -->|"sans clé"| E["EUR-Lex (Cellar)"]
```

## Origine

Ce projet est issu de [droit-francais-mcp](https://github.com/jmtanguy/droit-francais-mcp), de Jean-Michel Tanguy, publié sous licence MIT. Il n'y a plus le mode « sandbox » de l'ancien projet : le serveur travaille toujours sur l'API de production.

Licence : MIT (voir `LICENSE`).

**Ce qui s'ajoute, en bref :** suivi d'un article (versions, ancienne et nouvelle numérotation,
vérification de citations), textes (plan, chronologie, version à une date, Journal officiel,
conventions collectives), Parlement, jurisprudence (chaîne appel → cassation, statistiques,
veille, gros export), dossiers, état du quota, accès « joker » à l'API Légifrance.

## 🚀 Installer

**Tout est dans le [mode d'emploi](MODE_D_EMPLOI.md)** : clés PISTE, installation, vérification.

Le mode d'emploi se lit avec ou sans IA : donnez à votre IA l'adresse de ce dépôt et demandez-lui de
le lire puis de vous l'expliquer, ou suivez-le vous-même. Il faut des clés PISTE gratuites
([piste.gouv.fr](https://piste.gouv.fr)). Quatre méthodes, à prendre dans cet ordre :

| Méthode | Testé |
|---|---|
| 1. Marketplace : ajouter l'adresse du dépôt dans l'écran des plugins | en partie : oui dans Claude Desktop et Claude Code (terminal) ; Codex pas encore |
| 2. Plugin `droit-fr-mcp-plugin-<version>.zip` (page [Releases](https://github.com/pierremndg/droit-fr-mcp/releases)), qui apporte les 44 outils et le mode d'emploi pour l'IA | oui, application par application (voir le mode d'emploi) |
| 3. Paquet `.mcpb` (Claude Desktop, outils seuls) | oui, dans Claude Desktop |
| 4. Sans rien de tout ça : l'IA installe tout elle-même | oui, sur OpenBot |

Pour la méthode 2, testé : Claude Desktop (import du zip), Antigravity, Mistral Vibe (dossier du
plugin), Codex (catalogue local créé par l'IA), Claude Code, et leurs versions terminal.
Autre application compatible MCP : le plugin si elle en accepte, sinon méthode 4.

## 🔑 Clés PISTE

Le serveur interroge l'API officielle PISTE, qui demande des clés personnelles et gratuites (identifiant et secret **OAuth**, créés dans une **application** PISTE de production, pas « sandbox »). Elles
ne sont pas fournies avec le projet et ne sont jamais écrites dans le code. Le plus sûr est de les
ranger dans le coffre-fort de l'ordinateur (service `droit-fr-mcp`) ; les autres façons sont dans
le [mode d'emploi](MODE_D_EMPLOI.md#autres-façons-de-ranger-les-clés-moins-sûres). Ne jamais les écrire dans
la configuration de l'application d'IA.

Ordre de lecture du serveur : variables d'environnement (cases de l'application), coffre,
`.env`, dossier de clés (`PISTE_DOSSIER_CLES`). Une valeur vide ou `-` est ignorée.

**Qui peut lire les clés ?** Le serveur les lit pour parler à PISTE, mais ne les renvoie jamais
à l'IA et ne les écrit dans aucun journal. Un fichier `.env` ou un dossier de clés ordinaire est
du texte en clair : un agent qui a accès à vos fichiers peut l'ouvrir.

**Si les clés manquent**, le serveur démarre quand même, et chaque outil répond par un message
qui explique ces étapes. L'IA peut donc guider l'utilisateur sans qu'il ait lu ce fichier.
Les clés ne doivent jamais être écrites dans la conversation.

## 🛡️ Protection du quota

`piste_http.py` passe tous les appels et protège le quota PISTE :

- une seconde minimum entre deux appels ;
- une réponse déjà reçue est gardée en mémoire 60 minutes (aucun nouvel appel) ;
- dossiers : avec l'outil `dossier` (« ouvrir » un nom, ex. « Bail Dupont »), chaque réponse
  est aussi rangée dans ce dossier et y reste sans limite de temps. Le dossier reste ouvert
  jusqu'à « fermer », même après un redémarrage. Les textes servis sont alors des copies
  datées : « actualiser » efface les copies pour relire PISTE, « supprimer » efface le dossier ;
- après une erreur 429, plus aucun appel n'est envoyé jusqu'à l'heure de reprise ;
- panne passagère de PISTE (502, 503, 504, coupure réseau) : 2 nouveaux essais après
  2 puis 5 secondes (un seul si PISTE n'a pas répondu à temps) ; jamais pour un quota
  atteint ni une requête refusée ;
- l'outil `etat_quota_piste` montre les compteurs du jour et les blocages en cours, avec les en-têtes de limite renvoyés par PISTE lors d'un 429 (champ `en_tetes_limite`) ;
- filet de sécurité : une réponse de plus de 600 000 octets est coupée avec un message
  (sauf `export_judilibre`, dont la fin porte le curseur du lot suivant).

L'état (mémoire, compteurs, carnet) est gardé dans le dossier `.droit-fr-mcp` du
dossier personnel de l'utilisateur, créé au premier lancement. Il contient aussi
`jeton_<empreinte>.json` : le jeton d'accès PISTE (valable environ une heure), réservé à
l'utilisateur ; il peut être supprimé sans risque, il sera redemandé. Le jeton est réutilisé
entre deux démarrages pour économiser les demandes au serveur de jetons. La variable
`PISTE_ETAT_DIR` permet d'en choisir un autre.

## 🧰 Les 44 outils

<details>
<summary><b>Voir la liste des outils, par thème</b></summary>


**Légifrance : lire un texte**
`rechercher_legifrance` (tri par date propre à chaque fonds, filtres avancés `filtres`,
valeurs possibles de chaque filtre avec `voir_filtres`), `consulter_legifrance` (lit n'importe quelle référence : identifiant
Légifrance, NOR, adresse ELI, numéro de circulaire, élément de convention collective KALI…,
dossier législatif JORFDOLE, fichier de débat `AN_2024-004.pdf`, ancien identifiant ;
un texte trop long se lit par morceaux avec `debut`), `options_recherche` (valeurs
possibles des filtres de recherche Légifrance et Judilibre, dont les tris, filtres et
champs de chaque fonds),
`article_de_code`, `plan_texte`, `lister_codes`, `suggestions_legifrance`,
`version_texte_a_date` (version en vigueur à une date)

**Légifrance : suivre un article**
`versions_article` (historique, comparaison entre deux dates, veille depuis une date, anciens et nouveaux numéros), `citations_article` (textes français et européens cités par l'article, vérifiés, textes qui le citent, fiches Service-Public),
`chronologie_texte` (accepte aussi `element_id` pour une section), `verifier_citations`,
`article_et_jurisprudence`

**Légifrance : listes et publications**
`lister_lois_et_decrets`, `journal_officiel` (derniers numéros ou sommaire d'un numéro),
`convention_collective` (par IDCC, ou recherche par titre ou mots-clés),
`bulletins_conventions_collectives` (BOCC), `accords_entreprise`,
`lister_documents_administratifs`, `tables_annuelles`, `dates_sans_journal_officiel`

**Parlement**
`lister_dossiers_legislatifs` (législature en cours par défaut, avec la liste des législatures),
`lister_debats_parlementaires`, `lister_questions_ecrites`

**Judilibre (Cour de cassation)**
`rechercher_jurisprudence_judilibre`, `consulter_decision_judilibre` (par identifiant, numéro
de pourvoi, numéro RG ou ECLI ; option `documents_seulement` pour le rapport, l'avis et le
communiqué), `obtenir_taxonomie_judilibre`, `statistiques_jurisprudence`, `chaine_decisions`,
`plan_classement_jurisprudence` (plan thématique de la Cour de cassation, via Légifrance),
`veille_jurisprudence` (décisions mises en ligne sur une période),
`historique_publications_judilibre` (ajouts, corrections, retraits),
`export_judilibre` (gros export par lots, sans la limite de 10 000 décisions)

**Droit de l'Union européenne (EUR-Lex, sans clé ni inscription)**
Source : base publique Cellar de l'Office des publications de l'Union européenne.
`texte_ue` (fiche d'un règlement, d'une directive ou d'un arrêt, lecture du texte par morceaux),
`texte_ue_a_date` (version consolidée applicable à une date), `rechercher_droit_ue` (par mots du
titre, année par année : indiquer `annee_debut`), `liens_texte_ue` (modifié par, abrogé par,
base juridique, versions consolidées), `transposition_directive` (mesures françaises notifiées
à la Commission), `jurisprudence_cjue` (par numéro d'affaire `C-311/18` ou par mots du titre),
`arrets_sur_texte_ue` (arrêts qui interprètent ou invalident un texte). `verifier_citations`
contrôle aussi les références européennes. Limites : les liens de transposition ne couvrent que
les mesures notifiées ; les liens entre arrêts et textes valent pour le texte entier, pas par
article ; Cellar peut ralentir ou refuser quand il est très sollicité (le serveur réessaie).

**Divers**
`etat_quota_piste`, `dossier` (garder les réponses d'une affaire ou d'une recherche sans limite de temps),
`appel_legifrance` (outil « joker » : n'importe quelle fonction de
lecture de l'API Légifrance, pour un besoin qu'aucun autre outil ne couvre),
`carnet_difficultes` (l'IA note les difficultés rencontrées, dans le fichier local
`carnet_difficultes.jsonl` du dossier d'état ; ce qui ressemble à un jeton est masqué)

Les réponses sont allégées par défaut ; `brut=True` donne la réponse complète de l'API.
Une réponse trop longue est remplacée par son plan (table des matières).

</details>

## 🧠 Compétence pour l'IA

Le fichier `skills/droit-fr-mcp/SKILL.md` explique à l'IA comment enchaîner les outils
(article à une date, suivi d'une décision, dossier, convention collective, veille, droit de l'Union
européenne). Le plugin l'installe tout seul ; le `.mcpb` et le `.whl` ne la contiennent pas. Sans
le plugin, copier le dossier `skills/droit-fr-mcp` (dans le projet ou dans le zip du plugin) dans
le dossier de compétences de votre application d'IA, s'il en gère (voir sa documentation), ou
coller `SKILL.md` dans ses instructions.

## Organisation du code

<details>
<summary><b>Voir le rôle de chaque fichier</b></summary>


| Fichier | Rôle |
|---|---|
| `droit_fr_mcp.py` | Serveur : création, clients des API, assemblage des outils |
| `outils_recherche.py` | 6 outils : `options_recherche`, `rechercher_legifrance`, `consulter_legifrance`, `article_de_code`, `etat_quota_piste`, `dossier` |
| `outils_judilibre_base.py` | 3 outils Judilibre : taxonomie, recherche, lecture d'une décision |
| `documentation_filtres.py` | Textes des 12 ressources de documentation des filtres |
| `filet_taille.py` | Garde-fou : coupe une réponse anormalement grosse |
| `outils_plus.py` | Aides communes aux autres outils |
| `outils_articles.py`, `outils_textes.py`, `outils_conventions_jo.py`, `outils_parlement.py`, `outils_complements.py`, `outils_judilibre.py`, `outils_avances.py`, `outils_ue.py` | Les 35 autres outils, par thème |
| `options_legifrance.py` | Tris, filtres et champs de chaque fonds Légifrance (tableau officiel DILA) |
| `outils_communs.py` | Petites fonctions partagées (listes, dates, texte) |
| `api_legifrance.py`, `api_judilibre.py`, `api_eurlex.py` | Clients des API Légifrance et Judilibre (PISTE) et d'EUR-Lex (sans clé) |
| `piste_http.py` | Appels réseau, quota, mémoire |
| `client_piste.py` | Connexion à PISTE : jeton d'accès, gardé entre deux démarrages |
| `outils_consultation.py` | Lecture d'un texte par référence (utilisé par `consulter_legifrance`) |
| `identifiants.py` | Lecture des clés |
| `nettoyage.py` | Allègement des réponses |
| `Légifrance.json` | Spécification officielle de l'API Légifrance |
| `mettre_a_jour_les_dependances.py` | Mise à jour prudente des dépendances (testée avant d'être appliquée) |
| `Mettre_a_jour_les_dependances.bat`, `mettre_a_jour_les_dependances.command` | Lancent cette mise à jour d'un double-clic (Windows, macOS) |

</details>

## 🔄 Mettre à jour

Rien ne se met à jour tout seul : installer la nouvelle version de la même façon (voir le
[mode d'emploi](MODE_D_EMPLOI.md#mettre-à-jour)). Code complet : `git pull`, puis
`Mettre_a_jour_les_dependances.bat` (Windows) ou `mettre_a_jour_les_dependances.command` (macOS),
qui essaie les nouvelles bibliothèques à part, lance les tests et n'installe que si tout passe.

## ✅ Tests

Les tests ne font aucun appel réseau :

```
python -m unittest discover -s tests
```
