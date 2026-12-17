# -*- coding: utf-8 -*-
"""Tests hors ligne du droit de l'Union européenne (réponses Cellar simulées)."""
import asyncio
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import api_eurlex  # noqa: E402
import outils_ue  # noqa: E402
import test_hors_ligne as base  # noqa: E402
from test_hors_ligne import Faux, FausseReponse, remise_a_zero  # noqa: E402
from fastmcp.exceptions import ToolError  # noqa: E402


def sparql(*lignes):
    return FausseReponse(200, {"results": {"bindings": [
        {k: {"type": "literal", "value": v} for k, v in l.items()} for l in lignes]}})


class TestReferences(unittest.TestCase):
    def test_celex_direct(self):
        self.assertEqual(outils_ue.candidats("celex:32016r0679"), ["32016R0679"])

    def test_reglement_ue(self):
        self.assertEqual(outils_ue.candidats("règlement (UE) 2016/679"), ["32016R0679"])

    def test_reglement_ancien(self):
        self.assertEqual(outils_ue.candidats("règlement (CE) n° 44/2001"), ["32001R0044"])
        self.assertEqual(outils_ue.candidats("règlement (CEE) n° 4064/89"), ["31989R4064"])

    def test_directive(self):
        self.assertEqual(outils_ue.candidats("directive 2019/790"), ["32019L0790"])
        self.assertEqual(outils_ue.candidats("directive 95/46/CE"), ["31995L0046"])

    def test_affaire(self):
        self.assertEqual(outils_ue.candidats("C-311/18"), ["62018CJ0311", "62018CO0311", "62018CC0311"])
        self.assertEqual(outils_ue.candidats("T-5/90")[0], "61990TJ0005")

    def test_inconnue(self):
        with self.assertRaises(ToolError):
            outils_ue.candidats("n'importe quoi")
        with self.assertRaises(ToolError):
            outils_ue.candidats("")

    def test_references_dans_un_texte(self):
        refs = outils_ue.references_ue("Vu le règlement (UE) 2016/679 et l'arrêt C-311/18, ainsi que le règlement (UE) 2016/679.")
        self.assertEqual([r["candidats"][0] for r in refs], ["32016R0679", "62018CJ0311"])


