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
<a href="#-installer">Installer</a> · <a href="#-1-obtenir-vos-clés-piste">Clés PISTE</a> · <a href="#-les-44-outils">Les 44 outils</a>
</p>
</div>

---

Serveur MCP qui donne à une IA un accès au droit français officiel :
**Légifrance** (codes, lois, décrets, conventions collectives, Journal officiel,
dossiers législatifs, débats, circulaires) et **Judilibre** (jurisprudence de la Cour de cassation),
via l'API PISTE de l'État, ainsi que le **droit de l'Union européenne** (EUR-Lex, sans clé). Il compte **44 outils** et fonctionne avec tout client MCP
(toute application d'IA compatible MCP).


**Sommaire** (un lien pour GitHub, un pour Obsidian)

- 🚀 Installer : [GitHub](#-installer) · [[#🚀 Installer|Obsidian]]
  - 🔑 1. Obtenir vos clés PISTE : [GitHub](#-1-obtenir-vos-cl%C3%A9s-piste) · [[#🔑 1. Obtenir vos clés PISTE|Obsidian]]
  - 📦 2. Installer, choisir la méthode : [GitHub](#-2-installer-choisir-la-m%C3%A9thode) · [[#📦 2. Installer, choisir la méthode|Obsidian]]
  - 🗝️ 3. Ranger vos clés : [GitHub](#%EF%B8%8F-3-ranger-vos-cl%C3%A9s) · [[#🗝️ 3. Ranger vos clés|Obsidian]]
  - ✅ 4. Vérifier : [GitHub](#-4-v%C3%A9rifier) · [[#✅ 4. Vérifier|Obsidian]]
  - 🆘 Si ça ne marche pas : [GitHub](#-si-%C3%A7a-ne-marche-pas) · [[#🆘 Si ça ne marche pas|Obsidian]]
- 🔐 Comment le serveur lit les clés : [GitHub](#-comment-le-serveur-lit-les-cl%C3%A9s) · [[#🔐 Comment le serveur lit les clés|Obsidian]]
- 🛡️ Protection du quota : [GitHub](#%EF%B8%8F-protection-du-quota) · [[#🛡️ Protection du quota|Obsidian]]
- 🧰 Les 44 outils : [GitHub](#-les-44-outils) · [[#🧰 Les 44 outils|Obsidian]]
- 🧠 Compétence pour l'IA : [GitHub](#-comp%C3%A9tence-pour-lia) · [[#🧠 Compétence pour l'IA|Obsidian]]
- 🔄 Mettre à jour : [GitHub](#-mettre-%C3%A0-jour) · [[#🔄 Mettre à jour|Obsidian]]
- ✅ Tests : [GitHub](#-tests) · [[#✅ Tests|Obsidian]]

## En un coup d'œil

| Source | Ce que l'IA peut faire | Clés PISTE |
|---|---|---|
| 🏛️ **Légifrance** | Lire un article (même à une date passée), suivre ses versions et ses citations, lire lois, décrets, Journal officiel, conventions collectives, dossiers législatifs | oui, gratuites |
| 👩‍⚖️ **Judilibre** | Chercher et lire les décisions de la Cour de cassation, suivre une affaire d'appel en cassation, faire de la veille | oui, gratuites |
| 🇪🇺 **EUR-Lex** | Lire règlements, directives et arrêts de la CJUE, voir leur transposition en France | non |

```mermaid
flowchart TD
    IA["🤖 Votre IA"] -->|MCP| S["⚖️ droit-fr-mcp<br/>44 outils"]
    S -->|clés PISTE| P["API PISTE"]
    S -->|sans clé| E["EUR-Lex"]
    P --> L["Légifrance"]
    P --> J["Judilibre"]
```

## Origine

Ce projet est issu de [droit-francais-mcp](https://github.com/jmtanguy/droit-francais-mcp), de Jean-Michel Tanguy, publié sous licence MIT. Il n'y a plus le mode « sandbox » de l'ancien projet : le serveur travaille toujours sur l'API de production.

Licence : MIT (voir `LICENSE`).

**Ce qui s'ajoute, en bref :** suivi d'un article (versions, ancienne et nouvelle numérotation,
vérification de citations), textes (plan, chronologie, version à une date, Journal officiel,
conventions collectives), Parlement, jurisprudence (chaîne appel → cassation, statistiques,
veille, gros export), dossiers, état du quota, accès « joker » à l'API Légifrance.


## 🚀 Installer

**Quatre étapes, avec ou sans IA.** Une API est la porte d'accès que Légifrance, Judilibre et
EUR-Lex ouvrent aux programmes. L'API PISTE de l'État la donne gratuitement, contre des clés
personnelles : c'est l'objet de l'étape 1.

| Étape | Ce que vous faites |
|---|---|
| **🔑 1. Clés PISTE** | Obtenir vos clés, gratuites |
| **📦 2. Installer** | Choisir une des quatre méthodes |
| **🗝️ 3. Ranger vos clés** | Les mettre à l'abri, jamais dans la conversation |
| **✅ 4. Vérifier** | Poser une première question de droit |

Ce guide se lit **avec ou sans IA** :
- **Avec une IA** : donnez-lui l'adresse de ce dépôt (`https://github.com/pierremndg/droit-fr-mcp`)
  et demandez-lui de lire ce guide, puis de vous expliquer l'installation étape par étape. Elle
  vous dit quelle méthode prendre et vous guide.
- **Sans IA** : suivez simplement les étapes, et à l'étape 2 choisissez la méthode qui vous convient.

> ⚠️ **Ne donnez jamais vos clés à une IA dans la conversation.**

Les fichiers se téléchargent sur la page [Releases](https://github.com/pierremndg/droit-fr-mcp/releases).

### 🔑 1. Obtenir vos clés PISTE

PISTE est le portail officiel de l'État qui donne accès à Légifrance et Judilibre. C'est gratuit, et
à faire une seule fois.

1. **Créez un compte** sur [piste.gouv.fr](https://piste.gouv.fr) : bouton **« Créer un compte »**,
   formulaire à remplir, case des conditions d'utilisation (CGU) du site à cocher, puis le petit
   test anti-robot (captcha). **Activez ensuite le compte** avec le lien reçu par e-mail (regardez
   les courriers indésirables).
2. **Demandez l'accès aux API et acceptez leurs conditions.** C'est l'étape qu'on oublie le plus.
   Dans le menu **Liste des API**, ouvrez **Légifrance**, puis **Judilibre**, et cliquez sur
   **« Demander l'accès »** : un formulaire s'ouvre (un motif, l'application visée, les droits
   demandés), à valider avec **« Soumettre »**. Si PISTE vous montre aussi une page de
   **consentement aux CGU des API** (« Consentement CGU API » dans des guides d'utilisateurs), acceptez
   les CGU de Légifrance **et** de Judilibre, pour la **production** (pas seulement « sandbox »).
3. **Créez une application de production.** À l'ouverture du compte, PISTE crée tout seul une
   application « sandbox » (d'essai) : ne vous en servez pas. Dans le menu **Applications**, cliquez
   sur **« Créer une application »**, donnez-lui un nom (lettres, chiffres, « - » ou « _ »
   seulement), puis **ajoutez-lui les API Légifrance et Judilibre**. Le plus simple est d'utiliser
   la **même application** pour les deux.
4. **Générez les clés OAuth de cette application** : dans l'onglet **Authentification**, section
   « Identifiants OAuth », bouton **« Générer »**, type d'application **« Confidentiel »**, puis
   **« Générer un client »**. Vous obtenez l'**identifiant client** (« Client ID ») et le **secret**
   (« Client Secret »). Attention, la page propose aussi une « clé d'API » (API Key) : ce n'est pas ce
   qu'il faut, prenez bien les identifiants **OAuth**.

> ℹ️ **À savoir.** Les étapes 1, 3 et 4 et le formulaire de demande d'accès (étape 2) suivent le
> [guide officiel de PISTE](https://piste.gouv.fr/images/com_apiportal/documentation/UserGuide_navigation_FR.pdf)
> (PDF en français). La page « Consentement CGU API » n'y figure pas : elle vient de guides
> d'utilisateurs, et les noms des menus peuvent changer. Si un libellé ne correspond pas, cherchez les
> mots « CGU », « accès » ou « application ». L'activation peut prendre un peu de temps.
> Une erreur « 403 » signifie en général que l'accès à l'API ou ses CGU manquent ; « invalid_client »
> signifie souvent que vous avez pris des clés « sandbox » au lieu de celles de la production.

Pourquoi pas « sandbox » : c'est un bac à sable de test, avec des données d'essai. Le serveur
interroge toujours le vrai service (la production) : des clés « sandbox » ne marcheront pas.

Pourquoi OAuth : c'est la façon dont PISTE vérifie qui vous êtes. Le serveur présente votre
identifiant et votre secret, PISTE répond par un jeton temporaire, et le serveur s'en sert pour
chaque demande. Vous n'avez rien d'autre à faire : seules ces deux valeurs comptent.

> ⚠️ **Ne les écrivez jamais dans la conversation avec l'IA**, ni dans un mail.

### 📦 2. Installer, choisir la méthode

**Si vous êtes l'IA qui lit ce guide** : repérez l'application de l'utilisateur (demandez-lui si
besoin), annoncez en une phrase la méthode que vous prenez, puis **guidez-le pas à pas** : il clique,
vous expliquez. Ne faites vous-même (commandes, dossiers) que ce qu'il ne peut pas faire dans son
application, et dites-le. Ne lui demandez jamais ses clés dans la conversation.

**Si vous installez vous-même, sans IA** : regardez le tableau ci-dessous, choisissez la méthode qui
correspond à votre application, puis lisez seulement la partie de cette méthode. Dans Claude Desktop, les
méthodes 1, 2 (import du zip) et 3 se font en quelques clics ; les autres applications demandent de
poser des dossiers ou de taper des commandes, et la méthode 4 est faite pour une IA : mieux vaut les
confier à une IA. Dans cette partie, « l'utilisateur » désigne la personne qui installe.

Il y a quatre méthodes. **Prenez la première qui s'applique**, dans cet ordre :

| Méthode | En deux mots | Testé |
|---|---|---|
| **1. Marketplace** (catalogue) | Ajouter l'adresse du dépôt GitHub dans l'écran des plugins de l'application. | **oui**, dans Claude Desktop, Claude Code (terminal) et Codex |
| **2. Plugin** | Importer le zip ou poser le dossier. | **oui**, application par application (tableau de la méthode 2) |
| **3. Paquet `.mcpb`** | Claude Desktop seulement, outils seuls, sans la compétence pour l'IA. | **oui**, dans Claude Desktop |
| **4. Sans rien de tout ça** | L'IA installe tout elle-même, seule. | **oui**, sur OpenBot |

Le plugin et le paquet `.mcpb` se téléchargent sur la page
[Releases](https://github.com/pierremndg/droit-fr-mcp/releases). Le plugin a besoin du petit programme
gratuit **uv** ([docs.astral.sh/uv](https://docs.astral.sh/uv/)) : vérifiez `uv --version`, sinon
installez-le.

#### Méthode 1 : marketplace (catalogue)

Un catalogue (« marketplace » en anglais) est une liste de plugins avec l'endroit où les trouver, comme
une fiche de bibliothèque. Ici, c'est le dépôt `pierremndg/droit-fr-mcp` lui-même. Les mises à jour
viennent avec. *Testé : oui, dans Claude Desktop, Claude Code (terminal) et Codex.* Si ça échoue,
passez à la méthode 2.

| Application | Comment faire | Testé |
|---|---|---|
| Claude Desktop | Dans **Plugins**, **Add marketplace**, choisir un dépôt GitHub, saisir `pierremndg/droit-fr-mcp`. | oui |
| Claude Code | Dans le terminal : `claude plugin marketplace add pierremndg/droit-fr-mcp` puis `claude plugin install droit-fr-mcp@droit-fr-mcp` (vous les tapez, ou votre IA). Le plugin demande ensuite ses deux clés. | oui |
| Codex | Ajouter le dépôt `pierremndg/droit-fr-mcp` comme catalogue de plugins, puis installer `droit-fr-mcp`. Le détail des écrans n'est pas décrit ici : voir la documentation de Codex ou demander à votre IA. | oui |
| Antigravity, Mistral Vibe | Pas de catalogue : méthode 2. | |

Claude Code ne voit une nouvelle version que si le numéro de version change.

#### Méthode 2 : plugin

Le plugin est un seul fichier, `droit-fr-mcp-plugin-<version>.zip`, qui apporte les 44 outils **et** la
compétence pour l'IA. Vous pouvez l'installer **vous-même, à la main**, ou le **faire faire par
votre IA** : les deux marchent quand l'application le permet. Le tableau donne les deux, application
par application (`~` = votre dossier personnel). Le dossier `droit-fr-mcp/` doit contenir directement
`plugin.json`.

| Application | À la main (vous) | Par votre IA | Testé |
|---|---|---|---|
| **Claude Desktop** | Ouvrez **Plugins** (pas Extensions), importez le zip, puis tapez vos deux clés dans les paramètres du plugin. | Impossible : les plugins sont rangés sur votre compte Claude en ligne, qu'une IA ne peut pas modifier. Elle vous guide, et c'est vous qui importez. | oui |
| **Claude Code** | Si `claude plugin list` montre déjà droit-fr-mcp, rien à faire. Sinon, tapez les commandes de la méthode 1, puis les clés à `-` : `echo '{"piste_client_id":"-","piste_client_secret":"-"}' \| claude plugin configure droit-fr-mcp@droit-fr-mcp --values-stdin`, et relancez Claude Code. | Elle tape ces commandes pour vous. | oui |
| **Antigravity** | Décompressez le zip dans `~/.gemini/config/plugins/droit-fr-mcp/`, redémarrez, activez le plugin, mettez `-` dans les deux cases de clés. | Elle décompresse le dossier ; vous redémarrez, activez et mettez `-`. | oui |
| **Antigravity `agy`** | Si `agy plugin list` montre déjà droit-fr-mcp, rien à faire. Sinon `agy plugin install <dossier décompressé>` (si « Accès refusé », relancer une fois), puis `/plugin`, activer, `-` dans les deux cases. | Elle tape la commande ; vous activez et mettez `-`. | oui |
| **Codex** | Possible mais long : un catalogue local à créer (voir plus bas) et deux commandes. Mieux vaut le faire faire par l'IA. | Elle crée le catalogue local, tape `codex plugin marketplace add <dossier>` puis `codex plugin add droit-fr-mcp@droit-fr-mcp`. Vous redémarrez Codex et autorisez chaque outil à la première utilisation. | oui |
| **Mistral Vibe** | Décompressez le zip dans `~/.vibe/plugins/droit-fr-mcp/`, redémarrez. | Elle décompresse le dossier ; vous redémarrez. | oui |
| **Autre application** | Si sa documentation dit qu'elle installe des plugins, essayez le plugin (format ouvert [agent-plugins](https://agent-plugins.org) : `plugin.json` et `mcp.json`) et vérifiez que les outils apparaissent. Sinon, méthode 3 ou 4. | idem | selon l'application |

Pour une mise à jour, écrasez les fichiers sans supprimer le dossier.

**Pourquoi un catalogue pour Codex ?** Codex n'installe un plugin que depuis un
catalogue, même local. On en crée un tout petit : un dossier durable, par exemple
`~/.codex/droit-fr-mcp/`, qui contient le zip décompressé dans `plugins/droit-fr-mcp/` et le
fichier ci-dessous. Le catalogue porte le même nom que le plugin, `droit-fr-mcp`, donc le plugin
s'appelle `droit-fr-mcp@droit-fr-mcp` (nom du plugin, puis nom du catalogue).

Fichier `.agents/plugins/marketplace.json` pour Codex :
```json
{
  "name": "droit-fr-mcp",
  "interface": { "displayName": "Droit français (droit-fr-mcp)" },
  "plugins": [
    {
      "name": "droit-fr-mcp",
      "source": { "source": "local", "path": "./plugins/droit-fr-mcp" },
      "policy": { "installation": "AVAILABLE", "authentication": "ON_INSTALL" },
      "category": "Productivity"
    }
  ]
}
```

**Versions terminal** (Claude Code, Antigravity `agy`, Codex, Mistral Vibe) : le même plugin y
fonctionne (testé). S'il est déjà installé dans l'application, il est en général disponible dans le
terminal ; sinon, utilisez les commandes du tableau.

**Vibe** : la **première** ouverture est lente (le serveur prépare son environnement, environ une
minute) et peut afficher le plugin sans ses outils. Dans ce cas, fermez Vibe complètement, rouvrez-le
et ouvrez une nouvelle session. Ne lancez pas le serveur à la main dans le dossier du plugin : cela y
ajoute des fichiers, que Vibe refuse ensuite.

#### Méthode 3 : paquet `.mcpb` (Claude Desktop, outils seuls)

*Testé : oui, dans Claude Desktop.* Il installe les outils **sans** la compétence pour l'IA. Ouvrez
Claude Desktop, **Paramètres**, **Extensions**, glissez-y `droit-fr-mcp-<version>.mcpb` et tapez vos
clés dans les cases demandées. À préférer seulement si le plugin est impossible : Anthropic met le
plugin en avant.

#### Méthode 4 : sans rien de tout ça (l'IA fait tout, seule)

*Testé : oui, sur OpenBot.* Pour une application qui n'accepte ni catalogue, ni plugin, ni `.mcpb`, ou si uv ne peut pas être
installé. Cette méthode est **rédigée pour une IA** : si vous installez vous-même, confiez-lui ce guide
et demandez-lui de suivre cette méthode. *Instructions pour l'IA : annoncez chaque étape à l'utilisateur en une phrase.*

1. Vérifiez Python 3.11+ (`python --version`) ; sinon dites à l'utilisateur de l'installer
   ([python.org](https://www.python.org/downloads/), cocher « Add Python to PATH » sous Windows).
2. Dans un dossier choisi avec l'utilisateur, téléchargez le `.whl` de la dernière
   [release](https://github.com/pierremndg/droit-fr-mcp/releases), puis `python -m venv .venv` et
   `.venv/Scripts/pip install <fichier.whl>` (Windows) ou `.venv/bin/pip install <fichier.whl>`
   (macOS, Linux).
3. Branchez le serveur sur l'application, selon sa propre documentation : commande = chemin absolu de
   `.venv/Scripts/droit-fr-mcp.exe` (Windows) ou `.venv/bin/droit-fr-mcp`, variable
   `PYTHONIOENCODING=utf-8`. **Aucune clé dans cette configuration.** Dites ce que vous modifiez.
   Exemple courant :
   ```json
   { "mcpServers": { "droit-fr-mcp": {
       "command": "CHEMIN/.venv/Scripts/droit-fr-mcp.exe",
       "env": { "PYTHONIOENCODING": "utf-8" } } } }
   ```
4. **Installez la compétence (obligatoire)** : copiez `skills/droit-fr-mcp` (GitHub ou zip du
   plugin) dans le dossier de compétences de l'application ; si elle n'en a pas, l'utilisateur
   colle `SKILL.md` dans les instructions de son IA.
5. Rangez les clés avec l'utilisateur (étape 3). Si c'est le coffre, utilisez `.venv/Scripts/keyring`
   (ou `.venv/bin/keyring`) à la place de `uvx keyring`.
6. **Mise à jour** : voir [Mettre à jour](#-mettre-à-jour).

### 🗝️ 3. Ranger vos clés

Vous avez vos deux valeurs (identifiant et secret). Choisissez **une** façon de les ranger, de la
plus sûre à la moins sûre. Le serveur les cherche dans cet ordre : cases de l'application, coffre,
`.env`, dossier de clés. Une case vide ou contenant `-` est ignorée.

#### Les cases ou l'espace de clés de votre application

- **Claude Desktop** : rien de plus, les cases du plugin rangent vos clés dans le coffre-fort de
  l'ordinateur.
- **Une application qui a son propre espace pour les clés** (par exemple OpenBot, avec ses
  réglages de serveurs et son coffre) : utilisez-le d'abord, c'est le plus simple. Demandez à votre
  IA où l'application range réellement les valeurs : certaines les gardent chiffrées, d'autres en
  clair.
- **Antigravity** affiche des cases de clés, mais il les enregistre en clair dans un fichier :
  mettez-y seulement `-` et utilisez le coffre.

#### Le coffre-fort de l'ordinateur (le plus sûr pour les applications sans case)

Pour Codex, Vibe et les applications sans case de clés. Demandez à votre IA « ouvre-moi la fenêtre
pour ranger mes clés PISTE dans le coffre », ou, sous Windows, faites-le par clics : menu Démarrer,
**Gestionnaire d'identification**, **Informations d'identification Windows**, **Ajouter des
informations d'identification génériques**, deux fois :

| Case | 1re fois | 2e fois |
|---|---|---|
| Adresse | `PISTE_CLIENT_ID@droit-fr-mcp` | `PISTE_CLIENT_SECRET@droit-fr-mcp` |
| Nom d'utilisateur | `PISTE_CLIENT_ID` | `PISTE_CLIENT_SECRET` |
| Mot de passe | votre identifiant PISTE | votre secret PISTE |

#### Autres façons de ranger les clés (moins sûres)

- **Un dossier de clés** hors du projet, avec deux fichiers texte **sans extension** nommés
  `PISTE_CLIENT_ID` et `PISTE_CLIENT_SECRET` (la valeur seule dedans). Attention, le Bloc-notes
  ajoute `.txt` tout seul. On indique au serveur le chemin du dossier avec `PISTE_DOSSIER_CLES`.
- **Les réglages de l'application**, quand elle le permet. Dans Codex, le fichier `config.toml`
  accepte, pour un serveur, soit les valeurs en clair (`env`, déconseillé), soit le **nom** d'une
  variable de votre ordinateur (`env_vars`) : la clé reste alors hors du fichier. Prévu par la
  documentation de Codex, **pas encore testé** avec ce plugin.
- **Un fichier `.env`** (installation sans plugin seulement), placé dans le dossier qui contient
  `.venv`. Clés en clair : à garder pour un ordinateur personnel.

#### À retenir

Ne mettez jamais vos clés dans la conversation avec l'IA, ni dans la configuration de votre
application d'IA. Si une clé a fuité, supprimez-la sur PISTE et créez-en une nouvelle.

#### Si vous êtes l'IA : ranger les clés avec l'utilisateur

**D'abord, présentez-lui toutes les méthodes ci-dessus, de la plus sûre à la moins sûre, avec ce qui
est testé ou non, et laissez-le choisir.** Ne choisissez pas à sa place, y compris le coffre. Pour les
méthodes autres que le coffre, c'est lui qui écrit les valeurs, jamais vous.

**S'il choisit le coffre**, ouvrez une **fenêtre séparée** où il tape lui-même les deux valeurs
(masquées) :
- Windows :
  ```
  cmd /c start "Cles PISTE" cmd /c "uvx keyring set droit-fr-mcp PISTE_CLIENT_ID && uvx keyring set droit-fr-mcp PISTE_CLIENT_SECRET"
  ```
- macOS (non testé) :
  ```
  osascript -e 'tell application "Terminal" to do script "uvx keyring set droit-fr-mcp PISTE_CLIENT_ID; uvx keyring set droit-fr-mcp PISTE_CLIENT_SECRET"'
  ```
- Si la fenêtre ne s'ouvre pas (Windows) : ouvrez le Gestionnaire d'identification
  (`control /name Microsoft.CredentialManager`) et guidez-le avec le tableau ci-dessus.

**À ne pas faire** : créer le compte PISTE à sa place ; demander, lire, afficher ou écrire les clés
(pas de `keyring get`, jamais `keyring set` dans votre propre terminal) ; modifier la configuration
de l'application sans le dire.

### ✅ 4. Vérifier

**Fermez complètement l'application** (pas seulement la fenêtre) et rouvrez-la. Demandez :
**« Donne-moi l'article 1240 du Code civil. »** L'IA doit citer le texte officiel. La première fois,
cela peut prendre une minute.

### 🆘 Si ça ne marche pas

- **Les outils n'apparaissent pas** : fermez complètement l'application et rouvrez-la ; vérifiez
  que uv est installé.
- **« Clés PISTE introuvables »** : vos clés ne sont pas rangées ; le message explique quoi faire.
- **Les outils apparaissent deux fois** : désactivez l'ancien paquet `.mcpb` dans Extensions.
- **Erreur 400** : clés incorrectes. **Erreur 403** : l'application PISTE n'est pas abonnée à
  l'API. **Erreur 429** : quota du jour atteint, l'outil `etat_quota_piste` donne l'heure de reprise.

## 🔐 Comment le serveur lit les clés

Les clés sont personnelles et gratuites (identifiant et secret **OAuth**, créés dans une
**application** PISTE de production, pas « sandbox »). Elles ne sont pas fournies avec le projet et
ne sont jamais écrites dans le code. Pour les obtenir et les ranger, voir
[l'étape 1](#-1-obtenir-vos-clés-piste) et l'étape 3 (Ranger vos clés) ; les moins sûres sont
sous [Autres façons de ranger les clés](#autres-façons-de-ranger-les-clés-moins-sûres).

Ordre de lecture du serveur : variables d'environnement (cases de l'application), coffre
(service `droit-fr-mcp`), `.env`, dossier de clés (`PISTE_DOSSIER_CLES`). Une valeur vide ou `-` est
ignorée.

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

Rien ne se met à jour tout seul : téléchargez la nouvelle version et refaites la même installation
(ou demandez-le à votre IA), puis redémarrez l'application.

- **Plugin** : écrasez les fichiers sans supprimer le dossier (voir la méthode 2).
- **Méthode 4** (installation par l'IA) : `.venv/Scripts/pip install --upgrade <nouveau fichier.whl>`.
- **Code complet** : `git pull`, puis `Mettre_a_jour_les_dependances.bat` (Windows) ou
  `mettre_a_jour_les_dependances.command` (macOS) : le script essaie les nouvelles bibliothèques à
  part, lance les tests et n'installe que si tout passe (`--verifier` pour seulement regarder).

## ✅ Tests

Les tests ne font aucun appel réseau :

```
python -m unittest discover -s tests
```
