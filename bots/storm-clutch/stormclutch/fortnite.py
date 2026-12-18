"""Joueurs en jeu sur la map, d'après l'API publique de Fortnite (Fortnite Data API, sans clé).

Pic de joueurs simultanés (peak CCU) minute par minute. Epic ne donne pas de chiffre quand moins de 5 joueurs
étaient là : la valeur vaut alors null, et le compteur affiche « < 5 ».
"""
import logging
import os
import time
from datetime import datetime, timedelta, timezone

import aiohttp

from .outils import code_map, nombre

log = logging.getLogger('stormclutch')
API = os.environ.get('FORTNITE_API', 'https://api.fortnite.com/ecosystem/v1').rstrip('/')
DELAI = 300  # secondes entre deux appels à l'API
RECENTES = 15  # minutes les plus récentes regardées : si toutes sont null, il y a moins de 5 joueurs


def iso(t):
    return t.strftime('%Y-%m-%dT%H:%M:%SZ')


class Fortnite:
    def __init__(self, bot):
        self.bot = bot
        self.session = None
        self.joueurs = None  # dernier chiffre connu : nombre, 0 pour « moins de 5 », None si inconnu
        self.dernier = float('-inf')
        self.erreur_notee = False

    async def http(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15),
                                                 headers={'User-Agent': 'StormClutchBot (discord.py)', 'Accept': 'application/json'})
        return self.session

    async def fermer(self):
        if self.session is not None and not self.session.closed:
            await self.session.close()

    async def lire(self, code):
        """Pic de joueurs de la minute la plus récente qui a un chiffre ; 0 si moins de 5 joueurs ; None si l'API ne répond pas."""
        fin = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        debut = fin - timedelta(hours=2)
        session = await self.http()
        url = f'{API}/islands/{code}/metrics/minute/peak-ccu'
        async with session.get(url, params={'startDate': iso(debut), 'endDate': iso(fin)}) as r:
            if r.status != 200:
                raise RuntimeError(f'HTTP {r.status}')
            donnees = await r.json(content_type=None)
        points = sorted((p for p in donnees.get('intervals') or [] if p.get('timestamp')), key=lambda p: p['timestamp'])
        if not points:
            return 0
        for p in reversed(points[-RECENTES:]):
            if p.get('value') is not None:
                return int(p['value'])
        return 0

    async def maj(self, force=False):
        """Met à jour self.joueurs (au plus une fois toutes les 5 minutes)."""
        if not force and time.monotonic() - self.dernier < DELAI:
            return self.joueurs
        self.dernier = time.monotonic()
        code = code_map(self.bot)
        if not code:
            return self.joueurs
        try:
            self.joueurs = await self.lire(code)
            self.erreur_notee = False
        except Exception as erreur:  # noqa: BLE001 — l'API ne répond pas : on garde le dernier chiffre
            if not self.erreur_notee:
                self.erreur_notee = True
                log.warning("Joueurs en jeu : l'API Fortnite ne répond pas (%s). Le compteur garde son dernier chiffre.", erreur)
        return self.joueurs


def texte_joueurs(n):
    if n is None:
        return '…'
    return '< 5' if n < 5 else nombre(n)
