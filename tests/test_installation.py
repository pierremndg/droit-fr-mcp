# -*- coding: utf-8 -*-
"""Tests d'installation : modules du paquet, version de Python requise, mise à jour des dépendances (hors ligne)."""

import ast
import glob
import os
import sys
import tomllib
import unittest
from unittest import mock
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import test_hors_ligne as base  # noqa: E402


RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _modules_racine():
    return {os.path.splitext(os.path.basename(f))[0]
            for f in glob.glob(os.path.join(RACINE, "*.py"))}


def _contenu_racine(racine):
    return {n for n in os.listdir(racine) if n == "build" or n.endswith(".egg-info")}


class TestPackaging(unittest.TestCase):
    def test_modules_importes_par_le_serveur_dans_py_modules(self):
        with open(os.path.join(RACINE, "pyproject.toml"), "rb") as f:
            declares = set(tomllib.load(f)["tool"]["setuptools"]["py-modules"])
        locaux = _modules_racine()
        vus, a_voir = set(), ["droit_fr_mcp"]
        while a_voir:
            nom = a_voir.pop()
            if nom in vus:
                continue
            vus.add(nom)
            with open(os.path.join(RACINE, nom + ".py"), encoding="utf-8") as f:
                arbre = ast.parse(f.read())
            for n in ast.walk(arbre):
                if isinstance(n, ast.Import):
                    cibles = [a.name.split(".")[0] for a in n.names]
                elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                    cibles = [n.module.split(".")[0]]
                else:
                    continue
                a_voir.extend(c for c in cibles if c in locaux)
        self.assertIn("outils_ue", vus)
        self.assertIn("api_eurlex", vus)
        self.assertEqual(sorted(vus - declares), [])

    def test_python_minimal(self):
        with open(os.path.join(RACINE, "pyproject.toml"), "rb") as f:
            p = tomllib.load(f)
        self.assertEqual(p["project"]["requires-python"], ">=3.11")
        self.assertFalse([c for c in p["project"]["classifiers"] if c.endswith("3.10")])


class TestMiseAJourDependances(unittest.TestCase):
    def test_ecarts_seulement_paquets_vises(self):
        import mettre_a_jour_les_dependances as m
        avant = {"fastmcp": "2.0", "requests": "2.31", "autre-outil": "1.0"}
        apres = {"fastmcp": "2.1", "requests": "2.31"}
        self.assertEqual(m._ecarts(avant, apres), ["fastmcp : 2.0 -> 2.1"])
        self.assertEqual(m._ecarts({"requests": "1"}, {"requests": "1", "neuf": "3"}), ["neuf : absent -> 3"])


class TestInstallationHorsDepot(unittest.TestCase):
    def test_install_depuis_copie_temporaire(self):
        import mettre_a_jour_les_dependances as m
        avant = _contenu_racine(m.RACINE)
        appels = []

        def faux_run(commande, cwd=None, **kw):
            appels.append((list(commande), cwd))
            if commande[-1] == ".":
                # Ce que ferait pip : créer build/ et *.egg-info là où il s'exécute.
                os.makedirs(os.path.join(cwd, "build"), exist_ok=True)
                os.makedirs(os.path.join(cwd, "droit_fr_mcp.egg-info"), exist_ok=True)
                self.assertTrue(os.path.isfile(os.path.join(cwd, "pyproject.toml")))
                self.assertFalse(os.path.exists(os.path.join(cwd, ".venv")))
            return subprocess.CompletedProcess(commande, 0, "", "")

        installeur = lambda *a: ["pip", *a]
        with mock.patch.object(m.subprocess, "run", faux_run):
            r1 = m._installer_le_serveur(installeur)
            r2 = m._installer_le_serveur(installeur, "--no-deps")
        self.assertEqual((r1.returncode, r2.returncode), (0, 0))
        self.assertEqual(appels[1][0], ["pip", "install", "--no-deps", "."])
        dossiers = {c for _, c in appels}
        self.assertNotIn(m.RACINE, dossiers)
        for d in dossiers:
            self.assertFalse(os.path.exists(os.path.dirname(d)), "copie temporaire non supprimée")
        self.assertEqual(_contenu_racine(m.RACINE), avant)

    def test_copie_supprimee_meme_en_cas_d_erreur(self):
        import mettre_a_jour_les_dependances as m
        vus = []

        def faux_run(commande, cwd=None, **kw):
            vus.append(cwd)
            raise RuntimeError("panne")

        with mock.patch.object(m.subprocess, "run", faux_run):
            with self.assertRaises(RuntimeError):
                m._installer_le_serveur(lambda *a: ["pip", *a])
        self.assertFalse(os.path.exists(os.path.dirname(vus[0])))


class TestAnciensAliasSupprimes(unittest.TestCase):
    def test_aucun_alias(self):
        import nettoyage
        import outils_complements
        import outils_judilibre
        import outils_plus
        for ancien in ("_sans_html", "_reponse", "_documents", "_jjmmaaaa"):
            for module in (nettoyage, outils_plus, outils_judilibre, outils_complements):
                self.assertFalse(hasattr(module, ancien))


if __name__ == "__main__":
    unittest.main()
