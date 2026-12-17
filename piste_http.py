# -*- coding: utf-8 -*-
"""
Appels HTTP vers PISTE, conçus pour économiser le quota.

Tout l'état est gardé dans un petit fichier
SQLite sur le disque (dossier ~/.droit-fr-mcp, ou PISTE_ETAT_DIR), donc
PARTAGÉ entre tous les exemplaires du serveur (chaque client d'IA lance le sien) et conservé au redémarrage :

- mémoire : une réponse réussie est réutilisée pendant CACHE_SECONDES
  (jamais les réponses du serveur de jetons) ;
- dossiers : quand un dossier est ouvert (outil « dossier »), chaque réponse
  est aussi rangée dans ce dossier et y reste sans limite de temps, jusqu'à ce
  qu'on l'actualise ou le supprime ; le dossier ouvert reste ouvert après un
  redémarrage, pour tous les clients d'IA ;
- rythme : au plus un appel réseau toutes les INTERVALLE_SECONDES, tous bots
  confondus ;
- coupe-circuit : après un « quota atteint » (HTTP 429), plus aucun appel vers
  cette API jusqu'à l'heure de reprise annoncée par PISTE ; on répond tout de
  suite au bot au lieu de prolonger le blocage ;
- compteur : appels réseau, réponses tirées de la mémoire, erreurs et quotas
  atteints, par jour et par API ;
- délai maximum par requête, messages d'erreur explicites (code HTTP, cause
  probable, extrait de la réponse ; jamais les en-têtes ni le jeton) ;
- appel_authentifie() redemande un jeton une fois si PISTE répond 401 ;
- panne passagère (HTTP 502, 503, 504, coupure réseau) : jusqu'à 2 nouveaux
  essais après une courte pause (2 puis 5 secondes ; un seul si PISTE n'a pas
  répondu à temps). Jamais pour un quota atteint (429) ni une requête refusée.
"""

import hashlib
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime
from typing import Callable, Dict, Optional

import requests

DELAI_SECONDES = 30
CACHE_SECONDES = 3600
CACHE_MAX_ENTREES = 2000
INTERVALLE_SECONDES = 1.0
BLOCAGE_PAR_DEFAUT_SECONDES = 600  # si PISTE ne donne pas de Retry-After
# En-têtes de limitation gardés lors d'un 429 (pour savoir quelle limite a été atteinte)
EN_TETES_RETENUS = ("limit", "quota", "retry")
EN_TETES_INTERDITS = ("authorization", "cookie", "token", "secret", "key")
EN_TETES_MAX_NOMBRE = 10
EN_TETES_VALEUR_MAX = 100
CLE_EN_TETES = "en_tetes_429:"
PAUSES_AVANT_NOUVEL_ESSAI = (2, 5)  # secondes, une par nouvel essai
CODES_PASSAGERS = (502, 503, 504)

NOMS_API = {"legifrance": "Légifrance", "judilibre": "Judilibre", "jeton": "serveur de jetons PISTE"}

CAUSES = {
    400: "requête mal formée (paramètre invalide)",
    401: "identifiants refusés ou jeton expiré : vérifiez PISTE_CLIENT_ID et PISTE_CLIENT_SECRET",
    403: "accès refusé : l'application PISTE n'est probablement pas abonnée à cette API, "
         "ou ses conditions d'utilisation ne sont pas acceptées (https://piste.gouv.fr/)",
    404: "ressource introuvable (identifiant inexistant)",
    416: "au-delà de 10 000 résultats (limite de Judilibre) : resserrer les filtres, "
         "ou utiliser export_judilibre qui n'a pas cette limite",
    429: "quota de requêtes PISTE atteint pour cette application",
    500: "erreur interne du serveur PISTE",
    502: "PISTE indisponible (passerelle)",
    503: "PISTE indisponible (maintenance ou surcharge)",
    504: "PISTE n'a pas répondu à temps",
}


class PisteErreur(requests.exceptions.HTTPError):
    """Erreur HTTP PISTE avec un message lisible."""


