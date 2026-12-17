# -*- coding: utf-8 -*-
"""Tests du jeton PISTE, du quota (429), du blocage et du cache des réponses (hors ligne)."""

import glob
import json
import os
import sys
import unittest
from datetime import datetime
from unittest import mock
import asyncio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import test_hors_ligne as base  # noqa: E402
from test_hors_ligne import Faux, FausseReponse, remise_a_zero, piste_http  # noqa: E402
from api_judilibre import JudilibreAPI  # noqa: E402
from api_legifrance import LegifranceAPI  # noqa: E402
import api_eurlex  # noqa: E402
import identifiants  # noqa: E402
import outils_avances  # noqa: E402


def _fichiers_jeton():
    return glob.glob(os.path.join(os.environ["PISTE_ETAT_DIR"], "jeton_*.json"))


def _faux_jeton(expires_in):
    """requests.request factice : jeton avec un expires_in donné, puis réponse vide."""
    def faux(methode, url, **kw):
        if "oauth" in url:
            corps = {"access_token": "jeton-a"}
            if expires_in is not None:
                corps["expires_in"] = expires_in
            return FausseReponse(200, corps)
        return FausseReponse(200, {"ok": 1})
    return faux


CODES = {"results": [{"id": "LEGITEXT000006070721", "titre": "Code civil", "etat": "VIGUEUR"},
                     {"id": "LEGITEXT000006072050", "titre": "Code du travail", "etat": "VIGUEUR"}]}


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


class Reponse204(FausseReponse):
    def __init__(self):
        super().__init__(204, {})
        self.text = ""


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


class TestJetonRobuste(unittest.TestCase):
    def setUp(self):
        remise_a_zero()

    def tearDown(self):
        remise_a_zero()

    def _delai(self, expires_in):
        with mock.patch.object(piste_http.requests, "request", _faux_jeton(expires_in)):
            api = JudilibreAPI()
            api.obtenir_jeton()
        return (api.token_expires_at - datetime.now()).total_seconds()

    def test_expires_in_chaine_invalide(self):
        self.assertAlmostEqual(self._delai("abc"), 3540, delta=5)
        remise_a_zero()
        self.assertAlmostEqual(self._delai(None), 3540, delta=5)

    def test_expires_in_chaine_numerique(self):
        self.assertAlmostEqual(self._delai("600"), 540, delta=5)

    def test_expires_in_court(self):
        self.assertAlmostEqual(self._delai(10), 30, delta=5)

    def test_aucun_tmp_laisse(self):
        self._delai(3600)
        self.assertEqual(glob.glob(os.path.join(os.environ["PISTE_ETAT_DIR"], "*.tmp")), [])
        self.assertEqual(len(_fichiers_jeton()), 1)

    def test_lecture_disque_valeurs_absurdes(self):
        api = JudilibreAPI()
        chemin = api._fichier_jeton()
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        for expire in ("1e999", 1e30, "nan", "inf", -1e30):
            with open(chemin, "w", encoding="utf-8") as f:
                f.write('{"jeton": "x", "expire": %s}' % (
                    expire if not isinstance(expire, str) or expire in ("1e999",)
                    else '"%s"' % expire))
            self.assertFalse(api._lire_jeton_disque(), expire)
            self.assertIsNone(api.access_token)

    def test_401_ne_supprime_pas_le_jeton_neuf_d_un_autre_processus(self):
        api = JudilibreAPI()
        with mock.patch.object(piste_http.requests, "request", _faux_jeton(3600)):
            api.obtenir_jeton()
        chemin = api._fichier_jeton()
        # Un autre processus a écrit un jeton neuf entre-temps
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump({"jeton": "jeton-neuf", "expire": datetime.now().timestamp() + 3000}, f)
        api._oublier_jeton()
        self.assertIsNone(api.access_token)
        self.assertTrue(os.path.exists(chemin))
        with open(chemin, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["jeton"], "jeton-neuf")

    def test_401_supprime_le_jeton_rejete(self):
        api = JudilibreAPI()
        with mock.patch.object(piste_http.requests, "request", _faux_jeton(3600)):
            api.obtenir_jeton()
        self.assertEqual(len(_fichiers_jeton()), 1)
        api._oublier_jeton()
        self.assertEqual(_fichiers_jeton(), [])


