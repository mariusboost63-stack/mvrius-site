"""Vidéos YouTube : les chaînes suivies (/youtube add) sont vérifiées toutes les 10 minutes ; chaque nouvelle vidéo est postée dans les salons socials."""
import logging
import os
import re
import time
import xml.etree.ElementTree as ET

import aiohttp
import discord

from .outils import echapper, emoji, salons_langue, trouver_role

log = logging.getLogger('stormclutch')
BASE = os.environ.get('YOUTUBE_BASE', 'https://www.youtube.com').rstrip('/')
NS = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
ID = re.compile(r'UC[\w-]{22}')
GARDES = 60  # ids de vidéos retenus par chaîne


class Youtube:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock
        self.session = None

    @property
    def d(self):
        return self.stock.d['youtube']

    async def http(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=20),
                headers={'User-Agent': 'Mozilla/5.0 (compatible; StormClutchBot/1.0)', 'Accept-Language': 'en'},
                cookies={'SOCS': 'CAI', 'CONSENT': 'YES+1'})
        return self.session

    async def fermer(self):
        if self.session and not self.session.closed:
            await self.session.close()

    async def lire(self, url):
        session = await self.http()
        async with session.get(url) as r:
            if r.status != 200:
                return None
            return await r.text()

    # ---------- Chaînes ----------
    async def resoudre(self, texte):
        """Lien, @pseudo ou id → id de la chaîne (UC…)."""
        texte = texte.strip().strip('<>')
        m = re.search(r'/channel/(UC[\w-]{22})', texte)
        if m:
            return m.group(1)
        if ID.fullmatch(texte):
            return texte
        if texte.startswith('@'):
            url = f'{BASE}/{texte}'
        elif re.match(r'^(https?://)?((www|m)\.)?youtube\.com/', texte):
            url = BASE + '/' + re.sub(r'^(https?://)?((www|m)\.)?youtube\.com/', '', texte).split('?')[0]
        elif re.fullmatch(r'[\w.-]{3,30}', texte):
            url = f'{BASE}/@{texte}'
        else:
            return None
        page = await self.lire(url)
        if not page:
            return None
        m = (re.search(r'"externalId":"(UC[\w-]{22})"', page) or re.search(r'<meta itemprop="identifier" content="(UC[\w-]{22})"', page)
             or re.search(r'"channelId":"(UC[\w-]{22})"', page))
        return m.group(1) if m else None

    async def flux(self, cid):
        """(nom de la chaîne, vidéos du plus récent au plus ancien) ou None."""
        texte = await self.lire(f'{BASE}/feeds/videos.xml?channel_id={cid}')
        if not texte:
            return None
        try:
            racine = ET.fromstring(texte)
        except ET.ParseError:
            return None
        nom = racine.findtext('a:title', default=cid, namespaces=NS)
        videos = []
        for e in racine.findall('a:entry', NS):
            vid = e.findtext('yt:videoId', namespaces=NS)
            lien = e.find("a:link[@rel='alternate']", NS)
            if vid:
                videos.append({'id': vid, 'titre': e.findtext('a:title', default='', namespaces=NS),
                               'url': lien.get('href') if lien is not None else f'https://www.youtube.com/watch?v={vid}'})
        return nom, videos

    async def ajouter(self, texte, source=None):
        """→ (id, nom) ou un message d'erreur (str)."""
        try:
            cid = await self.resoudre(texte)
        except (aiohttp.ClientError, TimeoutError):
            return 'YouTube did not answer, try again in a moment.'
        if cid is None:
            return 'Channel not found: paste the channel link (youtube.com/@name) or its id (UC…).'
        if cid in self.d:
            return f"Already followed: **{echapper(self.d[cid]['nom'])}**."
        try:
            resultat = await self.flux(cid)
        except (aiohttp.ClientError, TimeoutError):
            resultat = None
        if resultat is None:
            return 'This channel has no public video feed.'
        nom, videos = resultat
        self.d[cid] = {'nom': nom, 'vus': [v['id'] for v in videos][:GARDES], 'ajout': int(time.time()), 'source': source or texte}
        self.stock.sauver()
        return cid, nom

    def retirer(self, cid):
        x = self.d.pop(cid, None)
        if x is not None:
            self.stock.sauver()
        return x

    async def demarrer(self):
        """Chaînes de config.json pas encore suivies."""
        sources = {x.get('source') for x in self.d.values()} | set(self.d)
        for texte in self.config.get('youtube') or []:
            if texte not in sources:
                resultat = await self.ajouter(texte, source=texte)
                if isinstance(resultat, str):
                    log.warning('YouTube « %s » : %s', texte, resultat)

    # ---------- Nouvelles vidéos ----------
    async def tic(self, guild):
        for cid, x in list(self.d.items()):
            try:
                resultat = await self.flux(cid)
            except (aiohttp.ClientError, TimeoutError):
                continue
            if resultat is None or cid not in self.d:
                continue
            nom, videos = resultat
            nouvelles = [v for v in videos if v['id'] not in x['vus']]
            if not nouvelles:
                continue
            x['nom'] = nom
            x['vus'] = ([v['id'] for v in nouvelles] + x['vus'])[:GARDES]
            self.stock.sauver()
            for v in reversed(nouvelles[:3]):
                await self.poster(guild, nom, v)

    async def poster(self, guild, nom, v):
        role = trouver_role(guild, self.config['pings']['social'])
        texte = (f"{emoji(guild, 'live')} {role.mention + ' ' if role else ''}**{echapper(nom)}** just posted a new video!\n"
                 f"{emoji(guild, 'fleche')} **{echapper(v['titre'])}**\n{v['url']}")
        for salon in salons_langue(guild, 'socials', self.config).values():
            if not isinstance(salon, discord.TextChannel):
                continue
            try:
                await salon.send(texte, allowed_mentions=discord.AllowedMentions(roles=[role]) if role else discord.AllowedMentions.none())
            except discord.HTTPException:
                log.exception('YouTube : message impossible dans #%s', salon.name)