class QuotaBloque(PisteErreur):
    """Appel refusé sans être envoyé : le coupe-circuit « quota atteint » (429) est actif."""

    statut = 429


class ErreurApi(Exception):
    """Erreur d'un client PISTE ; garde le code HTTP d'origine (statut) quand il existe."""

    def __init__(self, message: str, statut: Optional[int] = None):
        super().__init__(message)
        self.statut = statut


def statut_de(erreur: BaseException) -> Optional[int]:
    """Code HTTP porté par une erreur requests (None s'il n'y en a pas)."""
    code = getattr(getattr(erreur, "response", None), "status_code", None)
    return code if code is not None else getattr(erreur, "statut", None)  # QuotaBloque : pas de réponse


class ReponseMemoire:
    """Réponse relue depuis la mémoire : même usage qu'une réponse requests."""

    def __init__(self, status_code: int, text: str):
        self.status_code = status_code
        self.text = text
        self.headers: Dict[str, str] = {}
        self.depuis_memoire = True

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Stockage partagé
# ---------------------------------------------------------------------------

def _dossier_etat() -> str:
    dossier = os.environ.get("PISTE_ETAT_DIR") or os.path.join(
        os.path.expanduser("~"), ".droit-fr-mcp"
    )
    os.makedirs(dossier, mode=0o700, exist_ok=True)  # réservé à l'utilisateur (jeton)
    return dossier


_schema_pret: set = set()  # chemins complets des bases dont les tables existent déjà


def _connexion() -> sqlite3.Connection:
    chemin = os.path.join(_dossier_etat(), "piste.sqlite3")
    # Tables créées une seule fois par processus et par fichier (et recréées si le
    # fichier a été supprimé). La connexion reste, elle, ouverte puis refermée à chaque
    # usage : voulu, pour ne laisser aucun fichier verrouillé sous Windows.
    schema_pret = chemin in _schema_pret and os.path.exists(chemin)
    cx = sqlite3.connect(chemin, timeout=30, isolation_level=None)
    if schema_pret:
        return cx
    cx.executescript(
        """
        CREATE TABLE IF NOT EXISTS cache (cle TEXT PRIMARY KEY, t REAL, status INTEGER, corps TEXT);
        CREATE TABLE IF NOT EXISTS dossier_cache (
            dossier TEXT, cle TEXT, t REAL, status INTEGER, corps TEXT, PRIMARY KEY (dossier, cle));
        CREATE TABLE IF NOT EXISTS reglage (nom TEXT PRIMARY KEY, valeur TEXT);
        CREATE TABLE IF NOT EXISTS rythme (id INTEGER PRIMARY KEY, prochain REAL);
        CREATE TABLE IF NOT EXISTS blocage (api TEXT PRIMARY KEY, jusqu_a REAL, message TEXT);
        CREATE TABLE IF NOT EXISTS compteur (
            jour TEXT, api TEXT, appels INTEGER DEFAULT 0, memoire INTEGER DEFAULT 0,
            erreurs INTEGER DEFAULT 0, quota INTEGER DEFAULT 0, PRIMARY KEY (jour, api));
        """
    )
    _schema_pret.add(chemin)
    return cx


@contextmanager
def _db():
    """Connexion ouverte puis toujours refermée (pas de fichier verrouillé qui traîne)."""
    cx = _connexion()
    try:
        yield cx
    finally:
        cx.close()


@contextmanager
def verrou():
    """
    Verrou exclusif entre processus (transaction SQLite « BEGIN IMMEDIATE ») : sert à
    protéger une lecture-modification-écriture d'un fichier partagé, comme le carnet.
    Les autres processus attendent (30 s au plus) que le verrou soit libéré.
    """
    cx = _connexion()
    try:
        cx.execute("BEGIN IMMEDIATE")
        try:
            yield
        finally:
            cx.execute("COMMIT")
    finally:
        cx.close()


def _api(url: str) -> str:
    if "oauth" in url:
        return "jeton"
    if "/dila/legifrance" in url:
        return "legifrance"
    if "judilibre" in url:
        return "judilibre"
    return "autre"