class TestQuota(BaseQuota):
    def test_blocage_porte_le_statut_429(self):
        faux = Faux([("legifrance", lambda kw: FausseReponse(429, {"m": "quota"}, {"Retry-After": "3600"}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            api = LegifranceAPI()
            with self.assertRaises(Exception):
                api.rechercher(query="bail")
            with self.assertRaises(piste_http.ErreurApi) as enveloppe:
                api.rechercher(query="autre")
            self.assertEqual(enveloppe.exception.statut, 429)  # le client garde le statut
            with self.assertRaises(piste_http.QuotaBloque) as e:
                piste_http._verifier_blocage("legifrance")
        self.assertEqual(e.exception.statut, 429)
        self.assertIsInstance(e.exception, piste_http.PisteErreur)
        self.assertIsInstance(e.exception, piste_http.requests.exceptions.HTTPError)
        self.assertIn("aucun appel envoyé", str(e.exception))
        self.assertIn("Quota PISTE épuisé", str(e.exception))

    def _article(self, kw):
        corps = json.dumps(kw.get("json"))
        if "429" in corps:
            return FausseReponse(404, {"m": "absent"})
        return FausseReponse(200, {"article": {"id": "LEGIARTI1", "num": "1240", "etat": "VIGUEUR",
                                               "texte": "Tout fait", "dateDebut": base.MS_2016_PARIS,
                                               "dateFin": base.MS_2999, "articleVersions": []}})

    def test_article_L429_1_introuvable_ne_arrete_pas(self):
        r, _ = self.appeler([
            ("/list/code", lambda kw: FausseReponse(200, CODES)),
            ("getArticleWithIdAndNum", self._article),
        ], "verifier_citations",
            {"texte": "Vu l'article L429-1 du Code du travail puis l'article 1240 du Code civil."})
        self.assertFalse(r.is_error, _texte_quota(r))
        v = r.data["verifications"]
        self.assertEqual(len(v), 2)
        self.assertNotIn("quota", v[0]["statut"])
        self.assertEqual(v[1]["statut"], "en vigueur")
        self.assertNotIn("remarque", r.data)

    def test_vrai_quota_arrete_et_signale(self):
        r, _ = self.appeler([
            ("/list/code", lambda kw: FausseReponse(200, CODES)),
            ("getArticleWithIdAndNum", lambda kw: FausseReponse(429, {"m": "q"}, {"Retry-After": "60"})),
        ], "verifier_citations",
            {"texte": "Vu l'article 1240 du Code civil et l'article 1241 du Code civil."})
        self.assertFalse(r.is_error, _texte_quota(r))
        self.assertEqual(len(r.data["verifications"]), 1)
        self.assertEqual(r.data["verifications"][0]["statut"], "non vérifié : quota Légifrance atteint")
        self.assertIn("non vérifiée", r.data["remarque"])
        self.assertIn("2 citation", r.data["remarque"])


class TestMessage(unittest.TestCase):
    def test_pas_d_extrait_pour_le_serveur_de_jetons(self):
        rep = FausseReponse(401, {"error": "invalid_request", "detail": "client_id=abc"})
        self.assertNotIn("Réponse :", piste_http._message(rep, "jeton"))
        self.assertIn("Réponse :", piste_http._message(rep, "legifrance"))
        self.assertIn("Réponse :", piste_http._message(rep))


class TestPisteCache(BaseDivers):
    def test_19_cache_lu_une_seule_fois_en_cas_d_absence(self):
        faux = Faux([("judilibre", lambda kw: FausseReponse(200, {"total": 1}))])
        vrai = piste_http._lire_cache
        lectures = []

        def espion(cle):
            lectures.append(cle)
            return vrai(cle)

        with mock.patch.object(piste_http.requests, "request", faux), \
                mock.patch.object(piste_http, "_lire_cache", espion):
            api = JudilibreAPI()
            api.rechercher(query="vice caché", clean=False)
            self.assertEqual(len(lectures), 1)
            api.rechercher(query="vice caché", clean=False)
        self.assertEqual(len(faux.urls()), 1)
        c = [x for x in piste_http.etat()["compteurs"] if x["api"] == "Judilibre"][0]
        self.assertEqual(c["appels_envoyes_a_piste"], 1)
        self.assertEqual(c["reponses_tirees_de_la_memoire"], 1)

    def test_20_reponse_vide_non_mise_en_cache(self):
        faux = Faux([("judilibre", lambda kw: Reponse204())])
        with mock.patch.object(piste_http.requests, "request", faux):
            api = JudilibreAPI()
            for _ in range(2):
                try:
                    api.rechercher(query="vide", clean=False)
                except Exception:
                    pass
        self.assertEqual(len(faux.urls()), 2)
        with piste_http._db() as cx:
            self.assertEqual(cx.execute("SELECT COUNT(*) FROM cache").fetchone()[0], 0)
        self.assertIn("grossit", piste_http._ecrire_cache.__doc__)


class TestClientsPiste(unittest.TestCase):
    """En-têtes envoyés à PISTE par chaque client (socle client_piste.ClientPiste)."""

    def setUp(self):
        remise_a_zero()

    def _appels(self, classe, fragment):
        faux = Faux([(fragment, lambda kw: FausseReponse(200, {"ok": 1}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            api = classe()
            self.assertEqual(api.get_json("/essai-entetes", params={"a": "1"}), {"ok": 1})
        jeton = [kw for _, u, kw in faux.appels if "oauth" in u][0]
        appel = [(m, u, kw) for m, u, kw in faux.appels if "oauth" not in u][0]
        return api, jeton, appel

    def test_judilibre(self):
        api, jeton, (methode, url, kw) = self._appels(base.JudilibreAPI, "judilibre")
        self.assertEqual(jeton["headers"], {"Accept": "application/json"})
        self.assertEqual(jeton["data"]["grant_type"], "client_credentials")
        self.assertEqual(methode, "GET")
        self.assertEqual(url, "https://api.piste.gouv.fr/cassation/judilibre/v1.0/essai-entetes")
        self.assertEqual(kw["headers"], {"Authorization": "Bearer jeton"})
        self.assertEqual(api.api_url, "https://api.piste.gouv.fr/cassation/judilibre/v1.0")

    def test_legifrance(self):
        api, jeton, (methode, url, kw) = self._appels(base.LegifranceAPI, "legifrance")
        self.assertEqual(jeton["headers"], {
            "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
        self.assertEqual(url, "https://api.piste.gouv.fr/dila/legifrance/lf-engine-app/essai-entetes")
        self.assertEqual(kw["headers"], {
            "Authorization": "Bearer jeton",
            "Content-Type": "application/json", "Accept": "application/json"})
        self.assertEqual(api.token_url, "https://oauth.piste.gouv.fr/api/oauth/token")

    def test_dotenv_charge_une_seule_fois(self):
        import identifiants
        appels = []
        env = {k: v for k, v in os.environ.items() if not k.startswith("PISTE_")}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(identifiants, "_env_charge", False), \
                mock.patch.object(identifiants, "_lire_coffre", lambda nom: None), \
                mock.patch.object(identifiants, "load_dotenv", lambda **k: appels.append(k)):
            identifiants.lire("PISTE_CLIENT_ID")
            identifiants.lire("PISTE_CLIENT_SECRET")
        self.assertEqual(len(appels), 1)


class TestEnTetesDeLimite(BaseQuota):
    """En-têtes de limitation conservés lors d'un 429 (état de quota et carnet des difficultés)."""

    def _vider_carnet(self):
        chemin = outils_avances._fichier_carnet()
        if os.path.exists(chemin):
            os.remove(chemin)

    def setUp(self):
        super().setUp()
        self._vider_carnet()
        self.addCleanup(self._vider_carnet)

    def _provoquer_429(self, entetes):
        faux = Faux([("legifrance", lambda kw: FausseReponse(429, {"m": "quota"}, entetes))])
        with mock.patch.object(piste_http.requests, "request", faux):
            with self.assertRaises(Exception):
                LegifranceAPI().rechercher(query="bail")
        return piste_http.etat()["blocages_en_cours"]

    def test_entetes_de_limite_gardes(self):
        blocages = self._provoquer_429({"Retry-After": "3600", "X-RateLimit-Limit-Day": "1000",
                                        "x-quota-remaining": "0", "Content-Type": "application/json"})
        gardes = blocages[0]["en_tetes_limite"]
        self.assertEqual(gardes, {"Retry-After": "3600", "X-RateLimit-Limit-Day": "1000",
                                  "x-quota-remaining": "0"})
        carnet = outils_avances.lire()
        self.assertTrue(any("X-RateLimit-Limit-Day=1000" in e.get("probleme", "") for e in carnet))

    def test_secrets_exclus(self):
        blocages = self._provoquer_429({"Retry-After": "60", "Authorization": "Bearer abc",
                                        "Set-Cookie": "sid=1", "Cookie": "sid=1", "X-Limit-Token": "secret"})
        self.assertEqual(blocages[0]["en_tetes_limite"], {"Retry-After": "60"})

    def test_valeurs_tronquees_et_nombre_limite(self):
        entetes = {f"X-RateLimit-{i}": "v" * 300 for i in range(15)}
        gardes = self._provoquer_429(entetes)[0]["en_tetes_limite"]
        self.assertEqual(len(gardes), 10)
        self.assertTrue(all(len(v) == 100 for v in gardes.values()))

    def test_reponse_sans_entete(self):
        blocages = self._provoquer_429({})
        self.assertEqual(blocages[0]["en_tetes_limite"], {})
        self.assertEqual(outils_avances.lire(), [])


if __name__ == "__main__":
    unittest.main()
