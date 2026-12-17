# -*- coding: utf-8 -*-
"""Tests des outils : test de fumée sur les 44 outils, validations des paramètres et formats d'erreur (hors ligne)."""

import asyncio
import json
import os
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import test_hors_ligne as base  # noqa: E402
from test_hors_ligne import Faux, FausseReponse, remise_a_zero, piste_http  # noqa: E402
from api_legifrance import LegifranceAPI  # noqa: E402
import api_eurlex  # noqa: E402
import outils_avances  # noqa: E402
import outils_consultation  # noqa: E402
import outils_ue  # noqa: E402
from fastmcp.exceptions import ToolError  # noqa: E402


CODES_COURT = {"results": [{"id": "LEGITEXT000006070721", "titre": "Code civil", "etat": "VIGUEUR"}]}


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


class FluxFaux:
    """Réponse en flux : compte les morceaux réellement lus."""

    status_code = 200
    headers: dict = {}
    encoding = "utf-8"

    def __init__(self, morceaux):
        self.morceaux, self.lus, self.fermee = morceaux, 0, False

    def iter_content(self, chunk_size=1):
        for m in self.morceaux:
            self.lus += 1
            yield m

    def close(self):
        self.fermee = True


ID_DECISION = "0123456789abcdef01234567"


ID_ARTICLE = "LEGIARTI000006419280"


ID_TEXTE = "LEGITEXT000006070721"


ARGUMENTS_FUMEE = {
    "options_recherche": {},
    "rechercher_legifrance": {"recherche": "bail"},
    "consulter_legifrance": {"id": ID_ARTICLE},
    "article_de_code": {"code": "Code civil", "numero": "1240"},
    "etat_quota_piste": {},
    "dossier": {"action": "voir"},
    "obtenir_taxonomie_judilibre": {"taxonomy_id": "theme"},
    "rechercher_jurisprudence_judilibre": {"recherche": "vice caché"},
    "consulter_decision_judilibre": {"decision_id": ID_DECISION},
    "versions_article": {"article_id": ID_ARTICLE},
    "verifier_citations": {"texte": "Selon l'article 1240 du Code civil."},
    "article_et_jurisprudence": {"code": "Code civil", "numero": "1240"},
    "statistiques_jurisprudence": {},
    "chaine_decisions": {"decision_id": ID_DECISION},
    "lister_codes": {},
    "plan_texte": {"texte_id": ID_TEXTE},
    "chronologie_texte": {"texte_id": ID_TEXTE},
    "lister_lois_et_decrets": {},
    "lister_documents_administratifs": {"annees": "2024"},
    "suggestions_legifrance": {"texte": "bail"},
    "convention_collective": {"idcc": "1486"},
    "journal_officiel": {},
    "lister_dossiers_legislatifs": {},
    "lister_debats_parlementaires": {"du": "2025-01-01", "au": "2025-01-31"},
    "lister_questions_ecrites": {"du": "2025-01-01", "au": "2025-01-31"},
    "version_texte_a_date": {"texte_id": ID_TEXTE, "date": "2024-01-01"},
    "bulletins_conventions_collectives": {},
    "accords_entreprise": {"entreprise": "Renault"},
    "tables_annuelles": {"annee_fin": 2016},
    "dates_sans_journal_officiel": {"annee": 2024},
    "plan_classement_jurisprudence": {},
    "veille_jurisprudence": {"depuis": "2025-01-01"},
    "historique_publications_judilibre": {"depuis": "2025-01-01"},
    "appel_legifrance": {"fonction": "/list/legislatures"},
    "export_judilibre": {},
    "carnet_difficultes": {"action": "lire"},
    "texte_ue": {"reference": "32016R0679"},
    "texte_ue_a_date": {"reference": "32016R0679", "date": "2020-01-01"},
    "rechercher_droit_ue": {"mots": "protection données", "annees": 1},
    "jurisprudence_cjue": {"reference": "C-311/18"},
    "arrets_sur_texte_ue": {"reference": "32016R0679", "relations": "interprete"},
    "liens_texte_ue": {"reference": "32016R0679", "relations": "modifie_par"},
    "transposition_directive": {"reference": "32019L0790"},
    "citations_article": {"code": "Code civil", "numero": "1240"},
}


MOTS_INTERDITS = ("Error calling tool", "AttributeError", "KeyError", "TypeError", "NoneType", "IndexError")


