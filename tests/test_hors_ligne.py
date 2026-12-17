# -*- coding: utf-8 -*-
"""
Tests hors ligne (aucun appel réseau, aucun vrai identifiant).

Lancer depuis la racine du dépôt :
    python -m unittest discover -s tests -v
"""

import asyncio
import atexit
import glob
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

# Avant tout import du projet : état PISTE et identifiants factices isolés.
_TMP = tempfile.mkdtemp(prefix="piste_test_")
atexit.register(shutil.rmtree, _TMP, True)  # ignore_errors=True : SQLite peut garder le fichier ouvert sous Windows
os.environ["PISTE_ETAT_DIR"] = _TMP
os.environ["PISTE_CLIENT_ID"] = "id-factice"
os.environ["PISTE_CLIENT_SECRET"] = "secret-factice"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import piste_http  # noqa: E402
import identifiants  # noqa: E402
import nettoyage  # noqa: E402
from api_legifrance import LegifranceAPI  # noqa: E402
from api_judilibre import JudilibreAPI  # noqa: E402

piste_http.INTERVALLE_SECONDES = 0

MS_2005 = 1104537600000           # 2005-01-01 00:00 UTC
MS_2016_PARIS = 1475272800000     # 2016-10-01 00:00 heure de Paris (2016-09-30 22:00 UTC)
MS_2999 = 32472144000000


class FausseReponse:
    def __init__(self, status=200, corps=None, entetes=None):
        self.status_code = status
        self.text = json.dumps(corps if corps is not None else {})
        self.headers = entetes or {}

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        pass


class Faux:
    """Remplace requests.request : répond selon l'URL et note les appels."""

    def __init__(self, routes):
        self.routes = routes  # liste de (morceau d'URL, fonction(kwargs) -> FausseReponse)
        self.appels = []

    def __call__(self, methode, url, **kw):
        self.appels.append((methode, url, kw))
        if "oauth" in url:
            return FausseReponse(200, {"access_token": "jeton", "expires_in": 3600})
        for morceau, f in self.routes:
            if morceau in url:
                return f(kw)
        raise AssertionError(f"URL inattendue : {url}")

    def urls(self):
        return [u for _, u, _ in self.appels if "oauth" not in u]


def remise_a_zero():
    with piste_http._db() as cx:
        for table in ("cache", "rythme", "blocage", "compteur", "dossier_cache", "reglage"):
            cx.execute(f"DELETE FROM {table}")
    for f in glob.glob(os.path.join(os.environ["PISTE_ETAT_DIR"], "jeton_*.json")):
        os.remove(f)


