# -*- coding: utf-8 -*-
"""
Mise à jour prudente des dépendances (FastMCP, requests, python-dotenv…).
Le code du serveur n'est pas touché.

Le plus simple : double-cliquer sur « Mettre_a_jour_les_dependances.bat » (Windows) ou
« mettre_a_jour_les_dependances.command » (macOS). Sinon, avec le Python de l'installation :
    python mettre_a_jour_les_dependances.py             # met à jour si les tests passent
    python mettre_a_jour_les_dependances.py --verifier  # dit seulement s'il y a du nouveau

1. Installe les dernières versions permises par pyproject.toml (jamais de
   nouvelle version majeure) dans un environnement d'essai, puis lance les tests.
2. Seulement si tout passe : sauvegarde les versions actuelles, met à jour cette
   installation, relance les tests ; en cas d'échec, remet les anciennes versions.

Utilise pip, ou uv s'il n'y a pas de pip dans l'installation.
Code de sortie : 0 (à jour ou mis à jour), 1 (échec, rien de cassé), 2 (à réparer).
"""

import functools
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime

RACINE = os.path.dirname(os.path.abspath(__file__))
NOM_PAQUET = "droit-fr-mcp"
# Le serveur lui-même et les outils d'installation ne sont pas des dépendances.
IGNORES = {NOM_PAQUET, "pip", "setuptools", "wheel"}
SAUVEGARDES_GARDEES = 5


def _executer(commande, cwd=RACINE, **kw):
    return subprocess.run(commande, cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


def _installer_le_serveur(installer, *options):
    """Installe le serveur depuis une copie temporaire du dépôt : pip y crée build/
    et *.egg-info, jamais dans le dépôt lui-même."""
    copie = tempfile.mkdtemp(prefix="maj_droit_fr_src_")
    try:
        source = os.path.join(copie, "src")
        shutil.copytree(RACINE, source, ignore=shutil.ignore_patterns(
            ".venv*", "venv", ".git", "build", "*.egg-info", "__pycache__", ".env", ".droit-fr-mcp", "Légifrance.json"))
        return _executer(installer("install", *options, "."), cwd=source)
    finally:
        shutil.rmtree(copie, ignore_errors=True)


@functools.lru_cache(maxsize=None)
def _installeur(python):
    """Commande d'installation pour cet environnement : pip, sinon uv."""
    if _executer([python, "-m", "pip", "--version"]).returncode == 0:
        return lambda *args: [python, "-m", "pip", *args]
    uv = shutil.which("uv")
    if uv:
        return lambda *args: [uv, "pip", *args, "--python", python]
    if _executer([python, "-m", "ensurepip", "--upgrade"]).returncode == 0:
        return lambda *args: [python, "-m", "pip", *args]
    sys.exit("Ni pip ni uv : installer l'un des deux (https://pip.pypa.io).")


def _versions(python):
    """Paquets installés, sans le serveur lui-même : {nom: version}."""
    sortie = _executer(_installeur(python)("freeze")).stdout
    versions = {}
    for ligne in sortie.splitlines():
        if "==" in ligne:
            nom, version = ligne.split("==", 1)
            nom = nom.strip().lower().replace("_", "-")
            if nom not in IGNORES:
                versions[nom] = version.strip()
    return versions


def _tests(python):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=RACINE)
    r = _executer([python, "-m", "unittest", "discover", "-s", "tests"], env=env)
    bilan = (r.stdout + r.stderr).strip().splitlines()
    print("   " + " / ".join(bilan[-3:]))
    return r.returncode == 0


def _python_du_venv(dossier):
    sous = "Scripts" if os.name == "nt" else "bin"
    return os.path.join(dossier, sous, "python.exe" if os.name == "nt" else "python")


def _dossier_sauvegardes():
    # Même règle que piste_http._dossier_etat, copiée ici volontairement : ce script
    # doit rester utilisable sans importer le serveur (dépendances peut-être cassées).
    etat = os.environ.get("PISTE_ETAT_DIR") or os.path.join(os.path.expanduser("~"), ".droit-fr-mcp")
    dossier = os.path.join(etat, "sauvegardes")
    os.makedirs(dossier, exist_ok=True)
    return dossier


def _ecarts(avant, apres):
    # Seuls les paquets présents dans la cible (ceux que le projet demande) comptent.
    noms = sorted(apres)
    return [f"{n} : {avant.get(n, 'absent')} -> {apres.get(n, 'absent')}" for n in noms if avant.get(n) != apres.get(n)]


def main():
    # Consoles Windows anciennes : jamais de plantage sur un accent.
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(errors="replace")
    verifier_seulement = "--verifier" in sys.argv[1:]
    python = sys.executable
    installer = _installeur(python)

    print("1. Essai des dernières versions dans un environnement à part…")
    temporaire = tempfile.mkdtemp(prefix="maj_droit_fr_")
    try:
        venv = os.path.join(temporaire, "venv")
        if _executer([python, "-m", "venv", venv]).returncode != 0:
            uv = shutil.which("uv")
            if not uv or _executer([uv, "venv", venv, "--python", python]).returncode != 0:
                sys.exit("Impossible de créer l'environnement d'essai.")
        essai = _python_du_venv(venv)
        r = _installer_le_serveur(_installeur(essai))
        if r.returncode != 0:
            print(r.stderr[-2000:])
            print("Installation d'essai impossible : rien n'a été modifié.")
            return 1
        avant, cible = _versions(python), _versions(essai)
        ecarts = _ecarts(avant, cible)
        if not ecarts:
            print("Déjà à jour.")
            return 0
        print("   Changements possibles :\n   - " + "\n   - ".join(ecarts))
        if verifier_seulement:
            return 0
        print("2. Tests avec les nouvelles versions :")
        if not _tests(essai):
            print("Les tests échouent avec les nouvelles versions : rien n'a été modifié.")
            return 1
    finally:
        shutil.rmtree(temporaire, ignore_errors=True)

    dossier = _dossier_sauvegardes()
    sauvegarde = os.path.join(dossier, f"versions-{datetime.now():%Y-%m-%d_%H%M%S}.txt")
    with open(sauvegarde, "w", encoding="utf-8") as f:
        f.write("".join(f"{n}=={v}\n" for n, v in sorted(avant.items())))
    print(f"3. Versions actuelles sauvegardées : {sauvegarde}")

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write("".join(f"{n}=={v}\n" for n, v in sorted(cible.items())))
        fichier_cible = f.name
    try:
        print("4. Mise à jour de cette installation…")
        r = _executer(installer("install", "-r", fichier_cible))
        if r.returncode == 0 and _installer_le_serveur(installer, "--no-deps").returncode == 0 \
                and _tests(python):
            for vieux in sorted(os.listdir(dossier))[:-SAUVEGARDES_GARDEES]:
                os.remove(os.path.join(dossier, vieux))
            print("Mise à jour faite. Redémarrer le client d'IA pour l'utiliser.")
            return 0
    finally:
        os.remove(fichier_cible)

    print("Échec (fichier verrouillé par un serveur ouvert ?). Retour aux anciennes versions…")
    if _executer(installer("install", "-r", sauvegarde)).returncode == 0 and _tests(python):
        print("Anciennes versions remises. Fermer le client d'IA puis relancer ce script.")
        return 1
    print(f"Retour impossible. À faire à la main : pip install -r \"{sauvegarde}\"")
    return 2


if __name__ == "__main__":
    sys.exit(main())
