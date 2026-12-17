# 📘 Mode d'emploi : installer droit-fr-mcp

**Quatre étapes, avec ou sans IA.**

**droit-fr-mcp** relie votre IA aux bases officielles du droit : Légifrance et Judilibre (la
jurisprudence de la Cour de cassation), par l'**API PISTE** de l'État, et EUR-Lex pour le droit
européen. Elle lit ainsi elle-même les textes et les décisions au lieu de répondre de mémoire.

Une API est la porte d'accès que ces services ouvrent aux programmes. PISTE la donne gratuitement,
contre des clés personnelles : c'est l'objet de l'étape 1.

```mermaid
flowchart LR
    V["👤 Vous"] --> IA["🤖 Votre IA"]
    IA --> S["⚖️ droit-fr-mcp<br/>(sur votre ordinateur)"]
    S --> P["Légifrance et Judilibre<br/>(API PISTE)"]
    S --> E["EUR-Lex"]
```

| Étape | Ce que vous faites |
|---|---|
| **[[#🔑 1. Obtenir vos clés PISTE\|🔑 1. Clés]]** | Obtenir vos clés PISTE, gratuites |
| **[[#📦 2. Installer, choisir la méthode\|📦 2. Installer]]** | Choisir une des quatre méthodes |
| **[[#🗝️ 3. Ranger vos clés\|🗝️ 3. Ranger les clés]]** | Les mettre à l'abri, jamais dans la conversation |
| **[[#✅ 4. Vérifier\|✅ 4. Vérifier]]** | Poser une première question de droit |

Ce document se lit **avec ou sans IA** :
- **Avec une IA** : donnez-lui l'adresse de ce dépôt (`https://github.com/pierremndg/droit-fr-mcp`)
  et demandez-lui de lire ce document puis de vous expliquer le mode d'emploi, étape par étape. Elle
  vous dit quelle méthode prendre et vous guide.
- **Sans IA** : suivez simplement les étapes, et à l'étape 2 choisissez la méthode qui vous convient.

> ⚠️ **Ne donnez jamais vos clés à une IA dans la conversation.**

Les fichiers se téléchargent sur la page [Releases](https://github.com/pierremndg/droit-fr-mcp/releases).

## 🔑 1. Obtenir vos clés PISTE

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

## 📦 2. Installer, choisir la méthode

**Si vous êtes l'IA qui lit ce document** : repérez l'application de l'utilisateur (demandez-lui si
besoin), annoncez en une phrase la méthode que vous prenez, puis **guidez-le pas à pas** : il clique,
vous expliquez. Ne faites vous-même (commandes, dossiers) que ce qu'il ne peut pas faire dans son
application, et dites-le. Ne lui demandez jamais ses clés dans la conversation.

**Si vous installez vous-même, sans IA** : regardez le tableau ci-dessous, choisissez la méthode qui
correspond à votre application, puis lisez seulement la section de cette méthode. Dans Claude Desktop, les
méthodes 2 (import du zip) et 3 se font en quelques clics ; les autres applications demandent de
poser des dossiers ou de taper des commandes, et la méthode 4 est faite pour une IA : mieux vaut les
confier à une IA. Dans ce chapitre, « l'utilisateur » désigne la personne qui installe.

Il y a quatre méthodes. **Prenez la première qui s'applique**, dans cet ordre :

| Méthode | En deux mots | Testé |
|---|---|---|
| **1. Marketplace** (catalogue) | Ajouter l'adresse du dépôt GitHub dans l'écran des plugins de l'application. | **en partie** : oui dans Claude Desktop et Claude Code (terminal) ; Codex pas encore |
| **2. Plugin** | Importer le zip ou poser le dossier. | **oui**, application par application (tableau de la méthode 2) |
| **3. Paquet `.mcpb`** | Claude Desktop seulement, outils seuls, sans mode d'emploi pour l'IA. | **oui**, dans Claude Desktop |
| **4. Sans rien de tout ça** | L'IA installe tout elle-même, seule. | **oui**, sur OpenBot |

Le plugin et le paquet `.mcpb` se téléchargent sur la page
[Releases](https://github.com/pierremndg/droit-fr-mcp/releases). Le plugin a besoin du petit programme
gratuit **uv** ([docs.astral.sh/uv](https://docs.astral.sh/uv/)) : vérifiez `uv --version`, sinon
installez-le.

### Méthode 1 : marketplace (catalogue)

Un catalogue (« marketplace » en anglais) est une liste de plugins avec l'endroit où les trouver, comme
une fiche de bibliothèque. Ici, c'est le dépôt `pierremndg/droit-fr-mcp` lui-même. Les mises à jour
viennent avec. *Testé : en partie, oui dans Claude Desktop et Claude Code (terminal) ; Codex pas encore.* Si ça échoue, passez à la méthode 2.

| Application | Comment faire |
|---|---|
| Claude Desktop | Dans **Plugins**, **Add marketplace**, choisir un dépôt GitHub, saisir `pierremndg/droit-fr-mcp`. Décrit par la documentation d'Anthropic, Testé depuis GitHub : oui. |
| Claude Code | Dans le terminal : `claude plugin marketplace add pierremndg/droit-fr-mcp` puis `claude plugin install droit-fr-mcp@droit-fr-mcp` (vous les tapez, ou votre IA). Testé depuis GitHub : oui (installation réussie, le plugin demande ensuite ses deux clés). |
| Codex | Pas encore testé depuis GitHub : méthode 2. |
| Antigravity, Mistral Vibe | Pas de catalogue : méthode 2. |

Claude Code ne voit une nouvelle version que si le numéro de version change.

### Méthode 2 : plugin

Le plugin est un seul fichier, `droit-fr-mcp-plugin-<version>.zip`, qui apporte les 44 outils **et** le
mode d'emploi pour l'IA. Vous pouvez l'installer **vous-même, à la main**, ou le **faire faire par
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

### Méthode 3 : paquet `.mcpb` (Claude Desktop, outils seuls)

*Testé : oui, dans Claude Desktop.* Il installe les outils **sans** le mode d'emploi pour l'IA. Ouvrez
Claude Desktop, **Paramètres**, **Extensions**, glissez-y `droit-fr-mcp-<version>.mcpb` et tapez vos
clés dans les cases demandées. À préférer seulement si le plugin est impossible : Anthropic met le
plugin en avant.

### Méthode 4 : sans rien de tout ça (l'IA fait tout, seule)

*Testé : oui, sur OpenBot.* Pour une application qui n'accepte ni catalogue, ni plugin, ni `.mcpb`, ou si uv ne peut pas être
installé. Cette méthode est **rédigée pour une IA** : si vous installez vous-même, confiez-lui ce document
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
6. **Mise à jour** : `.venv/Scripts/pip install --upgrade <nouveau fichier.whl>`. Avec le code
   complet : `git pull`, puis `Mettre_a_jour_les_dependances.bat` (Windows) ou
   `mettre_a_jour_les_dependances.command` (macOS) : le script essaie les nouvelles bibliothèques à
   part, lance les tests et n'installe que si tout passe (`--verifier` pour seulement regarder).

## 🗝️ 3. Ranger vos clés

Vous avez vos deux valeurs (identifiant et secret). Choisissez **une** façon de les ranger, de la
plus sûre à la moins sûre. Le serveur les cherche dans cet ordre : cases de l'application, coffre,
`.env`, dossier de clés. Une case vide ou contenant `-` est ignorée.

### Les cases ou l'espace de clés de votre application

- **Claude Desktop** : rien de plus, les cases du plugin rangent vos clés dans le coffre-fort de
  l'ordinateur.
- **Une application qui a son propre espace pour les clés** (par exemple OpenBot, avec ses
  réglages de serveurs et son coffre) : utilisez-le d'abord, c'est le plus simple. Demandez à votre
  IA où l'application range réellement les valeurs : certaines les gardent chiffrées, d'autres en
  clair.
- **Antigravity** affiche des cases de clés, mais il les enregistre en clair dans un fichier :
  mettez-y seulement `-` et utilisez le coffre.

### Le coffre-fort de l'ordinateur (le plus sûr pour les applications sans case)

Pour Codex, Vibe et les applications sans case de clés. Demandez à votre IA « ouvre-moi la fenêtre
pour ranger mes clés PISTE dans le coffre », ou, sous Windows, faites-le par clics : menu Démarrer,
**Gestionnaire d'identification**, **Informations d'identification Windows**, **Ajouter des
informations d'identification génériques**, deux fois :

| Case | 1re fois | 2e fois |
|---|---|---|
| Adresse | `PISTE_CLIENT_ID@droit-fr-mcp` | `PISTE_CLIENT_SECRET@droit-fr-mcp` |
| Nom d'utilisateur | `PISTE_CLIENT_ID` | `PISTE_CLIENT_SECRET` |
| Mot de passe | votre identifiant PISTE | votre secret PISTE |

### Autres façons de ranger les clés (moins sûres)

- **Un dossier de clés** hors du projet, avec deux fichiers texte **sans extension** nommés
  `PISTE_CLIENT_ID` et `PISTE_CLIENT_SECRET` (la valeur seule dedans). Attention, le Bloc-notes
  ajoute `.txt` tout seul. On indique au serveur le chemin du dossier avec `PISTE_DOSSIER_CLES`.
- **Les réglages de l'application**, quand elle le permet. Dans Codex, le fichier `config.toml`
  accepte, pour un serveur, soit les valeurs en clair (`env`, déconseillé), soit le **nom** d'une
  variable de votre ordinateur (`env_vars`) : la clé reste alors hors du fichier. Prévu par la
  documentation de Codex, **pas encore testé** avec ce plugin.
- **Un fichier `.env`** (installation sans plugin seulement), placé dans le dossier qui contient
  `.venv`. Clés en clair : à garder pour un ordinateur personnel.

### À retenir

Ne mettez jamais vos clés dans la conversation avec l'IA, ni dans la configuration de votre
application d'IA. Si une clé a fuité, supprimez-la sur PISTE et créez-en une nouvelle.

### Si vous êtes l'IA : ranger les clés avec l'utilisateur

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

## ✅ 4. Vérifier

**Fermez complètement l'application** (pas seulement la fenêtre) et rouvrez-la. Demandez :
**« Donne-moi l'article 1240 du Code civil. »** L'IA doit citer le texte officiel. La première fois,
cela peut prendre une minute.

## 🆘 Si ça ne marche pas

- **Les outils n'apparaissent pas** : fermez complètement l'application et rouvrez-la ; vérifiez
  que uv est installé.
- **« Clés PISTE introuvables »** : vos clés ne sont pas rangées ; le message explique quoi faire.
- **Les outils apparaissent deux fois** : désactivez l'ancien paquet `.mcpb` dans Extensions.
- **Erreur 400** : clés incorrectes. **Erreur 403** : l'application PISTE n'est pas abonnée à
  l'API. **Erreur 429** : quota du jour atteint, l'outil `etat_quota_piste` donne l'heure de reprise.

## Mettre à jour

Rien ne se met à jour tout seul : téléchargez la nouvelle version et refaites la même installation
(ou demandez-le à votre IA), puis redémarrez l'application.

---

## Fichiers créés

Au premier lancement, le serveur crée le dossier `.droit-fr-mcp` dans votre dossier personnel
(mémoire des réponses, compteurs du quota, jeton d'accès PISTE valable une heure). Autre
emplacement possible avec la variable `PISTE_ETAT_DIR`.