class TestPisteHttp(unittest.TestCase):
    def setUp(self):
        remise_a_zero()

    def test_memoire_evite_le_second_appel(self):
        faux = Faux([("judilibre", lambda kw: FausseReponse(200, {"total": 1}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            api = JudilibreAPI()
            a = api.rechercher(query="vice caché", clean=False)
            b = api.rechercher(query="vice caché", clean=False)
        self.assertEqual(a, b)
        self.assertEqual(len(faux.urls()), 1)
        c = [x for x in piste_http.etat()["compteurs"] if x["api"] == "Judilibre"][0]
        self.assertEqual(c["appels_envoyes_a_piste"], 1)
        self.assertEqual(c["reponses_tirees_de_la_memoire"], 1)
        # Mémoire relue par un « autre bot » : ni appel, ni jeton
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="vice caché", clean=False)
        self.assertEqual(len(faux.appels), 2)  # 1 jeton + 1 appel, comme avant

    def test_coupe_circuit_apres_429(self):
        faux = Faux([("legifrance", lambda kw: FausseReponse(429, {"m": "quota"}, {"Retry-After": "3600"}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            api = LegifranceAPI()
            with self.assertRaises(Exception) as e1:
                api.rechercher(query="bail")
            self.assertIn("429", str(e1.exception))
            with self.assertRaises(Exception) as e2:
                api.rechercher(query="autre chose")
            self.assertIn("aucun appel envoyé", str(e2.exception))
        self.assertEqual(len(faux.urls()), 1)  # le second n'est jamais parti
        etat = piste_http.etat()
        self.assertEqual(len(etat["blocages_en_cours"]), 1)
        self.assertEqual(etat["blocages_en_cours"][0]["api"], "Légifrance")

    def test_judilibre_pas_bloque_par_legifrance(self):
        with piste_http._db() as cx:
            cx.execute("INSERT INTO blocage VALUES ('legifrance', ?, 'x')", (9e12,))
        faux = Faux([("judilibre", lambda kw: FausseReponse(200, {"total": 0}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="x", clean=False)
        self.assertEqual(len(faux.urls()), 1)

    def test_dossier_garde_sans_limite_de_temps(self):
        faux = Faux([("judilibre", lambda kw: FausseReponse(200, {"total": 1}))])
        piste_http.dossiers("ouvrir", "Bail Dupont")
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="bail", clean=False)
        # Deux heures plus tard : la mémoire récente a expiré, pas le dossier.
        with piste_http._db() as cx:
            cx.execute("UPDATE cache SET t = t - 7200")
            cx.execute("UPDATE dossier_cache SET t = t - 7200")
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="bail", clean=False)
        self.assertEqual(len(faux.urls()), 1)
        vue = piste_http.dossiers("voir")
        self.assertEqual(vue["dossier_ouvert"], "Bail Dupont")
        self.assertEqual(vue["dossiers"][0]["reponses_gardees"], 1)
        # Dossier fermé : la vieille réponse n'est plus servie.
        piste_http.dossiers("fermer")
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="bail", clean=False)
        self.assertEqual(len(faux.urls()), 2)

    def test_dossier_actualiser_et_supprimer(self):
        faux = Faux([("judilibre", lambda kw: FausseReponse(200, {"total": 1}))])
        piste_http.dossiers("ouvrir", "A")
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="z", clean=False)
            with piste_http._db() as cx:
                cx.execute("DELETE FROM cache")
            self.assertEqual(piste_http.dossiers("actualiser")["copies_effacees"], 1)
            JudilibreAPI().rechercher(query="z", clean=False)
        self.assertEqual(len(faux.urls()), 2)  # relu sur PISTE après actualisation
        r = piste_http.dossiers("supprimer", "A")
        self.assertIsNone(r["dossier_ouvert"])
        self.assertEqual(r["dossiers"], [])
        with self.assertRaises(ValueError):
            piste_http.dossiers("ouvrir", "")
        with self.assertRaises(ValueError):
            piste_http.dossiers("ranger")

    def test_dossier_reprend_la_memoire_recente(self):
        faux = Faux([("judilibre", lambda kw: FausseReponse(200, {"total": 1}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="w", clean=False)
            piste_http.dossiers("ouvrir", "B")
            JudilibreAPI().rechercher(query="w", clean=False)
        self.assertEqual(len(faux.urls()), 1)
        self.assertEqual(piste_http.dossiers("voir")["dossiers"][0]["reponses_gardees"], 1)

    def test_jeton_garde_entre_deux_demarrages(self):
        faux = Faux([("judilibre", lambda kw: FausseReponse(200, {"total": 1}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="a1", clean=False)
            # « redémarrage » : nouveau client, aucune mémoire en RAM
            JudilibreAPI().rechercher(query="a2", clean=False)
        jetons = [u for _, u, _ in faux.appels if "oauth" in u]
        self.assertEqual(len(jetons), 1)
        # Jeton périmé sur le disque : il est redemandé
        for f in glob.glob(os.path.join(os.environ["PISTE_ETAT_DIR"], "jeton_*.json")):
            with open(f, "w", encoding="utf-8") as h:
                json.dump({"jeton": "vieux", "expire": 1.0}, h)
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="a3", clean=False)
        jetons = [u for _, u, _ in faux.appels if "oauth" in u]
        self.assertEqual(len(jetons), 2)
        # Fichier abîmé : pas d'erreur, jeton redemandé
        for f in glob.glob(os.path.join(os.environ["PISTE_ETAT_DIR"], "jeton_*.json")):
            with open(f, "w", encoding="utf-8") as h:
                h.write("{pas du json")
        with mock.patch.object(piste_http.requests, "request", faux):
            JudilibreAPI().rechercher(query="a4", clean=False)
        self.assertEqual(len([1 for _, u, _ in faux.appels if "oauth" in u]), 3)

    def test_nouvel_essai_apres_401(self):
        reponses = [FausseReponse(401, {"error": "invalid_token"}), FausseReponse(200, {"ok": 1})]
        faux = Faux([("judilibre", lambda kw: reponses.pop(0))])
        with mock.patch.object(piste_http.requests, "request", faux):
            r = JudilibreAPI().rechercher(query="y", clean=False)
        self.assertEqual(r, {"ok": 1})
        jetons = [u for _, u, _ in faux.appels if "oauth" in u]
        self.assertEqual(len(jetons), 2)


class TestNettoyage(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(nettoyage.date_iso(MS_2005), "2005-01-01")
        self.assertEqual(nettoyage.date_iso(str(MS_2005)), "2005-01-01")
        self.assertEqual(nettoyage.date_iso(MS_2016_PARIS), "2016-10-01")
        self.assertEqual(nettoyage.date_iso(MS_2999), "2999-01-01")
        self.assertEqual(nettoyage.date_iso("2016-10-01T00:00:00.000+0000"), "2016-10-01")
        self.assertEqual(nettoyage.date_iso("1240"), "1240")
        self.assertIsNone(nettoyage.date_iso(None))

    def test_dates_lisibles_ne_touche_que_les_dates(self):
        x = nettoyage.dates_lisibles({"num": "1240", "dateDebut": MS_2005, "l": [{"dateFin": MS_2999}]})
        self.assertEqual(x, {"num": "1240", "dateDebut": "2005-01-01", "l": [{"dateFin": "2999-01-01"}]})

    def test_nettoyer_profondeur(self):
        profond = {"a": {"a": {"a": {"a": 1}}}}
        x = nettoyage.nettoyer(profond, {"a"}, profondeur_max=2)
        self.assertIn("brut=True", json.dumps(x, ensure_ascii=False))

    def test_pdf_encode_retire(self):
        x = nettoyage.alleger({"circulaire": {"titre": "C", "data": "JVBERi0x" * 500, "content": "texte"}})
        self.assertEqual(x, {"circulaire": {"titre": "C", "content": "texte"}})

    def test_lecture_par_morceaux(self):
        doc = {"title": "Code", "sections": [{"title": "Livre Ier", "articles": [
            {"num": str(i), "content": "<p>Alinéa &amp; suite</p>" + "x" * 90} for i in range(1, 400)]}]}
        texte = nettoyage.en_texte(doc)
        self.assertTrue(texte.startswith("## Code\n\n## Livre Ier\n\nArticle 1\nAlinéa & suite"))
        lu, debut = "", 0
        while debut is not None:
            m = nettoyage.morceau(texte, debut, 5000)
            self.assertLessEqual(len(m["texte"]), 5000)
            lu += m["texte"]
            debut = m["suite"]
        self.assertEqual(lu, texte)
        with self.assertRaises(ValueError):
            nettoyage.morceau(texte, len(texte) + 1)


class TestNouveauxEssais(unittest.TestCase):
    def setUp(self):
        remise_a_zero()
        patch = mock.patch.object(piste_http.time, "sleep", lambda s: None)
        patch.start()
        self.addCleanup(patch.stop)

    def test_panne_passagere_puis_succes(self):
        reponses = [FausseReponse(503, {}), FausseReponse(502, {}), FausseReponse(200, {"ok": 1})]
        faux = Faux([("judilibre", lambda kw: reponses.pop(0))])
        with mock.patch.object(piste_http.requests, "request", faux):
            r = JudilibreAPI().rechercher(query="z", clean=False)
        self.assertEqual(r, {"ok": 1})
        self.assertEqual(len(faux.urls()), 3)

    def test_panne_qui_dure(self):
        faux = Faux([("judilibre", lambda kw: FausseReponse(504, {}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            with self.assertRaises(Exception) as e:
                JudilibreAPI().rechercher(query="z2", clean=False)
        self.assertIn("3 essais", str(e.exception))
        self.assertEqual(len(faux.urls()), 3)

    def test_pas_de_nouvel_essai_sur_429_400_500(self):
        for code in (429, 400, 500):
            remise_a_zero()
            faux = Faux([("judilibre", lambda kw, c=code: FausseReponse(c, {}))])
            with mock.patch.object(piste_http.requests, "request", faux):
                with self.assertRaises(Exception):
                    JudilibreAPI().rechercher(query=f"q{code}", clean=False)
            self.assertEqual(len(faux.urls()), 1, code)

    def test_delai_depasse_un_seul_nouvel_essai(self):
        def trop_long(kw):
            raise piste_http.requests.exceptions.Timeout()
        faux = Faux([("judilibre", trop_long)])
        with mock.patch.object(piste_http.requests, "request", faux):
            with self.assertRaises(Exception) as e:
                JudilibreAPI().rechercher(query="lent", clean=False)
        self.assertIn("2 essais", str(e.exception))
        self.assertEqual(len(faux.urls()), 2)


class TestOptionsLegifrance(unittest.TestCase):
    def test_tri_valide_inchange(self):
        from options_legifrance import normaliser_tri
        self.assertEqual(normaliser_tri("JURI", "DATE_DESC"), ("DATE_DESC", None))
        self.assertEqual(normaliser_tri("LODA_ETAT", None), ("PERTINENCE", None))

    def test_tri_converti_selon_le_fonds(self):
        from options_legifrance import normaliser_tri
        self.assertEqual(normaliser_tri("LODA_DATE", "DATE_PUBLI_DESC")[0], "PUBLICATION_DATE_DESC")
        self.assertEqual(normaliser_tri("JURI", "DATE_PUBLI_ASC")[0], "DATE_ASC")
        self.assertEqual(normaliser_tri("CIRC", "DATE_DESC")[0], "PUBLI_DATE_DESC")
        self.assertEqual(normaliser_tri("CNIL", "date_desc")[0], "DATE_DECISION_DESC")
        self.assertEqual(normaliser_tri("KALI", "DATE_PUBLI_ASC")[0], "SIGNATURE_DATE_ASC")
        tri, remarque = normaliser_tri("CODE_ETAT", "DATE_DESC")
        self.assertEqual(tri, "PERTINENCE")
        self.assertIn("pertinence", remarque)
        with self.assertRaises(ValueError):
            normaliser_tri("JURI", "NIMPORTE")

    def test_filtres(self):
        from options_legifrance import construire_filtres
        f = construire_filtres("JURI", {"cassation_formation": "CHAMBRE_SOCIALE",
                                        "DATE_DECISION": {"debut": "2020-01-01", "fin": "2020-12-31"}})
        self.assertEqual(f[0], {"facette": "CASSATION_FORMATION", "valeurs": ["CHAMBRE_SOCIALE"],
                                "multiValeurs": {"CHAMBRE_SOCIALE": []}})
        f2 = construire_filtres("CETAT", {"JURIDICTION_NATURE": {"COURS_APPEL": ["Nantes"]}})
        self.assertEqual(f2[0]["multiValeurs"], {"COURS_APPEL": ["Nantes"]})
        self.assertEqual(f2[0]["valeurs"], ["COURS_APPEL"])
        self.assertEqual(f[1], {"facette": "DATE_DECISION", "dates": {"start": "2020-01-01", "end": "2020-12-31"}})
        with self.assertRaises(ValueError) as e:
            construire_filtres("JURI", {"NATURE": ["LOI"]})
        self.assertIn("CASSATION_FORMATION", str(e.exception))
        with self.assertRaises(ValueError):
            construire_filtres("JURI", {"DATE_DECISION": {"debut": "01/01/2020"}})


class TestLegifrance(unittest.TestCase):
    def setUp(self):
        remise_a_zero()

    def _api(self, routes):
        faux = Faux(routes)
        patch = mock.patch.object(piste_http.requests, "request", faux)
        patch.start()
        self.addCleanup(patch.stop)
        return LegifranceAPI(), faux

    def test_section_legisca(self):
        api, faux = self._api([("getSectionByCid", lambda kw: FausseReponse(200, {"listSection": []}))])
        api.consulter("LEGISCTA000006090000")
        self.assertIn("/consult/getSectionByCid", faux.urls()[0])
        self.assertEqual(faux.appels[-1][2]["json"], {"cid": "LEGISCTA000006090000"})

    def test_texte_a_une_date(self):
        api, faux = self._api([("legiPart", lambda kw: FausseReponse(200, {"title": "T"}))])
        api.consulter("LEGITEXT000006070721", date_version="2010-05-01")
        self.assertEqual(faux.appels[-1][2]["json"]["date"], "2010-05-01")

    def test_filtre_vigueur(self):
        api, faux = self._api([("/search", lambda kw: FausseReponse(200, {"totalResultNumber": 0, "results": []}))])
        api.rechercher(query="bail", fond="CODE_ETAT")
        self.assertIn("ARTICLE_LEGAL_STATUS", json.dumps(faux.appels[-1][2]["json"]))
        api.rechercher(query="bail2", fond="CODE_ETAT", en_vigueur_seulement=False)
        self.assertNotIn("ARTICLE_LEGAL_STATUS", json.dumps(faux.appels[-1][2]["json"]))

    CODES = {"results": [
        {"id": "LEGITEXT000006070721", "titre": "Code civil", "etat": "VIGUEUR"},
        {"id": "LEGITEXT000000000001", "titre": "Code civil local", "etat": "VIGUEUR"},
    ]}
    VERSIONS = [
        {"id": "LEGIARTI_ANCIEN", "etat": "MODIFIE", "dateDebut": MS_2005, "dateFin": 1475272800000},
        {"id": "LEGIARTI_ACTUEL", "etat": "VIGUEUR", "dateDebut": 1475272800000, "dateFin": MS_2999},
    ]

    def test_trouver_code_accents_et_majuscules(self):
        api, _ = self._api([("/list/code", lambda kw: FausseReponse(200, self.CODES))])
        self.assertEqual(api.trouver_code("CODE CIVIL")["id"], "LEGITEXT000006070721")

    def test_trouver_code_ambigu(self):
        api, _ = self._api([("/list/code", lambda kw: FausseReponse(200, self.CODES))])
        with self.assertRaises(ValueError) as e:
            api.trouver_code("civil")
        self.assertIn("Code civil local", str(e.exception))

    def test_article_en_vigueur(self):
        article = {"id": "LEGIARTI_ACTUEL", "num": "1240", "etat": "VIGUEUR", "texte": "Tout fait…",
                   "dateDebut": 1475272800000, "dateFin": MS_2999, "articleVersions": self.VERSIONS}
        api, faux = self._api([
            ("/list/code", lambda kw: FausseReponse(200, self.CODES)),
            ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": article})),
        ])
        r = api.article_de_code("Code civil", "article 1240")
        self.assertEqual(r["article"]["num"], "1240")
        self.assertEqual(r["article"]["dateDebut"], "2016-10-01")
        self.assertEqual(len(r["toutes_les_versions"]), 2)
        self.assertEqual(faux.appels[-1][2]["json"], {"id": "LEGITEXT000006070721", "num": "1240"})

    def test_article_a_une_date_ancienne(self):
        actuel = {"id": "LEGIARTI_ACTUEL", "num": "1240", "articleVersions": self.VERSIONS}
        ancien = {"id": "LEGIARTI_ANCIEN", "num": "1382", "texte": "ancien", "articleVersions": self.VERSIONS}
        api, faux = self._api([
            ("/list/code", lambda kw: FausseReponse(200, self.CODES)),
            ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": actuel})),
            ("/consult/getArticle", lambda kw: FausseReponse(200, {"article": ancien})),
        ])
        r = api.article_de_code("Code civil", "1240", date_version="2010-01-01")
        self.assertEqual(r["article"]["texte"], "ancien")
        with self.assertRaises(ValueError):
            api.article_de_code("Code civil", "1240", date_version="1990-01-01")

    def test_article_abroge_par_recherche(self):
        abroge = {"id": "LEGIARTI_X", "num": "9", "etat": "ABROGE", "articleVersions": []}
        api, faux = self._api([
            ("/list/code", lambda kw: FausseReponse(200, self.CODES)),
            ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": None})),
            ("/search", lambda kw: FausseReponse(200, {"results": [{"sections": [{"extracts": [{"id": "LEGIARTI_X", "num": "9"}]}]}]})),
            ("/consult/getArticle", lambda kw: FausseReponse(200, {"article": abroge})),
        ])
        r = api.article_de_code("Code civil", "9")
        self.assertEqual(r["article"]["etat"], "ABROGE")
        self.assertIn("remarque", r)


class TestJudilibre(unittest.TestCase):
    TEXTE = "INTRO. FAITS. MOYEN1. MOYEN2. MOTIFS. PAR CES MOTIFS"
    DECISION = {
        "id": "abc", "ecli": "ECLI:X", "text": TEXTE,
        "zones": {
            "introduction": [{"start": 0, "end": 6}],
            "expose": [{"start": 7, "end": 13}],
            "moyens": [{"start": 14, "end": 21}, {"start": 22, "end": 29}],
            "motivations": [{"start": 30, "end": 37}],
            "dispositif": [{"start": 38, "end": 52}],
        },
    }

    def test_parties(self):
        r = JudilibreAPI.extraire_parties(self.DECISION, ["moyens", "dispositif", "annexes"])
        self.assertEqual(r["parties"]["moyens"], "MOYEN1.\n\nMOYEN2.")
        self.assertEqual(r["parties"]["dispositif"], "PAR CES MOTIFS")
        self.assertIsNone(r["parties"]["annexes"])
        self.assertIn("annexes", r["remarque"])

    def test_sans_zones(self):
        r = JudilibreAPI.extraire_parties({"text": "T", "zones": {}}, ["dispositif"])
        self.assertEqual(r["texte_integral"], "T")
        self.assertIn("avertissement", r)

    def test_partie_inconnue(self):
        with self.assertRaises(ValueError):
            JudilibreAPI.extraire_parties(self.DECISION, ["conclusion"])


class TestIdentifiants(unittest.TestCase):
    def test_lecture_dossier_cles(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "PISTE_CLIENT_ID"), "w", encoding="utf-8") as f:
                f.write("  id-du-dossier\n")
            with open(os.path.join(d, "PISTE_CLIENT_SECRET"), "w", encoding="utf-8") as f:
                f.write("secret-du-dossier")
            env = {k: v for k, v in os.environ.items() if not k.startswith("PISTE_CLIENT")}
            env["PISTE_DOSSIER_CLES"] = d
            with mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(identifiants, "_lire_coffre", lambda nom: None), \
                    mock.patch.object(identifiants, "load_dotenv", lambda **k: None):
                self.assertEqual(identifiants.identifiants_production(), ("id-du-dossier", "secret-du-dossier"))

    def test_environnement_prioritaire(self):
        self.assertEqual(identifiants.lire("PISTE_CLIENT_ID"), "id-factice")

    def _sans_cles_env(self, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith("PISTE_")}
        env.update(extra)
        return mock.patch.dict(os.environ, env, clear=True)

    def test_coffre_lu_si_environnement_absent(self):
        import keyring
        with self._sans_cles_env(), \
                mock.patch.object(identifiants, "load_dotenv", lambda **k: None), \
                mock.patch.object(keyring, "get_password", lambda s, n: f" {s}:{n}\n"):
            self.assertEqual(identifiants.lire("PISTE_CLIENT_ID"), "droit-fr-mcp:PISTE_CLIENT_ID")

    def test_environnement_prime_sur_coffre(self):
        import keyring
        with mock.patch.object(keyring, "get_password", lambda s, n: "du-coffre"):
            self.assertEqual(identifiants.lire("PISTE_CLIENT_ID"), "id-factice")

    def test_valeurs_env_vides_ignorees(self):
        import keyring
        for valeur in ("", "  ", "-", "${PISTE_CLIENT_ID}", "${user_config.piste_client_id}"):
            with self.subTest(valeur=valeur), self._sans_cles_env(PISTE_CLIENT_ID=valeur), \
                    mock.patch.object(identifiants, "load_dotenv", lambda **k: None), \
                    mock.patch.object(keyring, "get_password", lambda s, n: "du-coffre"):
                self.assertEqual(identifiants.lire("PISTE_CLIENT_ID"), "du-coffre")

    def test_coffre_en_panne_ou_vide(self):
        import keyring

        def panne(s, n):
            raise RuntimeError("pas de coffre")

        for faux in (panne, lambda s, n: None, lambda s, n: "   "):
            with self.subTest(faux=faux), self._sans_cles_env(), \
                    mock.patch.object(identifiants, "load_dotenv", lambda **k: None), \
                    mock.patch.object(keyring, "get_password", faux):
                self.assertIsNone(identifiants.lire("PISTE_CLIENT_ID"))

    def test_message_propose_le_coffre(self):
        msg = identifiants.MESSAGE_CLES_ABSENTES
        self.assertIn("uvx keyring set droit-fr-mcp PISTE_CLIENT_ID", msg)
        self.assertIn("uvx keyring set droit-fr-mcp PISTE_CLIENT_SECRET", msg)
        self.assertIn("ne voit jamais les clés", msg)
        self.assertIn("FENÊTRE SÉPARÉE", msg)
        self.assertIn("control /name Microsoft.CredentialManager", msg)
        self.assertIn("PISTE_CLIENT_SECRET@droit-fr-mcp", msg)
        self.assertEqual(identifiants.SERVICE_COFFRE, "droit-fr-mcp")


class TestOutilsMCP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import logging
        logging.disable(logging.CRITICAL)
        import droit_fr_mcp
        from fastmcp import Client
        cls.mod = droit_fr_mcp
        cls.Client = Client

    def _appeler(self, outil, args):
        async def go():
            async with self.Client(self.mod.mcp) as c:
                return await c.call_tool(outil, args, raise_on_error=False)
        return asyncio.run(go())

    def test_outils_presents(self):
        async def go():
            async with self.Client(self.mod.mcp) as c:
                return {t.name for t in await c.list_tools()}
        noms = asyncio.run(go())
        for n in ("article_de_code", "etat_quota_piste", "consulter_decision_judilibre"):
            self.assertIn(n, noms)

    def test_erreurs_claires(self):
        self.assertTrue(self._appeler("consulter_legifrance", {"id": " "}).is_error)
        self.assertTrue(self._appeler("article_de_code", {"code": "Code civil", "numero": ""}).is_error)
        r = self._appeler("article_de_code", {"code": "Code civil", "numero": "1", "date": "01/02/2010"})
        self.assertTrue(r.is_error)

    def test_etat_quota(self):
        r = self._appeler("etat_quota_piste", {})
        self.assertFalse(r.is_error)

    def test_outil_dossier(self):
        remise_a_zero()
        r = self._appeler("dossier", {"action": "ouvrir", "nom": "Test"})
        self.assertFalse(r.is_error)
        self.assertEqual(r.data["dossier_ouvert"], "Test")
        self.assertTrue(self._appeler("dossier", {"action": "ouvrir"}).is_error)
        self._appeler("dossier", {"action": "fermer"})

    def test_filet_taille(self):
        self.assertTrue(
            hasattr(self.mod.ResponseLimitingMiddleware, "_limits_tool"),
            "FastMCP a changé : ResponseLimitingMiddleware n'a plus la méthode privée _limits_tool "
            "dont dépend _FiletTaille ; adapter _FiletTaille avant de mettre FastMCP à jour.")
        filet = self.mod._FiletTaille(max_size=1000)
        self.assertTrue(filet._limits_tool("consulter_legifrance"))
        self.assertFalse(filet._limits_tool("export_judilibre"))
        self.assertTrue(any(isinstance(m, self.mod._FiletTaille) for m in self.mod.mcp.middleware))
        # Sur un petit serveur d'essai : la grosse réponse est coupée, l'export non.
        from fastmcp import FastMCP
        essai = FastMCP("essai")
        essai.add_middleware(filet)

        @essai.tool
        def gros() -> str:
            return "x" * 5000

        @essai.tool
        def export_judilibre() -> str:
            return "y" * 5000

        async def go(nom):
            async with self.Client(essai) as c:
                return await c.call_tool(nom, {})
        self.assertLess(len(asyncio.run(go("gros")).content[0].text), 1000)
        self.assertEqual(len(asyncio.run(go("export_judilibre")).content[0].text), 5000)


class TestOutilsPlus(unittest.TestCase):
    """Nouveaux outils : appels simulés, on vérifie ce qui part vers l'API et la forme du résultat."""

    @classmethod
    def setUpClass(cls):
        import logging
        logging.disable(logging.CRITICAL)
        import droit_fr_mcp
        from fastmcp import Client
        cls.mod, cls.Client = droit_fr_mcp, Client

    def setUp(self):
        remise_a_zero()

    def _appeler(self, routes, outil, args):
        faux = Faux(routes)

        async def go():
            async with self.Client(self.mod.mcp) as c:
                return await c.call_tool(outil, args, raise_on_error=False)

        with mock.patch.object(piste_http.requests, "request", faux):
            r = asyncio.run(go())
        return r, faux

    CODES = {"results": [{"id": "LEGITEXT000006070721", "titre": "Code civil", "etat": "VIGUEUR"},
                         {"id": "LEGITEXT000006072050", "titre": "Code du travail", "etat": "VIGUEUR"}]}

    def test_extraire_citations(self):
        from outils_plus import extraire_citations
        t = ("Vu les articles 1103 et 1104 du Code civil, l'article L. 1234-1 du code du travail, "
             "art. 700 CPC et l'article 9 de la loi du 6 juillet 1989.")
        c = extraire_citations(t, ["Code civil", "Code du travail", "Code civil local"])
        self.assertEqual([(x["numero"], x["code"]) for x in c], [
            ("1103", "Code civil"), ("1104", "Code civil"), ("L1234-1", "Code du travail"),
            ("700", "Code de procédure civile"), ("9", None)])
        self.assertTrue(c[-1]["hors_code"])

    def test_extraire_citations_code_absent_de_la_liste(self):
        # /list/code peut omettre des codes : les noms complets connus restent reconnus.
        from outils_plus import extraire_citations
        t = ("article L. 1234-1 du Code du travail, article L. 452-1 du code de la sécurité sociale, "
             "article L. 452-1 du C. séc. soc.")
        c = extraire_citations(t, ["Code civil"])
        self.assertEqual([(x["numero"], x["code"]) for x in c], [
            ("L1234-1", "Code du travail"), ("L452-1", "Code de la sécurité sociale")])
        # Le texte affiché de chaque citation s'arrête avant la citation suivante.
        self.assertEqual(c[0]["citation"], "article L. 1234-1 du Code du travail")

    def test_filtre_code_selon_fonds(self):
        # Constaté sur l'API réelle : CODE_DATE attend NOM_CODE, CODE_ETAT attend TEXT_NOM_CODE.
        from api_legifrance import construire_requete_recherche
        for fond, facette in (("CODE_DATE", "NOM_CODE"), ("CODE_ETAT", "TEXT_NOM_CODE")):
            corps = construire_requete_recherche("dommage", fond, "ALL", "TOUS_LES_MOTS_DANS_UN_CHAMP",
                                                 "Code civil", None, None, None, 1, 3, None, "ET", False, False)
            self.assertIn({"facette": facette, "valeurs": ["Code civil"]}, corps["recherche"]["filtres"])

    def test_extraire_citations_plage(self):
        import outils_plus
        r = outils_plus.extraire_citations("articles L. 137-2 à L. 137-5 du code civil", ["Code civil"])
        self.assertEqual([c["numero"] for c in r], ["L137-2", "L137-3", "L137-4", "L137-5"])
        r = outils_plus.extraire_citations("articles 1103 à 1105 du code civil", ["Code civil"])
        self.assertEqual([c["numero"] for c in r], ["1103", "1105"])  # numéros sans tiret : pas de plage

    def test_verifier_citations(self):
        art = {"id": "LEGIARTI1", "num": "1240", "etat": "VIGUEUR", "texte": "Tout fait quelconque",
               "dateDebut": MS_2016_PARIS, "dateFin": MS_2999, "articleVersions": []}
        r, faux = self._appeler([
            ("/list/code", lambda kw: FausseReponse(200, self.CODES)),
            ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": art})),
        ], "verifier_citations", {"texte": "Selon l'article 1240 du Code civil."})
        self.assertFalse(r.is_error, r.content)
        v = r.data["verifications"][0]
        self.assertEqual(v["statut"], "en vigueur")
        self.assertEqual(v["debut"], "2016-10-01")

    def test_comparer_versions(self):
        ancien = {"id": "A", "num": "1", "texte": "Phrase un. Phrase deux.",
                  "articleVersions": [{"id": "A", "dateDebut": MS_2005, "dateFin": MS_2016_PARIS},
                                      {"id": "B", "dateDebut": MS_2016_PARIS, "dateFin": MS_2999}]}
        nouveau = dict(ancien, id="B", texte="Phrase un. Phrase trois.")
        r, _ = self._appeler([
            ("/list/code", lambda kw: FausseReponse(200, self.CODES)),
            ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": nouveau})),
            ("/consult/getArticle", lambda kw: FausseReponse(200, {"article": ancien})),
        ], "versions_article", {"code": "Code civil", "numero": "1", "date_avant": "2010-01-01"})
        self.assertFalse(r.is_error, r.content)
        self.assertIn("- Phrase deux.", r.data["differences"])
        self.assertIn("+ Phrase trois.", r.data["differences"])

    def test_debats_format_dates(self):
        r, faux = self._appeler([("debatsParlementaires", lambda kw: FausseReponse(200, {"results": []}))],
                                "lister_debats_parlementaires", {"du": "2025-01-01", "au": "2025-01-31"})
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(faux.appels[-1][2]["json"]["dateParution"], "01/01/2025 > 31/01/2025")

    def test_convention_par_idcc(self):
        r, faux = self._appeler([("kaliContIdcc", lambda kw: FausseReponse(200, {"id": "KALICONT1", "titre": "Syntec", "executionTime": 3}))],
                                "convention_collective", {"idcc": "IDCC 1486"})
        self.assertEqual(faux.appels[-1][2]["json"], {"id": "1486"})
        self.assertEqual(r.data, {"id": "KALICONT1", "titre": "Syntec"})

    def test_statistiques(self):
        r, faux = self._appeler([("/stats", lambda kw: FausseReponse(200, {"results": {"total_decisions": 3}}))],
                                "statistiques_jurisprudence", {"juridiction": "ca", "regrouper_par": "year,location"})
        self.assertEqual(faux.appels[-1][2]["params"]["keys"], ["year", "location"])
        self.assertEqual(r.data["results"]["total_decisions"], 3)

    def test_fiche_service_public_envoie_le_fonds(self):
        art = {"id": "LEGIARTI000032041571", "cid": "LEGIARTI000032041571", "num": "1240", "etat": "VIGUEUR",
               "texte": "Tout fait quelconque", "dateDebut": 0, "dateFin": 32472144000000}
        r, faux = self._appeler([
            ("/list/code", lambda kw: FausseReponse(200, self.CODES)),
            ("getArticleWithIdAndNum", lambda kw: FausseReponse(200, {"article": art})),
            ("relatedLinksArticle", lambda kw: FausseReponse(200, {"liens": []})),
            ("servicePublicLinksArticle", lambda kw: FausseReponse(200, {"liensSP": {}})),
        ], "citations_article", {"code": "Code civil", "numero": "1240"})
        self.assertFalse(r.is_error, r.content)
        corps = [a[2]["json"] for a in faux.appels if "servicePublicLinksArticle" in a[1]][-1]
        self.assertEqual(corps, {"articleCid": "LEGIARTI000032041571", "fond": "LEGI"})
        self.assertIn("fiches_service_public", r.data)

    def test_versions_article_numeros(self):
        art = {"id": "LEGIARTI000032041571", "cid": "LEGIARTI000032041571", "num": "1240", "etat": "VIGUEUR",
               "textTitles": [{"cid": "LEGITEXT000006070721"}]}
        r, faux = self._appeler([
            ("getArticle", lambda kw: FausseReponse(200, {"article": art})),
            ("concordanceLinksArticle", lambda kw: FausseReponse(200, {"concordances": ["ancien 1382"]})),
            ("sameNumArticle", lambda kw: FausseReponse(200, {"articles": ["autre 1240"]})),
        ], "versions_article", {"article_id": "LEGIARTI000032041571", "numeros": True})
        self.assertFalse(r.is_error, r.content)
        self.assertIn("concordances", r.data)
        self.assertIn("meme_numero", r.data)

    def test_liens_article_n_existe_plus(self):
        r, _ = self._appeler([], "liens_article", {"article_id": "LEGIARTI000032041571"})
        self.assertTrue(r.is_error)

    def test_debat_sans_pdf_encode(self):
        brute = {"debat": {"id": "ANSETEXT1", "attachmentUrl": "AN_2024-004.pdf", "data": "JVBERi0=",
                           "attachment": {"content": "x" * 40000}}}
        r, faux = self._appeler([("/consult/debat", lambda kw: FausseReponse(200, brute))],
                                "consulter_legifrance", {"id": "AN_2024-004.pdf"})
        self.assertNotIn("data", r.data)
        self.assertEqual(len(r.data["texte"]), 30000)
        self.assertIn("avertissement", r.data)

    def test_consulter_reconnait_les_references(self):
        cas = [("JUSC1732516D", "getJoWithNor", {"nor": "JUSC1732516D"}),
               ("44599", "/consult/circulaire", {"id": "44599"}),
               ("JORFDOLE000046953287", "dossierLegislatif", {"id": "JORFDOLE000046953287"}),
               ("KALICONT000005635173", "/consult/kaliCont", {"id": "KALICONT000005635173"}),
               ("/eli/decret/2018/2/13/JUSC1732516D/jo/article_1", "getArticleWithIdEliOrAlias",
                {"idEliOrAlias": "/eli/decret/2018/2/13/JUSC1732516D/jo/article_1"}),
               ("MCN97020008A", "getCnilWithAncienId", {"ancienId": "MCN97020008A"})]
        for ref, chemin, corps in cas:
            r, faux = self._appeler([(chemin, lambda kw: FausseReponse(200, {"id": "X", "text": "t"}))],
                                    "consulter_legifrance", {"id": ref})
            self.assertFalse(r.is_error, (ref, r.content))
            self.assertIn(chemin, faux.appels[-1][1], ref)
            self.assertEqual(faux.appels[-1][2]["json"], corps, ref)

    def test_consulter_par_morceaux(self):
        doc = {"id": "LEGITEXT1", "title": "Code test", "sections": [
            {"title": "Titre", "articles": [{"num": str(i), "content": "y" * 500} for i in range(100)]}]}
        r, faux = self._appeler([("/consult/code", lambda kw: FausseReponse(200, doc)),
                                 ("/consult/", lambda kw: FausseReponse(200, doc))],
                                "consulter_legifrance", {"id": "LEGITEXT1", "debut": 0})
        self.assertFalse(r.is_error, r.content)
        d = json.loads(r.content[0].text)
        self.assertEqual((d["debut"], d["titre"]), (0, "Code test"))
        self.assertTrue(d["texte"].startswith("## Code test"))
        self.assertIsNotNone(d["suite"])

    def test_options_recherche(self):
        r, _ = self._appeler([], "options_recherche", {"base": "judilibre"})
        d = json.loads(r.content[0].text)
        self.assertEqual(set(d), {"judilibre"})
        self.assertIn("civ1", d["judilibre"]["chambres"])
        r, _ = self._appeler([], "options_recherche", {})
        legi = json.loads(r.content[0].text)["legifrance"]
        self.assertIn("CETAT", legi["fonds"])
        self.assertIn("CASSATION_FORMATION", legi["par_fonds"]["JURI"]["filtres"])
        self.assertEqual(legi["par_fonds"]["CODE_ETAT"]["tris"], ["PERTINENCE"])
        self.assertTrue(self._appeler([], "options_recherche", {"base": "cnil"})[0].is_error)

    def test_recherche_tri_et_filtres(self):
        reponse = {"totalResultNumber": 0, "results": [],
                   "facets": [{"facetElem": "CASSATION_FORMATION", "values": {"CHAMBRE_SOCIALE": 12, "X": 0}}]}
        r, faux = self._appeler([("/search", lambda kw: FausseReponse(200, reponse))], "rechercher_legifrance",
                                {"recherche": "bail", "fond": "JURI", "tri": "DATE_PUBLI_DESC",
                                 "filtres": {"CASSATION_FORMATION": ["CHAMBRE_SOCIALE"]}, "voir_filtres": True})
        self.assertFalse(r.is_error, r.content)
        corps = faux.appels[-1][2]["json"]["recherche"]
        self.assertEqual(corps["sort"], "DATE_DESC")
        self.assertIn({"facette": "CASSATION_FORMATION", "valeurs": ["CHAMBRE_SOCIALE"],
                       "multiValeurs": {"CHAMBRE_SOCIALE": []}}, corps["filtres"])
        d = json.loads(r.content[0].text)
        self.assertEqual(d["valeurs_des_filtres"], {"CASSATION_FORMATION": {"CHAMBRE_SOCIALE": 12}})
        self.assertIn("converti", d["avertissements"][0])

    def test_recherche_filtre_inconnu_refuse_sans_appel(self):
        r, faux = self._appeler([], "rechercher_legifrance",
                                {"recherche": "bail", "fond": "CETAT", "filtres": {"BIDON": ["X"]}})
        self.assertTrue(r.is_error)
        self.assertEqual(faux.urls(), [])

    def test_joker(self):
        r, faux = self._appeler([("/list/bodmr", lambda kw: FausseReponse(200, {"results": [{"id": "A"}]}))],
                                "appel_legifrance", {"fonction": "list/bodmr", "corps": {"pageNumber": 1}})
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(faux.appels[-1][0], "POST")
        self.assertEqual(faux.appels[-1][2]["json"], {"pageNumber": 1})
        r, faux = self._appeler([("/chrono/textCid/", lambda kw: FausseReponse(200, {"ok": True}))],
                                "appel_legifrance", {"fonction": "/chrono/textCid/LEGITEXT000006070721"})
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(faux.appels[-1][0], "GET")
        for interdit in ("/oauth/token", "/chrono/textCid/../x", "/consult/../list/code"):
            r, faux = self._appeler([], "appel_legifrance", {"fonction": interdit})
            self.assertTrue(r.is_error, interdit)
            self.assertEqual(faux.urls(), [])

    def test_export_judilibre(self):
        suite = "date_start=2020-01-01&batch_size=2&searchAfter=0%26123%26abc"
        rep_scan = {"total": 5, "next_batch": suite,
                    "results": [{"id": "a" * 24, "decision_date": "2020-01-02", "files": []}]}
        r, faux = self._appeler([("/scan", lambda kw: FausseReponse(200, rep_scan))], "export_judilibre",
                                {"depuis": "2020-01-01", "chambre": "soc", "nombre": 2})
        self.assertFalse(r.is_error, r.content)
        params = faux.appels[-1][2]["params"]
        self.assertEqual(params["date_type"], "creation")
        self.assertNotIn("chamber", params)  # ignoré par /scan : tri fait localement
        self.assertEqual(params["batch_size"], 1000)
        d = json.loads(r.content[0].text)
        self.assertEqual(d["suite"], "0&123&abc")
        self.assertEqual(d["decisions"], [])  # la décision simulée n'a pas de chambre « soc »
        self.assertIn("avertissement", d)
        r, faux = self._appeler([("/scan", lambda kw: FausseReponse(200, {"total": 5, "results": []}))],
                                "export_judilibre", {"suite": "0&123&abc"})
        self.assertEqual(faux.appels[-1][2]["params"]["searchAfter"], "0&123&abc")
        self.assertIsNone(json.loads(r.content[0].text)["suite"])

    def test_carnet_difficultes(self):
        r, _ = self._appeler([], "carnet_difficultes", {"action": "noter", "outil": "rechercher_legifrance",
                                                        "probleme": "tri ignoré, jeton: abc123 et cle " + "Z" * 40})
        self.assertFalse(r.is_error, r.content)
        r, _ = self._appeler([], "carnet_difficultes", {"outil": "rechercher_legifrance"})
        note = json.loads(r.content[0].text)["difficultes"][0]
        self.assertIn("tri ignoré", note["probleme"])
        self.assertNotIn("abc123", note["probleme"])
        self.assertNotIn("Z" * 40, note["probleme"])
        self.assertTrue(self._appeler([], "carnet_difficultes", {"action": "noter"})[0].is_error)

    def test_convention_liste_par_titre(self):
        r, faux = self._appeler([("/list/conventions", lambda kw: FausseReponse(200, {"results": []}))],
                                "convention_collective", {"titre": "bureaux d'études"})
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(faux.appels[-1][2]["json"]["titre"], "bureaux d'études")

    def test_journal_officiel_deux_usages(self):
        r, faux = self._appeler([("lastNJo", lambda kw: FausseReponse(200, {"containers": []}))],
                                "journal_officiel", {"nombre": 3})
        self.assertEqual(faux.appels[-1][2]["json"], {"nbElement": 3})
        r, faux = self._appeler([("jorfCont", lambda kw: FausseReponse(200, {"items": []}))],
                                "journal_officiel", {"jo_id": "JORFCONT1"})
        self.assertEqual(faux.appels[-1][2]["json"]["id"], "JORFCONT1")

    def test_dossiers_legislature_en_cours(self):
        legis = {"legislatures": [{"id": "16", "dateDebut": 1655856000000, "dateFin": 1717891200000},
                                  {"id": "17", "dateDebut": 1721260800000, "dateFin": 32472144000000}]}
        r, faux = self._appeler([("/list/legislatures", lambda kw: FausseReponse(200, legis)),
                                 ("dossiersLegislatifs", lambda kw: FausseReponse(200, {"results": []}))],
                                "lister_dossiers_legislatifs", {})
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(r.data["legislature"], 17)
        self.assertEqual(faux.appels[-1][2]["json"]["legislatureId"], 17)

    def test_decision_par_numero_de_pourvoi(self):
        trouve = {"results": [{"id": "a" * 24, "number": "21-19.900", "ecli": "E"}]}
        decision = {"id": "a" * 24, "number": "21-19.900", "text": "texte", "files": [
            {"type": "prep_avis", "name": "avis.pdf", "url": "u"}]}
        r, faux = self._appeler([("/search", lambda kw: FausseReponse(200, trouve)),
                                 ("/decision", lambda kw: FausseReponse(200, decision))],
                                "consulter_decision_judilibre", {"decision_id": "2119900", "documents_seulement": True})
        self.assertFalse(r.is_error, r.content)
        recherche = [a for a in faux.appels if a[1].endswith("/search")][0]
        self.assertEqual(recherche[2]["params"]["query"], "21-19.900")
        self.assertEqual(r.data["documents"][0]["type"], "Avis de l'avocat général")

    def test_nombre_outils(self):
        async def go():
            async with self.Client(self.mod.mcp) as c:
                return await c.list_tools()
        self.assertEqual(len(asyncio.run(go())), 44)


class TestComplements(unittest.TestCase):
    def test_trouver_element_dans_arbre(self):
        from outils_communs import trouver as _trouver
        arbre = {"sections": [{"id": "S1", "articles": [{"id": "A1", "num": "3"}]}]}
        self.assertEqual(_trouver(arbre, "A1")["num"], "3")
        self.assertIsNone(_trouver(arbre, "A9"))

    def test_intervalle_bocc(self):
        from outils_complements import date_fr, _sans_mark
        self.assertEqual(date_fr("2026-01-31"), "31/01/2026")
        self.assertEqual(_sans_mark({"a": ["<mark>bail</mark>"]}), {"a": ["bail"]})

    def test_numeros_judilibre(self):
        from outils_judilibre import _numero, documents
        self.assertEqual(_numero("2119900"), "21-19.900")
        self.assertEqual(_numero("21 19 900"), "21-19.900")
        self.assertEqual(_numero("14/04722"), "14/04722")
        self.assertEqual(_numero("ECLI:FR:CCASS:2022:C300735"), "ECLI:FR:CCASS:2022:C300735")
        docs = documents([{"type": "prep_avis", "name": "a.pdf", "url": "u"}])
        self.assertEqual(docs, [{"type": "Avis de l'avocat général", "nom": "a.pdf", "lien": "u"}])

    def test_lien_pdf_bocc(self):
        from outils_complements import _ajouter_lien_pdf
        t = {"fileName": "boc_20260043_0000_0012.pdf"}
        _ajouter_lien_pdf(t, False)
        self.assertEqual(t["lien_pdf"], "https://www.legifrance.gouv.fr/download/pdf/bocc"
                         "?id=boc_20260043_0000_0012.pdf&isForGlobalBocc=false")
        g = {"fileName": "boc_20260043_0001_p000.pdf"}
        _ajouter_lien_pdf(g, True)
        self.assertTrue(g["lien_pdf"].endswith("isForGlobalBocc=true"))
        vide = {}
        _ajouter_lien_pdf(vide, False)
        _ajouter_lien_pdf(None, False)
        self.assertEqual(vide, {})

    def test_section_jo(self):
        """consulter() d'une section JORFSCTA garde seulement la section demandée."""
        import api_legifrance

        class Rep:
            def json(self):
                return {"cid": "JORFTEXT1", "title": "Ordonnance", "sections": [
                    {"id": "JORFSCTA1", "title": "Titre I", "sections": [
                        {"id": "JORFSCTA2", "title": "Chapitre 1", "articles": [{"id": "JORFARTI9"}]}]}]}

        api = api_legifrance.LegifranceAPI.__new__(api_legifrance.LegifranceAPI)
        api.api_url = "x"
        api._requete = lambda *a, **k: Rep()
        r = api.consulter("JORFSCTA2", clean=False)
        self.assertEqual(r["texte"]["cid"], "JORFTEXT1")
        self.assertEqual(r["section"]["title"], "Chapitre 1")
        self.assertNotIn("remarque", r)


if __name__ == "__main__":
    unittest.main()
