# -*- coding: utf-8 -*-
"""
Lecture des identifiants PISTE.

Ordre de recherche :
1. variables d'environnement PISTE_CLIENT_ID et PISTE_CLIENT_SECRET, données par
   l'application d'IA (une valeur vide, « - » ou « ${...} » non remplacé compte comme absente) ;
2. coffre de mots de passe du système (Gestionnaire d'identification Windows, Trousseau macOS,
   Secret Service sous Linux), service « droit-fr-mcp », par la bibliothèque keyring ;
3. fichier .env, cherché à côté du serveur et dans ses dossiers parents (chargé une seule
   fois, au premier appel) ;
4. dossier de clés indiqué par la variable PISTE_DOSSIER_CLES : un fichier par clé,
   nommé PISTE_CLIENT_ID ou PISTE_CLIENT_SECRET, qui contient seulement la valeur.

Les valeurs ne sont jamais écrites dans un journal ni renvoyées à l'IA.
"""

import os
from typing import Optional, Tuple

from dotenv import load_dotenv


def _lire_dossier_cles(nom: str) -> Optional[str]:
    dossier = os.environ.get("PISTE_DOSSIER_CLES")
    if not dossier:
        return None
    try:
        with open(os.path.join(dossier, nom), encoding="utf-8") as f:
            valeur = "".join(f.read().split())
        return valeur or None
    except OSError:
        return None


SERVICE_COFFRE = "droit-fr-mcp"


def _lire_coffre(nom: str) -> Optional[str]:
    """Clé rangée dans le coffre de mots de passe du système ; None si absente ou coffre indisponible."""
    try:
        import keyring

        valeur = keyring.get_password(SERVICE_COFFRE, nom)
    except Exception:
        return None
    valeur = "".join((valeur or "").split())
    return valeur or None


def _valeur_env(nom: str) -> Optional[str]:
    valeur = "".join((os.environ.get(nom) or "").split())
    if not valeur or valeur == "-" or valeur.startswith("${"):
        return None
    return valeur


_env_charge = False


def _charger_env() -> None:
    """Charge le fichier .env une seule fois (les variables déjà définies priment)."""
    global _env_charge
    if not _env_charge:
        _env_charge = True
        load_dotenv(verbose=False)


def lire(nom: str) -> Optional[str]:
    valeur = _valeur_env(nom) or _lire_coffre(nom)
    if valeur:
        return valeur
    _charger_env()
    return _valeur_env(nom) or _lire_dossier_cles(nom)


def identifiants_production() -> Tuple[Optional[str], Optional[str]]:
    return lire("PISTE_CLIENT_ID"), lire("PISTE_CLIENT_SECRET")


MESSAGE_CLES_ABSENTES = (
    "Les clés PISTE sont introuvables : le serveur ne peut pas interroger Légifrance ni Judilibre. "
    "Expliquer ceci à l'utilisateur, simplement : "
    "(1) créer un compte gratuit sur https://piste.gouv.fr, créer une application, puis l'abonner "
    "aux API Légifrance et Judilibre (accepter les conditions) ; PISTE donne alors un identifiant "
    "client (PISTE_CLIENT_ID) et un secret (PISTE_CLIENT_SECRET) ; "
    "(2) méthode conseillée, la plus sûre : les ranger dans le coffre de mots de passe de "
    "l'ordinateur (chiffré par le système). Si l'IA peut lancer des commandes, elle ouvre pour "
    "l'utilisateur une FENÊTRE SÉPARÉE où il tape lui-même les deux valeurs (masquées pendant la "
    "saisie), puis la ferme. Windows, depuis PowerShell ou l'invite de commandes : "
    "« cmd /c start \"Cles PISTE\" cmd /c \"uvx keyring set droit-fr-mcp PISTE_CLIENT_ID && "
    "uvx keyring set droit-fr-mcp PISTE_CLIENT_SECRET\" » ; macOS : « osascript -e 'tell "
    "application \"Terminal\" to do script \"uvx keyring set droit-fr-mcp PISTE_CLIENT_ID; uvx "
    "keyring set droit-fr-mcp PISTE_CLIENT_SECRET\"' ». uv doit être installé ; si le serveur a été "
    "installé avec pip, remplacer « uvx keyring » par le programme keyring du dossier .venv. "
    "Ne jamais lancer « keyring set » dans le terminal de l'IA (la saisie y serait bloquée ou "
    "visible) ni lire les valeurs (pas de « keyring get ») : l'IA ne voit jamais les clés. "
    "Sans terminal, ou si la fenêtre ne s'ouvre pas, sous Windows, guider l'utilisateur par clics "
    "(l'IA peut ouvrir la fenêtre avec « control /name Microsoft.CredentialManager ») : "
    "Gestionnaire d'identification, Informations d'identification Windows, Ajouter des "
    "informations d'identification génériques, deux fois : adresse « PISTE_CLIENT_ID@droit-fr-mcp », "
    "nom d'utilisateur « PISTE_CLIENT_ID », mot de passe = l'identifiant ; puis adresse "
    "« PISTE_CLIENT_SECRET@droit-fr-mcp », nom d'utilisateur « PISTE_CLIENT_SECRET », "
    "mot de passe = le secret. "
    "Si l'application d'IA a des cases pour ces clés dans les réglages du plugin, elles priment : "
    "les laisser vides (ou y mettre « - ») pour utiliser le coffre. "
    "(3) à défaut seulement, des méthodes où les clés restent en clair (tout programme ayant accès "
    "aux fichiers peut les lire) : un dossier de clés (un fichier PISTE_CLIENT_ID et un fichier "
    "PISTE_CLIENT_SECRET, la valeur seule dedans) indiqué par la variable PISTE_DOSSIER_CLES, ou un "
    "fichier .env (modèle : .env.example) placé dans le dossier qui contient .venv. "
    "Ne jamais écrire les clés dans la configuration MCP de l'application d'IA. "
    "(4) redémarrer le serveur (ou l'application). "
    "Ne jamais demander à l'utilisateur d'écrire ses clés dans la conversation."
)


def message_cles_absentes() -> str:
    """Message d'aide, complété du dossier de clés quand il est déjà réglé (plugin Codex)."""
    dossier = os.environ.get("PISTE_DOSSIER_CLES")
    if not dossier:
        return MESSAGE_CLES_ABSENTES
    return (
        MESSAGE_CLES_ABSENTES
        + " Ici, pour la méthode du dossier, il est déjà réglé : le serveur cherche les fichiers "
        f"PISTE_CLIENT_ID et PISTE_CLIENT_SECRET dans le dossier {os.path.abspath(dossier)} "
        "(le créer s'il n'existe pas)."
    )
