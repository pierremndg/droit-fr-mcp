"""Liens cliquables : ajoutés partout où un identifiant Légifrance ou Judilibre apparaît."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nettoyage import ajouter_tous_liens  # noqa: E402
from outils_plus import reponse  # noqa: E402
from outils_judilibre import _resume  # noqa: E402


class TestLiens(unittest.TestCase):
    def test_id_article(self):
        x = ajouter_tous_liens({"id": "LEGIARTI000032041571"})
        self.assertIn("/codes/article_lc/LEGIARTI000032041571", x["lien"])

    def test_concordance_par_article_id(self):
        x = ajouter_tous_liens({"lienConcordes": [{"articleId": "LEGIARTI000006438819", "num": "1382"}]})
        self.assertIn("LEGIARTI000006438819", x["lienConcordes"][0]["lien"])

    def test_decision_judilibre(self):
        ident = "66dbec9633cdcc763a3b9a6b"
        x = ajouter_tous_liens({"decision": {"id": ident}})
        self.assertTrue(x["decision"]["lien"].endswith(ident))

    def test_resume_judilibre_a_un_lien(self):
        r = _resume({"id": "66dbec9633cdcc763a3b9a6b", "jurisdiction": "ca"})
        self.assertIn("lien", r)

    def test_reponse_ajoute_les_liens_sauf_brut(self):
        self.assertIn("lien", reponse({"id": "LEGIARTI000032041571"}, False))
        self.assertNotIn("lien", reponse({"id": "LEGIARTI000032041571"}, True))


if __name__ == "__main__":
    unittest.main()
