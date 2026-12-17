# -*- coding: utf-8 -*-
"""Outils sur les articles : versions et numéros, citations, jurisprudence liée, statistiques et chaîne de décisions Judilibre."""

import difflib
import re
from typing import Any, Dict, List, Optional

from fastmcp.exceptions import ToolError

from datetime import date as _Jour
from nettoyage import ajouter_tous_liens, date_iso, sans_html
from piste_http import QuotaBloque, statut_de
from outils_communs import PORTEE_CITATION, liste as _liste, verifier_date as _date
from outils_plus import MAX_CITATIONS, extraire_citations, extraire_textes_numerotes, numero_visa, reponse

MAX_TEXTES = 5  # lois, ordonnances ou décrets vérifiés par appel


def enregistrer(mcp, aides) -> None:
    """Déclare les outils de ce module sur le serveur MCP."""
    legi, judi, appel = aides.legi, aides.judi, aides.appel
    article_brut, article_par_code, titres_codes = aides.article_brut, aides.article_par_code, aides.titres_codes
    legi_rechercher = aides.legi_rechercher

    # ------------------------------------------------------------------
    # Articles : versions, citations, vérification
    # ------------------------------------------------------------------

    @mcp.tool
    def versions_article(code: Optional[str] = None, numero: Optional[str] = None,
                         article_id: Optional[str] = None, date_avant: Optional[str] = None,
                         date_apres: Optional[str] = None, modifie_depuis: Optional[str] = None,
                         numeros: bool = False, brut: bool = False) -> Any:
        """
        Histoire d'un article. Quatre usages :
        - historique (défaut) : toutes les versions avec leur texte, état et dates.
          Désigner l'article par code + numero, ou par article_id (LEGIARTI).
        - comparaison (date_avant, et date_apres optionnelle) : le texte à deux dates et ce
          qui a changé, phrase par phrase (« - » = retiré, « + » = ajouté).
          Ex. versions_article(code="Code civil", numero="1240", date_avant="2015-01-01").
        - veille (modifie_depuis) : l'article a-t-il été modifié depuis cette date ?
        - numéros (numeros=True) : anciens et nouveaux numéros après une recodification (ex.
          ancien article 1382 du Code civil devenu 1240) et autres articles ayant porté le
          même numéro. Ex. versions_article(code="Code civil", numero="1240", numeros=True).

        Args:
            code: Nom du code (ex. « Code du travail »). Requis pour comparaison et veille.
            numero: Numéro de l'article (ex. « L. 1234-1 »). Requis pour comparaison et veille.
            article_id: Pour l'historique : identifiant LEGIARTI d'une version quelconque.
            date_avant: Comparaison : date AAAA-MM-JJ de la version ancienne.
            date_apres: Comparaison : date AAAA-MM-JJ de la version récente. Défaut : aujourd'hui.
            modifie_depuis: Veille : date AAAA-MM-JJ.
            numeros: True : anciens et nouveaux numéros de l'article (code + numero, ou article_id).
            brut: Historique : True pour la réponse complète de l'API.
        """
        par_code = bool(code and code.strip() and numero and numero.strip())
        if (date_avant or modifie_depuis) and not par_code:
            raise ToolError("Pour comparer ou surveiller, indiquer le code et le numéro de l'article.")

        if numeros:
            if article_id and article_id.strip():
                art = article_brut(article_id)
            elif par_code:
                art = article_par_code(code, numero)["article"]
            else:
                raise ToolError("Indiquer le code et le numéro de l'article, ou son identifiant LEGIARTI.")
            sortie: Dict[str, Any] = {"article": {"id": art.get("id"), "num": art.get("num"), "etat": art.get("etat")}}

            def essai(cle, fonction):
                try:
                    sortie[cle] = fonction()
                except ToolError as e:
                    sortie[cle] = f"indisponible : {e}"

            essai("concordances", lambda: appel("/consult/concordanceLinksArticle", {"articleId": art.get("id")}))
            texte_cid = art.get("cidTexte") or ((art.get("textTitles") or [{}])[0] or {}).get("cid")
            if texte_cid and art.get("num"):
                essai("meme_numero", lambda: appel("/consult/sameNumArticle", {
                    "articleCid": art.get("cid") or art.get("id"), "articleNum": art.get("num"),
                    "textCid": texte_cid, "date": _Jour.today().isoformat()}))
            return reponse(sortie, brut)

        if date_avant:
            d1 = _date(date_avant, "date_avant")
            d2 = _date(date_apres, "date_apres") or _Jour.today().isoformat()
            a = article_par_code(code, numero, d1)["article"]
            b = article_par_code(code, numero, d2)["article"]

            def phrases(t):
                t = sans_html(t, structure=False)
                return [p.strip() for p in re.split(r"(?<=[.;:])\s+", t) if p.strip()]

            ta, tb = a.get("texte") or a.get("texteHtml") or "", b.get("texte") or b.get("texteHtml") or ""
            diff = [l for l in difflib.ndiff(phrases(ta), phrases(tb)) if l[:1] in "+-"]
            version = lambda x: {"id": x.get("id"), "num": x.get("num"), "etat": x.get("etat"),
                                 "debut": date_iso(x.get("dateDebut")), "fin": date_iso(x.get("dateFin"))}
            return ajouter_tous_liens({
                "meme_version": a.get("id") == b.get("id"),
                "avant": {**version(a), "date": d1, "texte": " ".join(phrases(ta))},
                "apres": {**version(b), "date": d2, "texte": " ".join(phrases(tb))},
                "differences": diff or ["Aucune différence de texte."],
            })

        if modifie_depuis:
            d = _date(modifie_depuis, "modifie_depuis")
            r = article_par_code(code, numero)
            nouvelles = [v for v in r["toutes_les_versions"] if (v.get("debut") or "") > d]
            return ajouter_tous_liens({
                "code": r["code"],
                "article": r["article"].get("num"),
                "etat_actuel": r["article"].get("etat"),
                "modifie_depuis_le_" + d: bool(nouvelles),
                "versions_depuis": nouvelles,
                "toutes_les_versions": r["toutes_les_versions"],
                **({"remarque": r["remarque"]} if r.get("remarque") else {}),
            })

        if article_id and article_id.strip():
            art = article_brut(article_id)
        elif par_code:
            art = article_par_code(code, numero)["article"]
        else:
            raise ToolError("Indiquer le code et le numéro de l'article, ou son identifiant LEGIARTI.")
        cid = art.get("cid") or art.get("id")
        return reponse(appel("/consult/getArticleByCid", {"cid": cid}), brut)

    @mcp.tool
    def verifier_citations(texte: str) -> Any:
        """
        Vérifie les articles de code cités dans un texte (projet de conclusions, note, réponse
        d'un bot) : chaque « article X du code Y » existe-t-il, et est-il en vigueur aujourd'hui ?
        Reconnaît les noms complets des codes et des abréviations courantes (C. civ., C. trav.,
        CPC, CGI…). Au plus 15 citations vérifiées par appel. Vérifie aussi les actes de l'Union
        européenne (« règlement (UE) 2016/679 », « directive 2019/790 ») et les affaires de la
        CJUE (« C-311/18 ») : existent-ils dans EUR-Lex, en vigueur ou non.

        Args:
            texte: Le texte à contrôler.

        Returns:
            Pour chaque citation : statut (en vigueur / pas en vigueur aujourd'hui /
            introuvable / code non reconnu), état, dates et début du texte de l'article.
        """
        if not texte or not texte.strip():
            raise ToolError("Le texte à vérifier est vide.")
        return controler_citations(texte)

    def controler_citations(texte: str, code_defaut: Optional[str] = None) -> Dict[str, Any]:
        """Contrôle les articles de code, les actes européens et les lois, ordonnances ou décrets cités."""
        sortie = controle_articles(texte, code_defaut)
        textes = extraire_textes_numerotes(texte)
        if textes:
            sortie["textes_numerotes"] = verifier_textes_numerotes(textes)
            if sortie.get("remarque", "").startswith("Aucune référence"):
                sortie.pop("remarque")
        return sortie

    def verifier_textes_numerotes(textes: List[Dict[str, str]]) -> List[Dict[str, Any]]:
        """Cherche chaque loi, ordonnance ou décret dans Légifrance par son numéro : existe-t-il, est-il en vigueur ?
        Ne regarde pas l'article cité dans ce texte."""
        sortie: List[Dict[str, Any]] = []
        for i, t in enumerate(textes[:MAX_TEXTES]):
            ligne = dict(t)
            try:
                r = legi_rechercher(query=f"n° {t['numero']}", fond="LODA_DATE", field_type="TITLE",
                                    search_type="EXACTE", page_size=10)
                trouves = []
                for x in (r or {}).get("results") or []:
                    titre = re.sub(r"</?mark>", "", ((x.get("titles") or [{}])[0] or {}).get("title") or "")
                    if re.search(r"n°\s*" + re.escape(t["numero"]) + r"(?!\d)", titre):
                        trouves.append({k: v for k, v in {"intitule": titre[:200], "nature": x.get("nature"),
                                                          "etat": x.get("etat"), "id": x.get("id"),
                                                          "nor": x.get("nor")}.items() if v})
                if trouves:
                    ligne["statut"] = "existe dans Légifrance"
                    ligne["correspondances"] = trouves[:3]
                else:
                    ligne["statut"] = "non retrouvé dans Légifrance par ce numéro"
            except Exception as e:
                cause = e.__cause__ or e
                if (getattr(cause, "statut", None) or statut_de(cause)) == 429 or isinstance(cause, QuotaBloque) \
                        or "429" in str(e):
                    ligne["statut"] = "non vérifié : quota Légifrance atteint"
                    sortie.append(ligne)
                    sortie.extend({**x, "statut": "non vérifié : quota Légifrance atteint"} for x in textes[i + 1:MAX_TEXTES])
                    break
                ligne["statut"] = f"erreur : {str(e)[:150]}"
            ligne["portee"] = "Seule l'existence du texte est contrôlée, pas l'article qui y est cité."
            sortie.append(ligne)
        if len(textes) > MAX_TEXTES:
            sortie.append({"remarque": f"Seuls les {MAX_TEXTES} premiers textes ont été vérifiés."})
        return sortie

    def controle_articles(texte: str, code_defaut: Optional[str] = None) -> Dict[str, Any]:
        """Repère et vérifie les articles de code et les actes européens cités dans un texte."""
        citations = extraire_citations(texte, titres_codes())
        if code_defaut:
            for c in citations:
                if not c["code"] and not c.get("hors_code"):
                    c["code"] = code_defaut
                    c["code_deduit"] = "aucun code écrit : celui de l'article lui-même"
        suppl_ue: Dict[str, Any] = {}  # clés ajoutées pour les références européennes
        try:
            import outils_ue
            refs_ue = outils_ue.references_ue(texte)
            coupure = outils_ue.remarque_references_coupees(texte)
            if coupure:
                suppl_ue["references_ue_remarque"] = coupure
        except Exception as e:
            refs_ue = []
            suppl_ue["references_ue_statut"] = f"non vérifié : {type(e).__name__}"
        if not citations and not refs_ue:
            return {"citations_trouvees": 0,
                    "remarque": "Aucune référence de la forme « article X du code Y » repérée.", **suppl_ue}
        if not citations:
            return {"citations_trouvees": 0, "references_ue": outils_ue.verifier_references_ue(refs_ue),
                    **suppl_ue}
        resultats = []
        arret_quota = False
        for c in citations[:MAX_CITATIONS]:
            ligne = dict(c)
            if not c["code"]:
                ligne.pop("hors_code", None)
                ligne["statut"] = ("texte hors code (loi, décret…) : l'article cité à l'intérieur "
                                   "n'est pas vérifié (l'existence du texte l'est, voir textes_numerotes)" if c.get("hors_code")
                                   else "code non reconnu : préciser le nom exact du code")
                resultats.append(ligne)
                continue
            try:
                r = legi().article_de_code(c["code"], c["numero"], clean=False)
                a = r["article"]
                ligne.update({
                    "statut": "en vigueur" if a.get("etat") == "VIGUEUR" and not r.get("remarque")
                    else "pas en vigueur aujourd'hui",
                    "etat": a.get("etat"), "id": a.get("id"),
                    "debut": date_iso(a.get("dateDebut")), "fin": date_iso(a.get("dateFin")),
                    "debut_du_texte": sans_html(a.get("texte") or "", structure=False)[:200],
                })
            except Exception as e:
                msg = str(e)
                cause = e.__cause__ or e
                if (getattr(cause, "statut", None) or statut_de(cause)) == 429 or isinstance(cause, QuotaBloque):
                    ligne["statut"] = "non vérifié : quota Légifrance atteint"
                    resultats.append(ligne)
                    arret_quota = True
                    break
                ligne["statut"] = "introuvable" if "introuvable" in msg else f"erreur : {msg[:200]}"
            resultats.append(ligne)
        sortie = {"citations_trouvees": len(citations), "verifications": resultats}
        if len(citations) > MAX_CITATIONS:
            sortie["remarque"] = f"Seules les {MAX_CITATIONS} premières citations ont été vérifiées."
        if arret_quota:
            restantes = len(citations[:MAX_CITATIONS]) - len(resultats)
            note = (f"Vérification interrompue : quota Légifrance atteint ; {restantes + 1} citation(s) "
                    "au moins non vérifiée(s) (celle où l'arrêt s'est produit et les suivantes). "
                    "Voir etat_quota_piste pour l'heure de reprise.")
            sortie["remarque"] = (sortie["remarque"] + " " + note) if sortie.get("remarque") else note
        if refs_ue:
            sortie["references_ue"] = outils_ue.verifier_references_ue(refs_ue)
        sortie.update(suppl_ue)
        return sortie

    @mcp.tool
    def citations_article(code: str, numero: str) -> Any:
        """
        Les liens d'un article de code avec d'autres textes : ceux qu'il cite, français et
        européens (articles de code, lois, ordonnances, décrets, actes de l'Union), vérifiés
        (existent-ils, sont-ils en vigueur) ; ceux qui le citent (liste de Légifrance) ; et les
        fiches pratiques de service-public.fr qui renvoient vers lui. Ne dit jamais le lien (application, renvoi, transposition, modification) :
        un texte cité est seulement cité. Ne voit que ce qui est écrit dans l'article.

        Args:
            code: Nom du code (ex. « Code de la propriété intellectuelle »).
            numero: Numéro de l'article (ex. « L. 137-1 »).
        """
        if not code or not code.strip() or not numero or not numero.strip():
            raise ToolError("Indiquer le nom du code et le numéro de l'article.")
        a = article_par_code(code, numero)["article"]
        texte = " ".join(sans_html(a.get(k) or "", structure=False) for k in ("texte", "nota"))
        sortie: Dict[str, Any] = {
            "article": {"code": code, "numero": a.get("num") or numero, "etat": a.get("etat"), "id": a.get("id")},
            "cites_par_l_article": controler_citations(texte, code),
        }
        try:
            sortie["liens_legifrance"] = appel("/consult/relatedLinksArticle", {"articleId": a.get("id")})
        except ToolError as e:
            sortie["liens_legifrance"] = f"indisponible : {e}"
        try:
            sortie["fiches_service_public"] = appel("/consult/servicePublicLinksArticle",
                                                    {"articleCid": a.get("cid") or a.get("id"), "fond": "LEGI"})
        except ToolError as e:
            sortie["fiches_service_public"] = f"indisponible : {e}"
        sortie["portee"] = PORTEE_CITATION
        return sortie

    @mcp.tool
    def article_et_jurisprudence(code: str, numero: str, nombre: int = 10,
                                 publiees_seulement: bool = False) -> Any:
        """
        Un article de code et les arrêts de la Cour de cassation rendus à son visa
        (c'est-à-dire qui l'appliquent expressément), les plus récents d'abord.

        Args:
            code: Nom du code (ex. « Code civil »).
            numero: Numéro de l'article.
            nombre: Nombre d'arrêts (max 50). Défaut : 10
            publiees_seulement: True pour ne garder que les arrêts publiés au Bulletin.
        """
        if not code or not code.strip() or not numero or not numero.strip():
            raise ToolError("Indiquer le nom du code et le numéro de l'article.")
        r = article_par_code(code, numero)
        a = r["article"]
        num = a.get("num") or legi().normaliser_numero(numero)
        visa = f"article {numero_visa(num)} du {r['code'][:1].lower()}{r['code'][1:]}"
        try:
            j = judi().rechercher(
                query=visa, field=["visa"], operator="exact", jurisdiction=["cc"],
                publication=["b"] if publiees_seulement else None,
                sort="date", order="desc", page_size=max(1, min(nombre, 50)), clean=True,
            )
        except Exception as e:
            j = {"erreur": f"Judilibre : {e}"}
        return {
            "article": {"code": r["code"], "num": num, "etat": a.get("etat"), "id": a.get("id"),
                        "texte": sans_html(a.get("texte") or "", structure=False)},
            "visa_recherche": visa,
            "jurisprudence": j,
        }

    # ------------------------------------------------------------------
    # Judilibre
    # ------------------------------------------------------------------

    @mcp.tool
    def statistiques_jurisprudence(juridiction: Optional[str] = None, localisation: Optional[str] = None,
                                   regrouper_par: Optional[str] = None, date_debut: Optional[str] = None,
                                   date_fin: Optional[str] = None) -> Any:
        """
        Nombre de décisions disponibles dans Judilibre, éventuellement regroupées
        (par année, juridiction, siège…). Exemple : décisions des cours d'appel depuis 2025
        par siège : juridiction="ca", regrouper_par="location", date_debut="2025-01-01".

        Args:
            juridiction: cc, ca, tj ou tcom. Défaut : toutes.
            localisation: Code siège (ex. « ca_paris »).
            regrouper_par: Clés séparées par des virgules, ex. « year », « location »,
                « jurisdiction », « jurisdiction,year ».
            date_debut: AAAA-MM-JJ.
            date_fin: AAAA-MM-JJ.
        """
        params: Dict[str, Any] = {}
        if juridiction:
            params["jurisdiction"] = juridiction
        if localisation:
            params["location"] = localisation
        if regrouper_par:
            params["keys"] = _liste(regrouper_par)
        if date_debut:
            params["date_start"] = _date(date_debut, "date_debut")
        if date_fin:
            params["date_end"] = _date(date_fin, "date_fin")
        api = judi()
        try:
            return api.get_json("/stats", params=params)
        except Exception as e:
            raise ToolError(f"Erreur Judilibre : {e}")

    @mcp.tool
    def chaine_decisions(decision_id: str, profondeur: int = 5) -> Any:
        """
        Suit la chaîne d'une décision de justice : la décision attaquée (appel, cassation)
        en remontant, la décision suivante en descendant, et les rapprochements de jurisprudence.
        Exemple : un arrêt de la Cour de cassation donne l'arrêt de cour d'appel qu'il a
        cassé ou confirmé, puis le jugement de première instance si Judilibre le connaît.

        Args:
            decision_id: Identifiant Judilibre de la décision (champ « id » des résultats de recherche).
            profondeur: Nombre maximal de décisions à suivre dans chaque sens (1 à 10). Défaut : 5.

        Returns:
            La décision de départ, la liste « en_amont » (décisions attaquées, de la plus proche
            à la plus ancienne), la liste « en_aval » (décisions suivantes) et les rapprochements.
            Quand Judilibre ne donne pas l'identifiant d'une décision liée (cas fréquent pour les
            jugements et les décisions non publiées), elle est signalée avec ses références
            (juridiction, date, numéro de RG) mais ne peut pas être suivie plus loin.
        """
        if not decision_id or not decision_id.strip():
            raise ToolError("Indiquer l'identifiant Judilibre de la décision.")
        profondeur = max(1, min(int(profondeur), 10))
        api = judi()

        def lire(identifiant: str) -> Dict[str, Any]:
            try:
                return api.consulter(decision_id=identifiant, clean=False) or {}
            except Exception as e:
                raise ToolError(f"Erreur Judilibre : {e}")

        def fiche(d: Dict[str, Any]) -> Dict[str, Any]:
            return {k: v for k, v in {
                "id": d.get("id"), "ecli": d.get("ecli"), "juridiction": d.get("jurisdiction"),
                "chambre": d.get("chamber"), "date": date_iso(d.get("decision_date") or d.get("date")),
                "numero": d.get("number") or (d.get("numbers") or [None])[0],
                "solution": d.get("solution"), "titre": d.get("title"),
            }.items() if v}

        def lien(x: Any) -> Optional[Dict[str, Any]]:
            if not x:
                return None
            if isinstance(x, list):
                x = x[0] if x else None
            if not isinstance(x, dict):
                return None
            return {k: v for k, v in {
                "id": x.get("id"), "juridiction": x.get("jurisdiction") or x.get("title"),
                "chambre": x.get("chamber"), "date": date_iso(x.get("date")),
                "numero": x.get("number"), "solution": x.get("solution"),
            }.items() if v}

        depart = lire(decision_id.strip())
        sortie: Dict[str, Any] = {"decision": fiche(depart), "en_amont": [], "en_aval": []}
        sortie["rapprochements"] = [r.get("title") for r in (depart.get("rapprochements") or []) if r.get("title")]

        for sens, cle in (("en_amont", "contested"), ("en_aval", "forward")):
            courant, vus = depart, {depart.get("id")}
            for _ in range(profondeur):
                suivant = lien(courant.get(cle))
                if not suivant:
                    break
                sortie[sens].append(suivant)
                identifiant = suivant.get("id")
                if not identifiant or identifiant in vus:
                    if not identifiant:
                        suivant["remarque"] = "Identifiant non fourni par Judilibre : chaîne interrompue ici."
                    break
                vus.add(identifiant)
                try:
                    courant = lire(identifiant)
                except ToolError:
                    suivant["remarque"] = "Décision non lisible dans Judilibre : chaîne interrompue ici."
                    break
        return ajouter_tous_liens(sortie)