def _heure(t: float) -> str:
    return datetime.fromtimestamp(t).strftime("%d/%m à %H:%M")


COLONNES_COMPTEUR = frozenset({"appels", "memoire", "erreurs", "quota"})


def _compter(api: str, colonne: str) -> None:
    if colonne not in COLONNES_COMPTEUR:
        raise ValueError(colonne)
    jour = datetime.now().strftime("%Y-%m-%d")
    with _db() as cx:
        cx.execute("INSERT OR IGNORE INTO compteur (jour, api) VALUES (?, ?)", (jour, api))
        # colonne vient de COLONNES_COMPTEUR (vérifié plus haut) : jamais d'une entrée externe
        cx.execute(f"UPDATE compteur SET {colonne} = {colonne} + 1 WHERE jour = ? AND api = ?", (jour, api))


def _attendre_son_tour() -> None:
    """Réserve le prochain créneau d'appel (partagé entre processus), puis attend."""
    cx = _connexion()
    try:
        cx.execute("BEGIN IMMEDIATE")
        ligne = cx.execute("SELECT prochain FROM rythme WHERE id = 1").fetchone()
        maintenant = time.time()
        creneau = max(maintenant, ligne[0] if ligne else 0.0)
        cx.execute(
            "INSERT OR REPLACE INTO rythme (id, prochain) VALUES (1, ?)",
            (creneau + INTERVALLE_SECONDES,),
        )
        cx.execute("COMMIT")
    finally:
        cx.close()
    attente = creneau - time.time()
    if attente > 0:
        time.sleep(attente)


def _verifier_blocage(api: str) -> None:
    with _db() as cx:
        ligne = cx.execute("SELECT jusqu_a, message FROM blocage WHERE api = ?", (api,)).fetchone()
    if ligne and ligne[0] > time.time():
        raise QuotaBloque(
            f"Quota PISTE épuisé pour {NOMS_API.get(api, api)} : aucun appel envoyé, "
            f"reprise prévue le {_heure(ligne[0])} (heure de l'ordinateur). "
            "Ne pas réessayer avant. Détail du blocage : " + (ligne[1] or "")
        )


def _en_tetes_limite(response: requests.Response) -> Dict[str, str]:
    """En-têtes de limitation d'une réponse 429 (nom contenant limit, quota ou retry).

    Au plus EN_TETES_MAX_NOMBRE en-têtes, valeurs tronquées ; jamais d'en-tête
    d'authentification ni de cookie, et jamais le corps de la réponse.
    """
    gardes: Dict[str, str] = {}
    try:
        paires = list((getattr(response, "headers", None) or {}).items())
    except (AttributeError, TypeError):
        return gardes
    for nom, valeur in paires:
        bas = str(nom).lower()
        if any(m in bas for m in EN_TETES_INTERDITS) or not any(m in bas for m in EN_TETES_RETENUS):
            continue
        gardes[str(nom)[:60]] = str(valeur)[:EN_TETES_VALEUR_MAX]
        if len(gardes) >= EN_TETES_MAX_NOMBRE:
            break
    return gardes


def _en_tetes_du_blocage(cx: sqlite3.Connection, api: str) -> Dict[str, str]:
    ligne = cx.execute("SELECT valeur FROM reglage WHERE nom = ?", (CLE_EN_TETES + api,)).fetchone()
    try:
        valeur = json.loads(ligne[0]) if ligne else {}
    except ValueError:
        return {}
    return valeur if isinstance(valeur, dict) else {}


def _bloquer(api: str, response: requests.Response, message: str) -> None:
    try:
        secondes = int(response.headers.get("Retry-After", ""))
    except ValueError:
        secondes = BLOCAGE_PAR_DEFAUT_SECONDES
    en_tetes = _en_tetes_limite(response)
    with _db() as cx:
        cx.execute(
            "INSERT OR REPLACE INTO blocage (api, jusqu_a, message) VALUES (?, ?, ?)",
            (api, time.time() + max(secondes, 1), message[:300]),
        )
        cx.execute(
            "INSERT OR REPLACE INTO reglage (nom, valeur) VALUES (?, ?)",
            (CLE_EN_TETES + api, json.dumps(en_tetes, ensure_ascii=False)),
        )
    if en_tetes:
        _noter_au_carnet(api, en_tetes)