class TestOutils(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import logging
        logging.disable(logging.CRITICAL)
        import droit_fr_mcp
        from fastmcp import Client
        cls.mod, cls.Client = droit_fr_mcp, Client

    def setUp(self):
        remise_a_zero()
        api_eurlex.vider_memoire()

    def appel(self, outil, args, faux):
        async def go():
            async with self.Client(self.mod.mcp) as c:
                return await c.call_tool(outil, args, raise_on_error=False)
        with mock.patch("requests.request", faux):
            return asyncio.run(go())

    def test_texte_ue(self):
        faux = Faux([("sparql", lambda kw: sparql(
            {"titre": "Règlement général sur la protection des données", "date": "2016-04-27",
             "vigueur": "1", "entree": "2016-05-24"},
            {"titre": "Règlement général sur la protection des données", "date": "2016-04-27",
             "vigueur": "1", "entree": "2018-05-25", "fin": "9999-12-31"}))])
        r = self.appel("texte_ue", {"reference": "règlement (UE) 2016/679"}, faux)
        self.assertFalse(r.is_error)
        d = r.data
        self.assertEqual(d["celex"], "32016R0679")
        self.assertTrue(d["en_vigueur"])
        self.assertEqual(d["entree_en_vigueur"], ["2016-05-24", "2018-05-25"])
        self.assertNotIn("fin_de_validite", d)

    def test_texte_introuvable(self):
        r = self.appel("texte_ue", {"reference": "directive 2099/1"}, Faux([("sparql", lambda kw: sparql())]))
        self.assertTrue(r.is_error)

    def test_recherche_par_annee(self):
        vues = []

        def rep(kw):
            vues.append(kw["params"]["query"])
            return sparql({"c": "32025R0001", "t": "Règlement sur la donnée", "d": "2025-01-02", "v": "1"})
        r = self.appel("rechercher_droit_ue", {"mots": "données", "annee_debut": 2025, "annees": 3, "limite": 1},
                       Faux([("sparql", rep)]))
        self.assertFalse(r.is_error)
        self.assertEqual(len(vues), 1)  # limite atteinte dès la première année
        self.assertIn("^32025", vues[0])
        self.assertEqual(len(r.data["resultats"]), 1)

    def test_recherche_vide_parcourt_les_annees(self):
        vues = []

        def rep(kw):
            vues.append(1)
            return sparql()
        r = self.appel("rechercher_droit_ue", {"mots": "zzz", "annee_debut": 2024, "annees": 3}, Faux([("sparql", rep)]))
        self.assertFalse(r.is_error)
        self.assertEqual(len(vues), 3)
        self.assertIn("remarque", r.data)
        self.assertIn("annee_debut=2021", r.data["suite"])

    def test_injection_refusee(self):
        r = self.appel("texte_ue", {"reference": "32016R0679\" } DROP"}, Faux([("sparql", lambda kw: sparql())]))
        self.assertTrue(r.is_error)

    def test_transposition_sans_resultat_est_honnete(self):
        faux = Faux([("sparql", lambda kw: sparql({"titre": "Directive", "date": "2019-04-17", "vigueur": "1"})
                      if "implements" not in kw["params"]["query"] else sparql())])
        r = self.appel("transposition_directive", {"reference": "32019L0790"}, faux)
        self.assertFalse(r.is_error)
        self.assertIn("ne veut pas dire", r.data["remarque"])

    def test_verifier_citations_ue(self):
        faux = Faux([("sparql", lambda kw: sparql({"c": "32016R0679", "v": "1", "t": "RGPD"})),
                     ("/list/code", lambda kw: FausseReponse(200, {"results": []}))])
        r = self.appel("verifier_citations", {"texte": "Voir le règlement (UE) 2016/679 et la directive 2099/1."}, faux)
        self.assertFalse(r.is_error)
        statuts = [x["statut"] for x in r.data["references_ue"]]
        self.assertEqual(statuts[0], "existe, en vigueur")
        self.assertIn("introuvable", statuts[1])


class TestLienFranceEurope(TestOutils):
    CODES_FAUX = {"results": [{"id": "LEGITEXT000006070721", "titre": "Code civil", "etat": "VIGUEUR"},
                              {"id": "LEGITEXT000006069414", "titre": "Code de la propriété intellectuelle", "etat": "VIGUEUR"}]}
    TEXTE_LEGI = {"results": [
        {"titles": [{"title": "Ordonnance n° 2021-580 du 12 mai 2021 portant transposition de la <mark>directive 2019/790</mark>"}],
         "nature": "ORDONNANCE", "etat": "VIGUEUR", "datePublication": "2021-05-13", "nor": "MICB2106674R"},
        {"titles": [{"title": "Loi n° 2020-1674 du 24 décembre 2020 de programmation, directive 2019/790"}],
         "nature": "LOI", "etat": "VIGUEUR", "datePublication": "2020-12-26", "nor": "ESRX2018000L"}]}

    def test_transposition_recoupee_avec_legifrance(self):
        def cellar(kw):
            if "implements" in kw["params"]["query"]:
                return sparql({"c": "72021L0790FRA_1", "titre": "Ordonnance 2021-580", "local": "2021-580",
                               "nor": "MICB2106674R", "pays": api_eurlex.PAYS_URI + "FRA"})
            return sparql({"titre": "Directive", "date": "2019-04-17", "vigueur": "1"})
        faux = Faux([("sparql", cellar), ("/search", lambda kw: FausseReponse(200, self.TEXTE_LEGI))])
        r = self.appel("transposition_directive", {"reference": "32019L0790"}, faux)
        self.assertFalse(r.is_error)
        rec = r.data["recoupement_legifrance"]
        self.assertEqual(len(rec["dans_les_deux_sources"]), 1)
        self.assertEqual(rec["dans_legifrance_seulement"][0]["nor"], "ESRX2018000L")
        self.assertNotIn("<mark>", str(rec))

    def test_recoupement_desactivable(self):
        faux = Faux([("sparql", lambda kw: sparql({"titre": "Directive", "date": "2019-04-17", "vigueur": "1"})
                      if "implements" not in kw["params"]["query"] else sparql())])
        r = self.appel("transposition_directive", {"reference": "32019L0790", "croiser_legifrance": False}, faux)
        self.assertFalse(r.is_error)
        self.assertNotIn("recoupement_legifrance", r.data)

    def test_numero_directive(self):
        self.assertEqual(outils_ue._numero_directive("32019L0790"), "2019/790")
        self.assertEqual(outils_ue._numero_directive("31995L0046"), "95/46")
        self.assertIsNone(outils_ue._numero_directive("32016R0679"))

    def test_citations_article_francais_et_europeen(self):
        art = {"id": "LEGIARTI4", "num": "L137-1", "etat": "VIGUEUR",
               "texte": "Au sens de la directive 2019/790 et de l'article 1240 du code civil.",
               "dateDebut": 0, "dateFin": 32472144000000}
        faux = Faux([("/list/code", lambda kw: FausseReponse(200, self.CODES_FAUX)),
                     ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": art})),
                     ("relatedLinksArticle", lambda kw: FausseReponse(200, {"liens": ["x"]})),
                     ("sparql", lambda kw: sparql({"c": "32019L0790", "v": "1", "t": "Directive droit d'auteur"}))])
        r = self.appel("citations_article", {"code": "Code de la propriété intellectuelle", "numero": "L137-1"}, faux)
        self.assertFalse(r.is_error, r.content)
        cites = r.data["cites_par_l_article"]
        self.assertEqual(cites["references_ue"][0]["statut"], "existe, en vigueur")
        self.assertGreaterEqual(cites["citations_trouvees"], 1)
        self.assertEqual(r.data["liens_legifrance"], {"liens": ["x"]})
        self.assertIn("seulement cités", r.data["portee"])
        self.assertNotIn("transpos", r.data["portee"].replace("transposition,", ""))

    def test_citations_article_sans_citation_est_honnete(self):
        art = {"id": "LEGIARTI5", "num": "1240", "etat": "VIGUEUR", "texte": "Tout fait quelconque",
               "dateDebut": 0, "dateFin": 32472144000000}
        faux = Faux([("/list/code", lambda kw: FausseReponse(200, self.CODES_FAUX)),
                     ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": art})),
                     ("relatedLinksArticle", lambda kw: FausseReponse(404, {"erreur": "boum"}))])
        r = self.appel("citations_article", {"code": "Code civil", "numero": "1240"}, faux)
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(r.data["cites_par_l_article"]["citations_trouvees"], 0)
        self.assertIn("indisponible", r.data["liens_legifrance"])

    def test_citations_article_code_par_defaut_plage_et_ordonnance(self):
        art = {"id": "LEGIARTI6", "num": "L137-1", "etat": "VIGUEUR",
               "texte": "Voir les articles L. 137-2 à L. 137-4 et l'ordonnance n° 2021-580 du 12 mai 2021.",
               "dateDebut": 0, "dateFin": 32472144000000}
        trouve = {"totalResultNumber": 1, "results": [
            {"titles": [{"title": "Ordonnance n° 2021-580 du 12 mai 2021 portant transposition"}],
             "nature": "ORDONNANCE", "etat": "VIGUEUR", "id": "JORFTEXT000043495801"}]}
        faux = Faux([("/list/code", lambda kw: FausseReponse(200, self.CODES_FAUX)),
                     ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": art})),
                     ("relatedLinksArticle", lambda kw: FausseReponse(200, {"liens": []})),
                     ("/search", lambda kw: FausseReponse(200, trouve))])
        r = self.appel("citations_article", {"code": "Code de la propriété intellectuelle", "numero": "L137-1"}, faux)
        self.assertFalse(r.is_error, r.content)
        cites = r.data["cites_par_l_article"]
        numeros = [v["numero"] for v in cites["verifications"]]
        self.assertIn("L137-3", numeros)  # numéro intermédiaire de la plage
        self.assertTrue(all(v["code"] == "Code de la propriété intellectuelle" for v in cites["verifications"]))
        self.assertIn("code_deduit", cites["verifications"][0])
        t = cites["textes_numerotes"][0]
        self.assertEqual(t["numero"], "2021-580")
        self.assertEqual(t["statut"], "existe dans Légifrance")
        self.assertIn("pas l'article", t["portee"])

    def test_textes_numerotes_quota_et_non_retrouve(self):
        art = {"id": "LEGIARTI7", "num": "1", "etat": "VIGUEUR",
               "texte": "La loi n° 2004-575 du 21 juin 2004 et le décret n° 2010-1 du 1er janvier 2010.",
               "dateDebut": 0, "dateFin": 32472144000000}
        faux = Faux([("/list/code", lambda kw: FausseReponse(200, self.CODES_FAUX)),
                     ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": art})),
                     ("relatedLinksArticle", lambda kw: FausseReponse(200, {"liens": []})),
                     ("/search", lambda kw: FausseReponse(200, {"totalResultNumber": 0, "results": []}))])
        r = self.appel("citations_article", {"code": "Code civil", "numero": "1"}, faux)
        self.assertFalse(r.is_error, r.content)
        statuts = [t["statut"] for t in r.data["cites_par_l_article"]["textes_numerotes"]]
        self.assertEqual(statuts, ["non retrouvé dans Légifrance par ce numéro"] * 2)


if __name__ == "__main__":
    unittest.main()
