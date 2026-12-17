# -*- coding: utf-8 -*-
"""Tests des dates, des bornes, du nettoyage des textes et du masquage des secrets (hors ligne)."""

import asyncio
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import outils_recherche  # noqa: E402
import test_hors_ligne as base  # noqa: E402
from test_hors_ligne import Faux, FausseReponse, remise_a_zero, piste_http  # noqa: E402
from api_judilibre import JudilibreAPI  # noqa: E402
from api_legifrance import LegifranceAPI  # noqa: E402
import api_eurlex  # noqa: E402
import identifiants  # noqa: E402
import nettoyage  # noqa: E402
import outils_avances  # noqa: E402


class BaseQuota(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import logging
        logging.disable(logging.CRITICAL)
        import droit_fr_mcp
        from fastmcp import Client
        cls.mod, cls.Client = droit_fr_mcp, Client

    def setUp(self):
        remise_a_zero()

    def appeler(self, routes, outil, args):
        faux = Faux(routes)

        async def go():
            async with self.Client(self.mod.mcp) as c:
                return await c.call_tool(outil, args, raise_on_error=False)

        with mock.patch.object(piste_http.requests, "request", faux):
            r = asyncio.run(go())
        return r, faux


def _texte_quota(r):
    return " ".join(getattr(x, "text", "") or "" for x in r.content)


class BaseDivers(unittest.TestCase):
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

    def appeler(self, routes, outil, args):
        faux = Faux(routes)

        async def go():
            async with self.Client(self.mod.mcp) as c:
                return await c.call_tool(outil, args, raise_on_error=False)

        with mock.patch.object(piste_http.requests, "request", faux):
            r = asyncio.run(go())
        return r, faux


def _texte_divers(r):
    return " ".join(getattr(x, "text", "") or "" for x in r.content)


class TestIdentifiantsDates(BaseQuota):
    def test_identifiant_date_converti_en_date_de_version(self):
        r, faux = self.appeler([
            ("/consult/legiPart", lambda kw: FausseReponse(200, {"id": "LEGITEXT000006069565", "title": "T"})),
        ], "consulter_legifrance", {"id": "LEGITEXT000006069565_31-12-2006"})
        self.assertFalse(r.is_error, _texte_quota(r))
        self.assertFalse(any("AncienId" in u for u in faux.urls()), faux.urls())
        envoye = [kw for _, u, kw in faux.appels if "legiPart" in u][0]["json"]
        self.assertEqual(envoye["textId"] if "textId" in envoye else envoye.get("id"), "LEGITEXT000006069565")
        self.assertEqual(envoye["date"], "2006-12-31")

    def test_date_explicite_prioritaire(self):
        r, faux = self.appeler([
            ("/consult/legiPart", lambda kw: FausseReponse(200, {"id": "X", "title": "T"})),
        ], "consulter_legifrance", {"id": "LEGITEXT000006069565_31-12-2006", "date": "2010-05-01"})
        envoye = [kw for _, u, kw in faux.appels if "legiPart" in u][0]["json"]
        self.assertEqual(envoye["date"], "2010-05-01")

    def test_regex(self):
        from outils_consultation import IDENTIFIANT_ORDINAIRE as R
        self.assertTrue(R.match("LEGITEXT000006069565_31-12-2006"))
        self.assertTrue(R.match("LEGITEXT000006069565"))
        self.assertFalse(R.match("LEGITEXT000006069565_2006"))


class TestPlanSansAvertissement(BaseQuota):
    def test_plan_sans_avertissement(self):
        with mock.patch.object(outils_recherche, "consulter_reference", return_value={"plan": [1]}):
            r, _ = self.appeler([], "consulter_legifrance", {"id": "LEGITEXT000006069565"})
        self.assertFalse(r.is_error, _texte_quota(r))
        self.assertIn("avertissement", r.data)


class TestValidationsDates(BaseQuota):
    def test_dates_judilibre_refusees_avant_envoi(self):
        for champ in ("date_debut", "date_fin"):
            r, faux = self.appeler([("judilibre", lambda kw: FausseReponse(200, {"total": 0}))],
                                   "rechercher_jurisprudence_judilibre",
                                   {"recherche": "bail", champ: "2024-13-45"})
            self.assertTrue(r.is_error)
            self.assertIn(champ, _texte_quota(r))
            self.assertEqual(faux.urls(), [])

    def test_fond_valide_avant_la_date(self):
        r, faux = self.appeler([("legifrance", lambda kw: FausseReponse(200, {}))],
                                "rechercher_legifrance",
                                {"recherche": "bail", "fond": "BIDON", "date_debut": "2024-01-01"})
        self.assertTrue(r.is_error)
        self.assertIn("Fond invalide", _texte_quota(r))
        self.assertNotIn("ignorés", _texte_quota(r))
        self.assertEqual(faux.urls(), [])

    def test_date_iso_legifrance(self):
        from options_legifrance import _date_iso
        self.assertEqual(_date_iso("2024-02-29", "x"), "2024-02-29")
        for mauvaise in ("2024-13-45", "2023-02-29", "2024/01/01", "24-01-2024"):
            with self.assertRaises(ValueError, msg=mauvaise):
                _date_iso(mauvaise, "x")

    def test_tailles_de_page_minimum_et_plafond(self):
        faux = Faux([("legifrance", lambda kw: FausseReponse(200, {"results": []})),
                     ("judilibre", lambda kw: FausseReponse(200, {"total": 0}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            for taille, attendu in ((0, 1), (-5, 1), (500, 50), (20, 20)):
                LegifranceAPI().rechercher(query=f"q{taille}", page_size=taille, clean=False)
                JudilibreAPI().rechercher(query=f"q{taille}", page_size=taille, clean=False)
        legi = [kw["json"]["recherche"]["pageSize"] for _, u, kw in faux.appels if "legifrance" in u and "oauth" not in u]
        judi = [kw["params"]["page_size"] for _, u, kw in faux.appels if "judilibre" in u and "oauth" not in u]
        self.assertEqual(legi, [1, 1, 50, 20])
        self.assertEqual(judi, [1, 1, 50, 20])


class TestNettoyage(unittest.TestCase):
    def test_31_false_garde_pour_la_liste_blanche_seulement(self):
        r = nettoyage.nettoyer({"abroge": False, "autre": False, "vide": None, "x": "y"}, {"abroge", "x"})
        self.assertEqual(r, {"abroge": False, "x": "y"})

    def test_32_morceau_texte_vide(self):
        r = nettoyage.morceau("", 5)
        self.assertEqual((r["debut"], r["fin"], r["suite"]), (0, 0, None))
        self.assertLessEqual(r["debut"], r["fin"])
        with self.assertRaises(ValueError):
            nettoyage.morceau("abc", 10)


class TestValidationsDivers(BaseDivers):
    def _erreur(self, outil, args, morceau):
        r, faux = self.appeler([], outil, args)
        self.assertTrue(r.is_error)
        self.assertIn(morceau, _texte_divers(r))
        self.assertEqual(faux.urls(), [])  # aucun appel envoyé

    def test_38_tables_annuelles(self):
        self._erreur("tables_annuelles", {"annee_fin": 2010, "annee_debut": 2015}, "annee_debut")

    def test_38_annee_debut_zero_n_est_pas_absente(self):
        faux = [("getTables", lambda kw: FausseReponse(200, {"x": 1})),
                ("yearsWithoutTable", lambda kw: FausseReponse(200, {}))]
        r, f = self.appeler(faux, "tables_annuelles", {"annee_fin": 2016, "annee_debut": 0, "brut": True})
        self.assertFalse(r.is_error, r.content)
        corps = [kw["json"] for _, u, kw in f.appels if "getTables" in u][0]
        self.assertEqual(corps["startYear"], 0)

    def test_39_idcc_non_numerique(self):
        self._erreur("bulletins_conventions_collectives", {"idcc": "abc"}, "idcc")

    def test_39_idcc_numerique(self):
        faux = [("boccsAndTexts", lambda kw: FausseReponse(200, {"results": []}))]
        r, f = self.appeler(faux, "bulletins_conventions_collectives", {"idcc": "IDCC 1486", "brut": True})
        self.assertFalse(r.is_error, r.content)
        self.assertEqual([kw["json"]["idcc"] for _, u, kw in f.appels if "boccs" in u], ["1486"])

    def test_40_action_judilibre(self):
        self._erreur("historique_publications_judilibre", {"depuis": "2024-01-01", "action": "supprime"},
                     "created, updated ou deleted")

    def test_41_questions_ecrites_et_debats(self):
        self._erreur("lister_questions_ecrites", {"du": "2024-05-01", "au": "2024-04-01"}, "antérieur")
        self._erreur("lister_debats_parlementaires", {"du": "2024-05-01", "au": "2024-04-01"}, "antérieur")

    def test_42_element_id_de_chronologie(self):
        self._erreur("chronologie_texte", {"texte_id": "LEGITEXT000006070721", "element_id": "a b/c"},
                     "element_id")


class TestDivers(unittest.TestCase):
    def test_43_masquage_epargne_urls_et_eli(self):
        eli = "https://www.legifrance.gouv.fr/eli/loi/2024/12/31/ECOX2400000L/jo/texte"
        long_eli = "/eli/loi/2016/2/10/JUSC1522311R/jo/article_1_" + "a" * 40
        self.assertEqual(outils_avances.masquer_secrets(f"voir {eli} ici"), f"voir {eli} ici")
        self.assertEqual(outils_avances.masquer_secrets(long_eli), long_eli)

    def test_43_masquage_garde_jeton_a_points_et_base64(self):
        jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijklmnopqrstuvwxyz0123"
        b64 = "QWxhZGRpbjpvcGVuIHNlc2FtZQ/QWxhZGRpbjpvcGVuIHNlc2FtZQ=="
        self.assertEqual(outils_avances.masquer_secrets(jwt), "[masqué]")
        self.assertEqual(outils_avances.masquer_secrets(b64), "[masqué]")

    def test_43_masquage_garde_les_vrais_secrets(self):
        secret = "Ab3" * 15
        self.assertEqual(outils_avances.masquer_secrets(f"la clé {secret}."), "la clé [masqué].")
        self.assertIn("[masqué]", outils_avances.masquer_secrets("password: hunter2"))

    def test_46_ponctuation_du_message_de_cles(self):
        self.assertNotIn("; Si", identifiants.MESSAGE_CLES_ABSENTES)
        self.assertIn("méthode conseillée, la plus sûre", identifiants.MESSAGE_CLES_ABSENTES)
        self.assertNotIn("variables d'environnement de la configuration", identifiants.MESSAGE_CLES_ABSENTES)

    def test_46b_message_de_cles_indique_le_dossier_regle(self):
        from unittest import mock
        with mock.patch.dict(os.environ, {"PISTE_DOSSIER_CLES": os.path.join("donnees", "cles")}):
            msg = identifiants.message_cles_absentes()
        self.assertIn(os.path.abspath(os.path.join("donnees", "cles")), msg)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PISTE_DOSSIER_CLES", None)
            self.assertEqual(identifiants.message_cles_absentes(), identifiants.MESSAGE_CLES_ABSENTES)

    def test_47_docstring_version_texte_a_date(self):
        import outils_complements
        with open(outils_complements.__file__, encoding="utf-8") as f:
            src = f.read()
        self.assertIn("article_de_code(..., date)", src)
        self.assertNotIn("article_de_code(..., date_version)", src)


class TestUtilitairesCommuns(unittest.TestCase):
    """Fonctions mises en commun et anciens noms conservés."""

    def test_normaliser_deux_comportements(self):
        from outils_communs import normaliser
        self.assertEqual(normaliser("  L’Été d'Éric "), "l'ete d'eric")
        self.assertEqual(normaliser("  L’Été d'Éric ", apostrophe=" "), "l ete d eric")
        self.assertEqual(base.LegifranceAPI._normaliser("Code de l'entrée"), "code de l entree")

    def test_normaliser_numero_partage(self):
        from outils_communs import normaliser_numero
        self.assertEqual(normaliser_numero("L. 1234-1"), "L1234-1")
        self.assertEqual(base.LegifranceAPI.normaliser_numero("r.*12"), "R12")
        self.assertEqual(normaliser_numero("1240"), "1240")

    def test_html_avec_et_sans_structure(self):
        from nettoyage import sans_html
        t = "<p>Un &amp; deux</p><p>trois</p>"
        self.assertEqual(sans_html(t), "Un & deux\ntrois")
        self.assertEqual(sans_html(t, structure=False), "Un &amp; deux trois")
        self.assertEqual(sans_html(None, structure=False), "")

    def test_vrais_noms_importables(self):
        import nettoyage
        import outils_complements
        import outils_judilibre
        import outils_plus
        self.assertTrue(callable(nettoyage.sans_html))
        self.assertTrue(callable(outils_plus.reponse))
        self.assertTrue(callable(outils_judilibre.documents))
        self.assertEqual(outils_complements.date_fr("2026-01-31"), "31/01/2026")
        for ancien in ("_sans_html", "_reponse", "_documents", "_jjmmaaaa"):
            for module in (nettoyage, outils_plus, outils_judilibre, outils_complements):
                self.assertFalse(hasattr(module, ancien), (module.__name__, ancien))

    def test_taille_max_unique(self):
        import droit_fr_mcp
        import outils_plus
        self.assertIs(droit_fr_mcp.TAILLE_MAX, outils_plus.TAILLE_MAX)

    def test_fonds_a_filtre_de_date(self):
        import api_legifrance
        self.assertEqual(list(api_legifrance.FACETTE_DATE), [
            "JORF", "LODA_DATE", "LODA_ETAT", "JURI", "CETAT", "JUFI", "CONSTIT", "KALI", "CIRC", "ACCO"])


if __name__ == "__main__":
    unittest.main()