def _noter_au_carnet(api: str, en_tetes: Dict[str, str]) -> None:
    """Ajoute au carnet des difficultés la limite atteinte (sans jamais faire échouer l'appel)."""
    try:
        import outils_avances  # import tardif : ce module importe déjà piste_http
        detail = ", ".join(f"{n}={v}" for n, v in en_tetes.items())
        outils_avances.noter(
            "etat_quota_piste",
            f"Quota atteint (erreur 429) pour {NOMS_API.get(api, api)}. En-têtes de limite : {detail}",
        )
    except Exception:  # le carnet est un plus : une erreur de disque ne doit rien casser
        pass


def _cle_cache(methode: str, url: str, kwargs: dict) -> str:
    contenu = {"m": methode, "u": url, "p": kwargs.get("params"), "j": kwargs.get("json")}
    brut = json.dumps(contenu, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(brut.encode("utf-8")).hexdigest()


def _dossier_actif(cx: sqlite3.Connection) -> Optional[str]:
    ligne = cx.execute("SELECT valeur FROM reglage WHERE nom = 'dossier_actif'").fetchone()
    return ligne[0] if ligne and ligne[0] else None


def _lire_cache(cle: str) -> Optional[ReponseMemoire]:
    """Copie du dossier ouvert (sans limite de temps), sinon mémoire récente."""
    with _db() as cx:
        dossier = _dossier_actif(cx)
        if dossier:
            ligne = cx.execute(
                "SELECT status, corps FROM dossier_cache WHERE dossier = ? AND cle = ?",
                (dossier, cle),
            ).fetchone()
            if ligne:
                return ReponseMemoire(ligne[0], ligne[1])
        ligne = cx.execute("SELECT t, status, corps FROM cache WHERE cle = ?", (cle,)).fetchone()
        if ligne and time.time() - ligne[0] < CACHE_SECONDES:
            if dossier:  # le dossier garde aussi ce qui venait de la mémoire récente
                cx.execute(
                    "INSERT OR REPLACE INTO dossier_cache (dossier, cle, t, status, corps) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (dossier, cle, ligne[0], ligne[1], ligne[2]),
                )
            return ReponseMemoire(ligne[1], ligne[2])
    return None


def _ecrire_cache(cle: str, response: requests.Response) -> None:
    """
    Garde une réponse 200 avec un corps (jamais une réponse vide, ex. 204).
    Attention : dossier_cache grossit tant qu'un dossier est ouvert ; il n'y a
    pas de purge automatique (seule la fermeture/suppression du dossier l'efface).
    """
    if response.status_code != 200 or not (response.text or "").strip():
        return
    maintenant = time.time()
    with _db() as cx:
        cx.execute(
            "INSERT OR REPLACE INTO cache (cle, t, status, corps) VALUES (?, ?, ?, ?)",
            (cle, maintenant, response.status_code, response.text),
        )
        dossier = _dossier_actif(cx)
        if dossier:
            cx.execute(
                "INSERT OR REPLACE INTO dossier_cache (dossier, cle, t, status, corps) "
                "VALUES (?, ?, ?, ?, ?)",
                (dossier, cle, maintenant, response.status_code, response.text),
            )
        cx.execute("DELETE FROM cache WHERE t < ?", (time.time() - CACHE_SECONDES,))
        cx.execute(
            "DELETE FROM cache WHERE cle NOT IN (SELECT cle FROM cache ORDER BY t DESC LIMIT ?)",
            (CACHE_MAX_ENTREES,),
        )


def _resume_dossiers(cx: sqlite3.Connection) -> list:
    lignes = cx.execute(
        "SELECT dossier, COUNT(*), MIN(t), MAX(t) FROM dossier_cache GROUP BY dossier ORDER BY dossier"
    ).fetchall()
    return [
        {"nom": d, "reponses_gardees": n, "plus_ancienne_copie": _heure(a), "plus_recente_copie": _heure(b)}
        for d, n, a, b in lignes
    ]


def dossiers(action: str, nom: Optional[str] = None) -> dict:
    """
    ouvrir (nom), fermer, voir, actualiser (nom ou dossier ouvert : efface ses
    copies pour relire PISTE), supprimer (nom : efface le dossier et le ferme s'il
    était ouvert).
    """
    nom = (nom or "").strip()
    if nom and len(nom) > 100:
        raise ValueError("Nom de dossier trop long (100 caractères au plus).")
    with _db() as cx:
        actif = _dossier_actif(cx)
        if action == "ouvrir":
            if not nom:
                raise ValueError("Indiquer le nom du dossier à ouvrir.")
            cx.execute("INSERT OR REPLACE INTO reglage (nom, valeur) VALUES ('dossier_actif', ?)", (nom,))
            actif = nom
        elif action == "fermer":
            cx.execute("DELETE FROM reglage WHERE nom = 'dossier_actif'")
            actif = None
        elif action in ("actualiser", "supprimer"):
            cible = nom or (actif if action == "actualiser" else "")
            if not cible:
                raise ValueError(f"Indiquer le nom du dossier à {action}.")
            efface = cx.execute("DELETE FROM dossier_cache WHERE dossier = ?", (cible,)).rowcount
            if action == "supprimer" and cible == actif:
                cx.execute("DELETE FROM reglage WHERE nom = 'dossier_actif'")
                actif = None
            resultat = {"action": action, "dossier": cible, "copies_effacees": efface}
            resultat.update({"dossier_ouvert": actif, "dossiers": _resume_dossiers(cx)})
            return resultat
        elif action != "voir":
            raise ValueError("action doit valoir ouvrir, fermer, voir, actualiser ou supprimer.")
        return {"action": action, "dossier_ouvert": actif, "dossiers": _resume_dossiers(cx)}


def etat() -> dict:
    """Résumé lisible : compteurs des 30 dernières lignes (environ 15 jours), blocages en cours, mémoire."""
    with _db() as cx:
        lignes = cx.execute(
            "SELECT jour, api, appels, memoire, erreurs, quota FROM compteur "
            "ORDER BY jour DESC, api LIMIT 30"
        ).fetchall()
        blocages = cx.execute("SELECT api, jusqu_a, message FROM blocage").fetchall()
        en_memoire = cx.execute(
            "SELECT COUNT(*) FROM cache WHERE t >= ?", (time.time() - CACHE_SECONDES,)
        ).fetchone()[0]
        dossier_ouvert = _dossier_actif(cx)
        en_tetes = {a: _en_tetes_du_blocage(cx, a) for a, _, _ in blocages}
    maintenant = time.time()
    return {
        "compteurs": [
            {
                "jour": j, "api": NOMS_API.get(a, a), "appels_envoyes_a_piste": ap,
                "reponses_tirees_de_la_memoire": m, "erreurs": e, "quota_atteint": q,
            }
            for j, a, ap, m, e, q in lignes
        ],
        "blocages_en_cours": [
            {"api": NOMS_API.get(a, a), "reprise": _heure(t), "detail": msg,
             "en_tetes_limite": en_tetes.get(a, {})}
            for a, t, msg in blocages if t > maintenant
        ],
        "reponses_en_memoire": en_memoire,
        "dossier_ouvert": dossier_ouvert,
        "regles": {
            "memoire_minutes": CACHE_SECONDES // 60,
            "secondes_entre_deux_appels": INTERVALLE_SECONDES,
        },
        "remarque": "Compte uniquement les appels passés par ce serveur local, pas ceux d'autres programmes qui utilisent les mêmes clés.",
    }


# ---------------------------------------------------------------------------
# Appels
# ---------------------------------------------------------------------------

def _message(response: requests.Response, api: Optional[str] = None) -> str:
    code = response.status_code
    cause = CAUSES.get(code, "erreur inattendue")
    if "invalid_client" in (response.text or ""):
        cause = CAUSES[401]
    msg = f"Erreur HTTP {code} ({cause})"
    if code == 429:
        attente = response.headers.get("Retry-After")
        if attente:
            msg += f". Réessayer après {attente} secondes"
        msg += ". Ne pas relancer en boucle : chaque essai peut prolonger le blocage"
    # Jamais d'extrait pour le serveur de jetons : sa réponse peut citer des identifiants.
    extrait = "" if api == "jeton" else (response.text or "").strip().replace("\n", " ")[:300]
    if extrait:
        msg += f". Réponse : {extrait}"
    return msg


def _pause(essai: int) -> int:
    """Attend avant un nouvel essai ; renvoie le numéro de l'essai suivant."""
    time.sleep(PAUSES_AVANT_NOUVEL_ESSAI[essai])
    return essai + 1


def _appel(methode: str, url: str, **kwargs):
    kwargs.setdefault("timeout", DELAI_SECONDES)
    cache_deja_lu = kwargs.pop("_cache_deja_lu", False)  # lu par appel_authentifie
    api = _api(url)
    # Jamais de mémoire pour le serveur de jetons (la requête contient les identifiants).
    cle = _cle_cache(methode, url, kwargs) if api != "jeton" else None
    if cle and not cache_deja_lu:
        en_memoire = _lire_cache(cle)
        if en_memoire is not None:
            _compter(api, "memoire")
            return en_memoire

    essai = 0
    while True:
        _verifier_blocage(api)
        _attendre_son_tour()
        _compter(api, "appels")
        try:
            response = requests.request(methode, url, **kwargs)
        except requests.exceptions.Timeout:
            _compter(api, "erreurs")
            # Un seul nouvel essai : chaque attente dure DELAI_SECONDES.
            if essai < 1:
                essai = _pause(essai)
                continue
            raise PisteErreur(f"PISTE n'a pas répondu en {DELAI_SECONDES} secondes ({essai + 1} essais)")
        except requests.exceptions.ConnectionError as e:
            _compter(api, "erreurs")
            if essai < len(PAUSES_AVANT_NOUVEL_ESSAI):
                essai = _pause(essai)
                continue
            raise PisteErreur(f"Connexion à PISTE impossible : {e.__class__.__name__} ({essai + 1} essais)")
        if response.status_code in CODES_PASSAGERS and essai < len(PAUSES_AVANT_NOUVEL_ESSAI):
            _compter(api, "erreurs")
            essai = _pause(essai)
            continue
        break
    if response.status_code >= 400:
        message = _message(response, api)
        if essai:
            message += f" ({essai + 1} essais)"
        _compter(api, "erreurs")
        if response.status_code == 429:
            _compter(api, "quota")
            _bloquer(api, response, message)
        raise PisteErreur(message, response=response)
    if cle:
        _ecrire_cache(cle, response)
    return response


def get(url: str, **kwargs):
    return _appel("GET", url, **kwargs)


def post(url: str, **kwargs):
    return _appel("POST", url, **kwargs)


def appel_authentifie(
    methode: str,
    url: str,
    entetes: Callable[[], dict],
    oublier_jeton: Callable[[], None],
    **kwargs,
):
    """
    Appel avec jeton. Si PISTE répond 401 (jeton expiré ou révoqué),
    oublie le jeton, en redemande un et réessaie une seule fois.
    """
    # Réponse déjà en mémoire : inutile de demander un jeton.
    cle = _cle_cache(methode, url, kwargs)
    en_memoire = _lire_cache(cle)
    if en_memoire is not None:
        _compter(_api(url), "memoire")
        return en_memoire
    try:
        return _appel(methode, url, headers=entetes(), _cache_deja_lu=True, **kwargs)
    except PisteErreur as e:
        if e.response is not None and e.response.status_code == 401:
            oublier_jeton()
            return _appel(methode, url, headers=entetes(), _cache_deja_lu=True, **kwargs)
        raise