class ReponseNulle(FausseReponse):
    """Réponse 200 dont le corps JSON vaut null."""

    def __init__(self):
        super().__init__(200, {})
        self.text = "null"


def _client_mcp():
    import logging
    logging.disable(logging.CRITICAL)
    import droit_fr_mcp
    from fastmcp import Client
    return droit_fr_mcp, Client


class TestEurlex(BaseDivers):
    def test_21_texte_lu_en_flux_et_arrete_au_plafond(self):
        flux = FluxFaux([b"x" * 10] * 100)
        recu = {}

        def faux(methode, url, **kw):
            recu.update(kw)
            return flux

        with mock.patch.object(api_eurlex.requests, "request", faux), \
                mock.patch.object(api_eurlex, "TAILLE_MAX_TEXTE", 35):
            with self.assertRaises(ToolError) as e:
                api_eurlex.texte_integral("32016R0679")
        self.assertTrue(recu.get("stream"))
        self.assertEqual(str(e.exception), "Ce texte est trop volumineux pour être chargé en entier.")
        self.assertEqual(flux.lus, 4)  # arrêt dès le dépassement, sans tout lire
        self.assertTrue(flux.fermee)

    def test_21_texte_en_flux_sous_le_plafond(self):
        flux = FluxFaux(["<html><body><p>Bonjour ".encode(), "le monde</p></body></html>".encode()])
        with mock.patch.object(api_eurlex.requests, "request", lambda m, u, **kw: flux):
            self.assertIn("Bonjour le monde", api_eurlex.texte_integral("32016R0679"))

    def test_22_pas_de_pause_apres_le_dernier_essai(self):
        pauses = []

        def echec(*a, **kw):
            raise api_eurlex.requests.ConnectionError("x")

        with mock.patch.object(api_eurlex.requests, "request", echec), \
                mock.patch.object(api_eurlex.time, "sleep", pauses.append), \
                mock.patch.object(api_eurlex, "ESPACEMENT", 0):
            with self.assertRaises(ToolError):
                api_eurlex._envoyer("https://exemple.invalid/")
        self.assertEqual(len(pauses), api_eurlex.ESSAIS - 1)

    def test_22_pas_de_pause_apres_le_dernier_essai_satur(self):
        pauses = []
        with mock.patch.object(api_eurlex.requests, "request", lambda *a, **kw: FausseReponse(503, {})), \
                mock.patch.object(api_eurlex.time, "sleep", pauses.append), \
                mock.patch.object(api_eurlex, "ESPACEMENT", 0):
            with self.assertRaises(ToolError):
                api_eurlex._envoyer("https://exemple.invalid/")
        self.assertEqual(len(pauses), api_eurlex.ESSAIS - 1)

    def test_23_memoire_protegee_par_un_verrou(self):
        self.assertTrue(hasattr(api_eurlex._verrou_memoire, "acquire"))

        def ecrire(debut):
            for i in range(300):
                api_eurlex._au_cache(("k", debut, i), i)
                api_eurlex._du_cache(("k", debut, i))

        fils = [threading.Thread(target=ecrire, args=(n,)) for n in range(6)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        self.assertLessEqual(len(api_eurlex._memoire), api_eurlex.MEMOIRE_MAX)


class TestLegifrance(BaseDivers):
    def test_25_meme_enveloppe_d_erreur_pour_legiarti_date_et_jorfscta(self):
        api = LegifranceAPI()
        for ident, date in (("LEGIARTI000006419280", "2020-01-01"), ("JORFSCTA000000000001", None)):
            faux = Faux([("legifrance", lambda kw: FausseReponse(403, {"m": "non"}))])
            with mock.patch.object(piste_http.requests, "request", faux):
                with self.assertRaises(piste_http.ErreurApi) as e:
                    api.consulter(ident, date_version=date)
            self.assertIn("Erreur lors de la récupération de l'article", str(e.exception))
            self.assertEqual(e.exception.statut, 403)

    def test_28_kaliarti_brut_extrait_l_element(self):
        convention = {"id": "KALICONT1", "title": "Convention X", "jurisState": "VIGUEUR",
                      "sections": [{"id": "KALISCTA9", "title": "Autre", "articles": [{"id": "KALIARTI9"}]},
                                   {"id": "KALISCTA1", "articles": [{"id": "KALIARTI1", "content": "Texte"}]}]}
        appel = lambda chemin, corps=None, methode="POST": convention  # noqa: E731
        brut = outils_consultation.consulter_reference(appel, "KALIARTI1", True)
        self.assertEqual(brut["element"]["id"], "KALIARTI1")
        self.assertEqual(brut["convention"], "Convention X")
        self.assertNotIn("sections", brut)
        normal = outils_consultation.consulter_reference(appel, "KALIARTI1", False)
        self.assertEqual(normal["element"]["id"], "KALIARTI1")
        # autres identifiants : réponse brute inchangée
        self.assertIs(outils_consultation.consulter_reference(lambda *a, **k: convention, "KALICONT1", True),
                      convention)


class TestJournal(BaseDivers):
    def test_29_journal_sans_message_d_exception(self):
        secret = "MESSAGE-SECRET-123"
        with mock.patch.object(self.mod, "judilibreapi") as j, mock.patch.object(self.mod.logger, "error") as log:
            j.taxonomie.side_effect = RuntimeError(secret)
            r, _ = self.appeler([], "obtenir_taxonomie_judilibre", {"taxonomy_id": "theme"})
            j.rechercher.side_effect = RuntimeError(secret)
            self.appeler([], "rechercher_jurisprudence_judilibre", {"recherche": "bail"})
        self.assertTrue(log.called)
        for appel in log.call_args_list:
            self.assertNotIn(secret, " ".join(str(a) for a in appel.args))
            self.assertIn("RuntimeError", " ".join(str(a) for a in appel.args))

    def test_29_journal_des_aides_sans_message(self):
        import outils_plus
        secret = "MESSAGE-SECRET-456"
        journal = mock.Mock()

        class Api:
            def appel(self, *a, **k):
                raise RuntimeError(secret)

            def rechercher(self, **k):
                raise RuntimeError(secret)

        aides = outils_plus.creer_aides(lambda: Api(), lambda: None, journal)
        with self.assertRaises(ToolError):
            aides.appel("/x", {})
        with self.assertRaises(ToolError):
            aides.legi_rechercher(query="x")
        self.assertEqual(journal.error.call_count, 2)
        for appel in journal.error.call_args_list:
            self.assertNotIn(secret, " ".join(str(a) for a in appel.args))
            self.assertIn("RuntimeError", " ".join(str(a) for a in appel.args))


class TestUe(BaseDivers):
    def test_33_34_code_inutile_supprime(self):
        import inspect
        self.assertNotIn("del premier", inspect.getsource(outils_ue))
        self.assertNotIn('.replace("arret", "arret")', inspect.getsource(outils_ue))

    def test_35_mot_vide_apres_echappement(self):
        self.assertEqual(outils_ue._mots("\\\\ bail"), ["bail"])
        with self.assertRaises(ToolError):
            outils_ue._mots("\\\\ \\\\")

    def _texte_douze_actes(self):
        return " ".join(f"règlement (UE) 20{10 + i}/{100 + i}" for i in range(12))

    def test_36_remarque_quand_la_liste_est_coupee(self):
        texte = self._texte_douze_actes()
        self.assertEqual(len(outils_ue.references_ue(texte)), outils_ue.MAX_REFS_UE)
        self.assertIn("10 premières", outils_ue.remarque_references_coupees(texte))
        self.assertIsNone(outils_ue.remarque_references_coupees("règlement (UE) 2016/679"))

    def test_36_verifier_citations_signale_la_coupure(self):
        faux = [("/list/code", lambda kw: FausseReponse(200, CODES_COURT)),
                ("sparql", lambda kw: FausseReponse(200, {"results": {"bindings": []}}))]
        r, _ = self.appeler(faux, "verifier_citations", {"texte": self._texte_douze_actes()})
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(len(r.data["references_ue"]), 10)
        self.assertIn("references_ue_remarque", r.data)

    def test_37_erreur_ue_non_cachee(self):
        faux = [("/list/code", lambda kw: FausseReponse(200, CODES_COURT))]
        with mock.patch.object(outils_ue, "references_ue", side_effect=RuntimeError("boum")):
            r, _ = self.appeler(faux, "verifier_citations", {"texte": "Aucune citation ici."})
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(r.data["references_ue_statut"], "non vérifié : RuntimeError")
        self.assertEqual(r.data["citations_trouvees"], 0)


class TestFumee(unittest.TestCase):
    """Appelle les 44 outils avec une réponse vide ou null : jamais d'exception brute."""

    @classmethod
    def setUpClass(cls):
        cls.mod, cls.Client = _client_mcp()

    def setUp(self):
        remise_a_zero()

    def _noms(self):
        async def go():
            async with self.Client(self.mod.mcp) as c:
                return {t.name for t in await c.list_tools()}
        return asyncio.run(go())

    def test_arguments_couvrent_les_outils(self):
        self.assertEqual(set(ARGUMENTS_FUMEE), self._noms())

    def _passe(self, fabrique):
        faux = Faux([("", lambda kw: fabrique())])

        async def go():
            sortie = {}
            async with self.Client(self.mod.mcp) as c:
                for nom, args in ARGUMENTS_FUMEE.items():
                    remise_a_zero()
                    r = await c.call_tool(nom, args, raise_on_error=False)
                    sortie[nom] = (r.is_error, " ".join(getattr(x, "text", "") or "" for x in r.content))
            return sortie

        with mock.patch.object(piste_http.requests, "request", faux):
            return asyncio.run(go())

    def _verifier(self, resultats):
        fautes = [f"{nom} : {texte[:200]}" for nom, (erreur, texte) in resultats.items()
                  if erreur and any(mot in texte for mot in MOTS_INTERDITS)]
        self.assertEqual(fautes, [])

    def test_reponse_vide(self):
        self._verifier(self._passe(lambda: FausseReponse(200, {})))

    def test_reponse_null(self):
        self._verifier(self._passe(ReponseNulle))


class TestValidationEtErreurs(unittest.TestCase):
    """Dates obligatoires, format d'erreur commun, validation avant tout appel."""

    @classmethod
    def setUpClass(cls):
        cls.mod, cls.Client = _client_mcp()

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

    def _texte(self, r):
        return " ".join(getattr(x, "text", "") or "" for x in r.content)

    def test_dates_vides_du_parlement(self):
        for outil in ("lister_debats_parlementaires", "lister_questions_ecrites"):
            for args in ({"du": "", "au": "2025-01-31"}, {"du": "2025-01-01", "au": "  "}):
                r, faux = self._appeler([("", lambda kw: FausseReponse(200, {}))], outil, args)
                self.assertTrue(r.is_error, outil)
                self.assertIn("AAAA-MM-JJ", self._texte(r))
                self.assertEqual(faux.urls(), [])

    def test_date_fr_tolerante(self):
        from outils_communs import date_fr
        self.assertIsNone(date_fr(None))
        self.assertIsNone(date_fr(""))
        self.assertEqual(date_fr("2025-01-31"), "31/01/2025")

    def test_accords_entreprise_erreur_au_format_commun(self):
        r, faux = self._appeler([
            ("/suggest/acco", lambda kw: FausseReponse(200, {"results": []})),
            ("/search", lambda kw: FausseReponse(500, {"m": "panne"})),
        ], "accords_entreprise", {"entreprise": "Renault"})
        self.assertTrue(r.is_error)
        self.assertTrue(self._texte(r).startswith("Erreur Légifrance"), self._texte(r))

    def test_partie_inconnue_sans_appel(self):
        r, faux = self._appeler([("", lambda kw: FausseReponse(200, {}))],
                                "consulter_decision_judilibre",
                                {"decision_id": ID_DECISION, "parties": "conclusion"})
        self.assertTrue(r.is_error)
        self.assertIn("Partie(s) inconnue(s)", self._texte(r))
        self.assertEqual(faux.urls(), [])
        # Même chose avec un numéro de pourvoi (qui coûterait une recherche).
        r, faux = self._appeler([("", lambda kw: FausseReponse(200, {}))],
                                "consulter_decision_judilibre",
                                {"decision_id": "21-19.900", "parties": "motivations,conclusion"})
        self.assertTrue(r.is_error)
        self.assertEqual(faux.urls(), [])


class TestErreursEtGardes(unittest.TestCase):
    """ErreurApi (statut conservé), carnet atomique, identifiants de texte, valeurs par défaut."""

    @classmethod
    def setUpClass(cls):
        cls.mod, cls.Client = _client_mcp()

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

    def test_quota_429_conserve_le_statut(self):
        faux = Faux([("judilibre", lambda kw: FausseReponse(429, {"m": "quota"}, {"Retry-After": "3600"}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            with self.assertRaises(piste_http.ErreurApi) as e:
                base.JudilibreAPI().rechercher(query="bail")
        self.assertEqual(e.exception.statut, 429)
        self.assertIn("429", str(e.exception))

    def test_verifier_citations_quota(self):
        r, _ = self._appeler([
            ("/list/code", lambda kw: FausseReponse(200, base.TestOutilsPlus.CODES)),
            ("getArticleWithIdAndNum", lambda kw: FausseReponse(429, {"m": "quota"}, {"Retry-After": "60"})),
        ], "verifier_citations", {"texte": "Selon l'article 1240 du Code civil."})
        self.assertFalse(r.is_error, r.content)
        self.assertEqual(r.data["verifications"][0]["statut"], "non vérifié : quota Légifrance atteint")

    def test_erreur_de_parametre_non_prefixee(self):
        api = base.JudilibreAPI()
        with mock.patch.object(api, "_requete", side_effect=ValueError("paramètre invalide")):
            with self.assertRaises(ValueError) as e:
                api.rechercher(query="x")
        self.assertEqual(str(e.exception), "paramètre invalide")

    def test_jeton_sans_access_token(self):
        api = base.LegifranceAPI()
        with mock.patch.object(piste_http, "post",
                               lambda *a, **k: FausseReponse(200, {"autre": "VALEUR-SECRETE"})):
            with self.assertRaises(piste_http.ErreurApi) as e:
                api.obtenir_jeton()
        self.assertIn("sans access_token", str(e.exception))
        self.assertNotIn("VALEUR-SECRETE", str(e.exception))

    def test_carnet_atomique_et_borne(self):
        import outils_avances
        chemin = outils_avances._fichier_carnet()
        if os.path.exists(chemin):
            os.remove(chemin)
        try:
            for i in range(1005):
                outils_avances.noter("rechercher_legifrance", f"note {i}")
            with open(chemin, encoding="utf-8") as f:
                lignes = f.read().splitlines()
            self.assertEqual(len(lignes), 1000)
            self.assertEqual(json.loads(lignes[-1])["probleme"], "note 1004")
            self.assertFalse(os.path.exists(chemin + ".tmp"))
        finally:
            if os.path.exists(chemin):
                os.remove(chemin)

    def test_carnet_erreur_disque_en_toolerror(self):
        import outils_avances
        with mock.patch.object(outils_avances, "noter", side_effect=OSError("disque plein")):
            r, _ = self._appeler([], "carnet_difficultes",
                                 {"action": "noter", "outil": "x", "probleme": "y"})
        self.assertTrue(r.is_error)
        self.assertIn("Carnet illisible ou non modifiable", self._texte(r))

    def _texte(self, r):
        return " ".join(getattr(x, "text", "") or "" for x in r.content)

    def test_identifiants_de_chemin(self):
        for interdit in ("/chrono/textCid/..", "/chrono/textCid/."):
            r, faux = self._appeler([], "appel_legifrance", {"fonction": interdit})
            self.assertTrue(r.is_error, interdit)
            self.assertEqual(faux.urls(), [])
        for mauvais in ("../x", "LEGITEXT/../x", "a b", "   "):
            r, faux = self._appeler([("", lambda kw: FausseReponse(200, {}))],
                                    "chronologie_texte", {"texte_id": mauvais})
            self.assertTrue(r.is_error, mauvais)
            self.assertEqual(faux.urls(), [], mauvais)
        r, faux = self._appeler([("", lambda kw: FausseReponse(200, {}))], "plan_texte", {"texte_id": " "})
        self.assertTrue(r.is_error)
        self.assertEqual(faux.urls(), [])

    def test_compteur_refuse_une_colonne_inconnue(self):
        with self.assertRaises(ValueError):
            piste_http._compter("judilibre", "appels; DROP TABLE cache")

    def test_juridictions_par_defaut(self):
        faux = Faux([("judilibre", lambda kw: FausseReponse(200, {"total": 0}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            api = base.JudilibreAPI()
            api.rechercher(query="a", clean=False)
            api.rechercher(query="b", jurisdiction=["cc"], clean=False)
        envoyes = [kw["params"]["jurisdiction"] for _, u, kw in faux.appels if "oauth" not in u]
        self.assertEqual(envoyes, [["cc", "ca", "tj", "tcom"], ["cc"]])


class TestTablesLegifrance(unittest.TestCase):
    """Corps exact de la recherche (5 filtres) et table des préfixes de consultation."""

    def setUp(self):
        remise_a_zero()

    def test_recherche_avec_cinq_filtres(self):
        attendu = {"fond": "LODA_ETAT", "recherche": {
            "champs": [{"typeChamp": "ALL", "criteres": [
                {"valeur": "bail", "typeRecherche": "EXACTE", "operateur": "ET"}], "operateur": "ET"}],
            "filtres": [
                {"facette": "NATURE", "valeurs": ["LOI", "DECRET"], "multiValeurs": {"LOI": [], "DECRET": []}},
                {"facette": "NOR", "valeurs": ["X1"], "multiValeurs": {"X1": []}},
                {"facette": "NUM_TEXTE", "valeurs": ["12"], "multiValeurs": {"12": []}},
                {"facette": "DATE_SIGNATURE", "dates": {"start": "2020-01-01", "end": "2020-12-31"}},
                {"facette": "TEXT_LEGAL_STATUS", "valeurs": ["VIGUEUR"], "multiValeurs": {"VIGUEUR": []}},
                {"facette": "DATE_PUBLICATION", "dates": {"start": "2021-01-01", "end": "2021-06-30"}},
                {"facette": "ARTICLE_LEGAL_STATUS", "valeurs": ["VIGUEUR"]}],
            "pageNumber": 2, "pageSize": 50, "operateur": "OU", "sort": "PUBLICATION_DATE_ASC",
            "secondSort": "DATE_DESC", "typePagination": "DEFAUT", "fromAdvancedRecherche": True}}
        faux = Faux([("/search", lambda kw: FausseReponse(200, {"totalResultNumber": 0, "results": []}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            base.LegifranceAPI().rechercher(
                query="bail", fond="LODA_ETAT", search_type="EXACTE",
                filters={"NATURE": ["LOI", "DECRET"], "NOR": ["X1"], "NUM_TEXTE": ["12"],
                         "DATE_SIGNATURE": {"debut": "2020-01-01", "fin": "2020-12-31"},
                         "TEXT_LEGAL_STATUS": ["VIGUEUR"]},
                date_start="2021-01-01", date_end="2021-06-30", page_number=2, page_size=80,
                sort="PUBLICATION_DATE_ASC", operator="OU", advanced_search=True, clean=False)
        envoye = [kw["json"] for _, u, kw in faux.appels if "oauth" not in u][0]
        self.assertEqual(envoye, attendu)

    def test_consulter_prefixes(self):
        cas = {
            "LEGIARTI000006419292": ("/consult/getArticle", {"id": "LEGIARTI000006419292"}),
            "JORFARTI000001": ("/consult/getArticle", {"id": "JORFARTI000001"}),
            "KALIARTI000001": ("/consult/getArticle", {"id": "KALIARTI000001"}),
            "JURITEXT000007": ("/consult/juri", {"textId": "JURITEXT000007"}),
            "CETATEXT000007": ("/consult/juri", {"textId": "CETATEXT000007"}),
            "CONSTEXT000007": ("/consult/juri", {"textId": "CONSTEXT000007"}),
            "JUFITEXT000007": ("/consult/juri", {"textId": "JUFITEXT000007"}),
            "LEGISCTA000006": ("/consult/getSectionByCid", {"cid": "LEGISCTA000006"}),
            "CNILTEXT000001": ("/consult/cnil", {"textId": "CNILTEXT000001"}),
            "KALITEXT000001": ("/consult/kaliText", {"id": "KALITEXT000001"}),
            "ACCOTEXT000001": ("/consult/acco", {"id": "ACCOTEXT000001"}),
            "JORFTEXT000001": ("/consult/jorf", {"textCid": "JORFTEXT000001"}),
            "JORFCONT000001": ("/consult/jorf", {"textCid": "JORFCONT000001"}),
        }
        for ident, (chemin, corps) in cas.items():
            faux = Faux([("/consult/", lambda kw: FausseReponse(200, {"ok": 1}))])
            with mock.patch.object(piste_http.requests, "request", faux):
                base.LegifranceAPI().consulter(ident, clean=False)
            _, url, kw = [a for a in faux.appels if "oauth" not in a[1]][0]
            self.assertTrue(url.endswith(chemin), (ident, url))
            self.assertEqual(kw["json"], corps, ident)
        faux = Faux([("/consult/", lambda kw: FausseReponse(200, {"ok": 1}))])
        with mock.patch.object(piste_http.requests, "request", faux):
            base.LegifranceAPI().consulter("LEGITEXT000006070721", clean=False, date_version="2020-05-01")
        kw = [a for a in faux.appels if "oauth" not in a[1]][0][2]
        self.assertEqual(kw["json"], {"textId": "LEGITEXT000006070721", "date": "2020-05-01"})
        with self.assertRaises(ValueError):
            base.LegifranceAPI().consulter("XXXX1")


if __name__ == "__main__":
    unittest.main()
