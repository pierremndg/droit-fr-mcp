#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Socle commun des clients PISTE (Légifrance, Judilibre) : identifiants, jeton
OAuth 2.0 « client credentials », en-têtes et appel authentifié.

Chaque client ne garde que ses méthodes métier ; il précise seulement son adresse
d'API (`SOUS_CHEMIN_API`) et, si besoin, les en-têtes qu'il envoie.
"""

import hashlib
import json
import logging
import math
import os
import tempfile
import threading
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import requests

import identifiants
import piste_http
from piste_http import ErreurApi, statut_de
from nettoyage import nettoyer

logger = logging.getLogger(__name__)
_VERROU_JETON = threading.Lock()


class ClientPiste:
    """Client PISTE : jeton OAuth, en-têtes, appels authentifiés et allègement."""

    URL_JETON = "https://oauth.piste.gouv.fr/api/oauth/token"
    URL_BASE = "https://api.piste.gouv.fr"
    SOUS_CHEMIN_API = ""
    # En-têtes de la demande de jeton et des appels (en plus de l'Authorization)
    ENTETES_JETON: Dict[str, str] = {"Accept": "application/json"}
    ENTETES_API: Dict[str, str] = {}
    CLES_GARDEES: Any = ()

    def __init__(self):
        """Initialise le client (production). Identifiants : voir identifiants.py."""
        self.client_id, self.client_secret = identifiants.identifiants_production()
        if not self.client_id or not self.client_secret:
            raise ValueError(identifiants.message_cles_absentes())
        self.token_url = self.URL_JETON
        self.base_url = self.URL_BASE
        self.api_url = f"{self.base_url}{self.SOUS_CHEMIN_API}"
        # Stockage du jeton
        self.access_token: Optional[str] = None
        self.token_expires_at: Optional[datetime] = None

    def _fichier_jeton(self) -> str:
        """Fichier du jeton partagé entre démarrages (un par client et par API)."""
        dossier = os.environ.get("PISTE_ETAT_DIR") or os.path.join(
            os.path.expanduser("~"), ".droit-fr-mcp")
        empreinte = hashlib.sha256(
            f"{type(self).__name__}|{self.token_url}|{self.client_id}".encode("utf-8")
        ).hexdigest()[:16]
        return os.path.join(dossier, f"jeton_{empreinte}.json")

    def _jeton_du_disque(self) -> Optional[str]:
        """Jeton écrit sur le disque (None si absent ou illisible)."""
        try:
            with open(self._fichier_jeton(), "r", encoding="utf-8") as f:
                d = json.load(f)
            jeton = d.get("jeton")
        except (OSError, ValueError, TypeError, AttributeError):
            return None
        return jeton if isinstance(jeton, str) else None

    def _lire_jeton_disque(self) -> bool:
        """Reprend un jeton encore valide laissé par un démarrage précédent."""
        try:
            with open(self._fichier_jeton(), "r", encoding="utf-8") as f:
                d = json.load(f)
            jeton, fin = d.get("jeton"), float(d.get("expire"))
            if not math.isfinite(fin):
                return False
            if not jeton or datetime.now().timestamp() >= fin:
                return False
            expiration = datetime.fromtimestamp(fin)
        except (OSError, ValueError, TypeError, AttributeError, OverflowError):
            return False
        self.access_token = jeton
        self.token_expires_at = expiration
        return True

    def _ecrire_jeton_disque(self) -> None:
        """Garde le jeton sur le disque (échec silencieux : simple optimisation)."""
        tmp = None
        try:
            chemin = self._fichier_jeton()
            dossier = os.path.dirname(chemin)
            os.makedirs(dossier, mode=0o700, exist_ok=True)
            # mkstemp crée le fichier en 0600 avec un nom unique (pas de course entre fils).
            fd, tmp = tempfile.mkstemp(prefix="jeton_", suffix=".tmp", dir=dossier)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"jeton": self.access_token,
                           "expire": self.token_expires_at.timestamp()}, f)
            os.replace(tmp, chemin)
            tmp = None
        except (OSError, ValueError, OverflowError) as e:
            # Type d'erreur seulement : jamais de contenu (le jeton est un secret).
            logger.debug("Jeton PISTE non gardé sur le disque (%s)", type(e).__name__)
        finally:
            if tmp:
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    def _supprimer_jeton_disque(self) -> None:
        try:
            os.remove(self._fichier_jeton())
        except OSError:
            pass

    def obtenir_jeton(self) -> str:
        """Retourne un jeton d'accès valide (le redemande s'il a expiré)."""
        if self.access_token and self.token_expires_at:
            if datetime.now() < self.token_expires_at:
                return self.access_token
        if self._lire_jeton_disque():
            return self.access_token

        data = {
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "scope": "openid",
        }
        try:
            response = piste_http.post(self.token_url, headers=dict(self.ENTETES_JETON), data=data)
            response.raise_for_status()
            token_data = response.json()
            jeton = token_data.get("access_token") if isinstance(token_data, dict) else None
            if not jeton:
                # Ne jamais mettre la réponse dans le message : elle pourrait contenir un secret.
                raise ErreurApi("Réponse du serveur de jetons PISTE sans access_token")
            self.access_token = jeton
            # Expiration du jeton, avec une marge de sécurité
            try:
                duree = int(token_data.get("expires_in", 3600))
            except (TypeError, ValueError, OverflowError):
                duree = 3600
            delai = max(duree - 60, 30)
            self.token_expires_at = datetime.now() + timedelta(seconds=delai)
            self._ecrire_jeton_disque()
            return self.access_token
        except requests.exceptions.RequestException as e:
            raise ErreurApi(f"Erreur lors de l'obtention du token: {e}", statut_de(e)) from e

    def _get_api_headers(self) -> Dict[str, str]:
        """En-têtes des appels d'API."""
        return {"Authorization": f"Bearer {self.obtenir_jeton()}", **self.ENTETES_API}

    def _oublier_jeton(self) -> None:
        """Oublie le jeton rejeté (401). Le fichier n'est supprimé que s'il contient
        ce même jeton : un jeton neuf écrit entre-temps par un autre processus reste."""
        with _VERROU_JETON:
            rejete = self.access_token
            self.access_token = None
            self.token_expires_at = None
            if rejete is None or self._jeton_du_disque() == rejete:
                self._supprimer_jeton_disque()

    def _requete(self, methode: str, url: str, **kwargs):
        """Appel authentifié avec nouvel essai unique si le jeton a expiré (401)."""
        return piste_http.appel_authentifie(
            methode, url, self._get_api_headers, self._oublier_jeton, **kwargs
        )

    def get_json(self, chemin: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """GET authentifié d'un chemin de l'API (ex. « /stats »), réponse décodée."""
        return self._requete("GET", f"{self.api_url}{chemin}", params=params).json()

    def _preparer(self, x: Any) -> Any:
        """Traitement final d'une réponse allégée (à surcharger si besoin)."""
        return x

    def clean(self, x, depth=0, max_depth=20):
        """
        Allège une réponse : garde les clés de CLES_GARDEES à tous les niveaux,
        retire les valeurs vides, et signale (au lieu de couper en silence) le
        contenu au-delà de max_depth niveaux.
        """
        return self._preparer(
            nettoyer(x, self.CLES_GARDEES, profondeur_max=max_depth, _profondeur=depth)
        )
