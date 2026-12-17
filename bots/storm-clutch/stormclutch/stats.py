"""Stats : messages, temps en vocal, arrivées et départs par jour ; bilan de la semaine dans 📊・activity ; salons compteurs."""
import logging
import time
from datetime import datetime, timedelta, timezone

import discord

from .outils import echapper, emoji, nombre, trouver_salon

log = logging.getLogger('stormclutch')
JOURS_GARDES = 70


def jour(t=None):
    return datetime.fromtimestamp(t or time.time(), timezone.utc).strftime('%Y-%m-%d')


def heures(secondes):
    h = secondes / 3600
    return f'{h:.1f} h' if h < 10 else f'{round(h)} h'


class Stats:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock
        self.sessions = {}  # membre en vocal → début de la période pas encore comptée

    @property
    def d(self):
        return self.stock.d['stats']

    def du_jour(self, t=None):
        return self.d['jours'].setdefault(jour(t), {'messages': 0, 'arrivees': 0, 'departs': 0, 'vocal': 0, 'membres': {}, 'salons': {}})

    @staticmethod
    def du_membre(j, membre_id):
        return j['membres'].setdefault(str(membre_id), {'m': 0, 'v': 0})

    # ---------- Relevés ----------
    def message(self, message):
        if message.author.bot or message.guild is None or message.guild.id != self.bot.serveur_id:
            return
        j = self.du_jour()
        j['messages'] += 1
        self.du_membre(j, message.author.id)['m'] += 1
        salon = getattr(message.channel, 'parent_id', None) or message.channel.id
        j['salons'][str(salon)] = j['salons'].get(str(salon), 0) + 1
        self.stock.marquer()

    def arrivee(self, membre):
        if not membre.bot:
            self.du_jour()['arrivees'] += 1
            self.stock.marquer()

    def depart(self, membre):
        if not membre.bot:
            self.du_jour()['departs'] += 1
            self.stock.marquer()

    def voix(self, membre, avant, apres):
        if membre.bot:
            return
        if avant.channel is None and apres.channel is not None:
            self.sessions[membre.id] = time.time()
        elif avant.channel is not None and apres.channel is None:
            self.crediter(membre.id, fin=True)

    def crediter(self, membre_id, fin=False):
        debut = self.sessions.pop(membre_id, None) if fin else self.sessions.get(membre_id)
        if debut is None:
            return
        maintenant = time.time()
        duree = int(maintenant - debut)
        if duree > 0:
            j = self.du_jour(maintenant)
            j['vocal'] += duree
            self.du_membre(j, membre_id)['v'] += duree
            self.stock.marquer()
        if not fin:
            self.sessions[membre_id] = maintenant

    def demarrer(self, guild):
        for salon in guild.voice_channels:
            for m in salon.members:
                if not m.bot:
                    self.sessions.setdefault(m.id, time.time())

    def tic(self):
        """Toutes les 10 minutes : compte le temps des vocaux en cours et oublie les vieux jours."""
        for membre_id in list(self.sessions):
            self.crediter(membre_id)
        limite = jour(time.time() - JOURS_GARDES * 86400)
        for j in [j for j in self.d['jours'] if j < limite]:
            del self.d['jours'][j]

    # ---------- Résumés ----------
    def cumul(self, debut, fin):
        """Total des jours de debut (inclus) à fin (exclu), au format AAAA-MM-JJ."""
        total = {'messages': 0, 'arrivees': 0, 'departs': 0, 'vocal': 0, 'membres': {}, 'salons': {}}
        for nom, j in self.d['jours'].items():
            if debut <= nom < fin:
                for cle in ('messages', 'arrivees', 'departs', 'vocal'):
                    total[cle] += j[cle]
                for uid, x in j['membres'].items():
                    t = total['membres'].setdefault(uid, {'m': 0, 'v': 0})
                    t['m'] += x['m']
                    t['v'] += x['v']
                for sid, n in j['salons'].items():
                    total['salons'][sid] = total['salons'].get(sid, 0) + n
        return total

    def nom(self, guild, uid):
        m = guild.get_member(int(uid))
        return f'**{echapper(m.display_name)}**' if m else f'<@{uid}>'

    def embed_bilan(self, guild, debut, fin):
        c = self.cumul(debut, fin)
        avant = self.cumul((datetime.fromisoformat(debut) - timedelta(days=7)).strftime('%Y-%m-%d'), debut)
        e = lambda cle: emoji(guild, cle)  # noqa: E731

        def evolution(a, b):
            if not b:
                return ''
            p = round((a - b) * 100 / b)
            return f" ({'+' if p >= 0 else ''}{p}% vs last week)"

        bavards = sorted(c['membres'].items(), key=lambda x: -x[1]['m'])[:5]
        vocal = sorted([x for x in c['membres'].items() if x[1]['v'] > 0], key=lambda x: -x[1]['v'])[:5]
        salons = sorted(c['salons'].items(), key=lambda x: -x[1])[:3]
        embed = discord.Embed(title=f"{e('fusee')} Weekly report", color=self.config['couleur'],
                              description=f"From **{debut}** to **{(datetime.fromisoformat(fin) - timedelta(days=1)).strftime('%Y-%m-%d')}** (UTC)")
        embed.add_field(name=f"{e('equipe')} Members", value=f"**{nombre(guild.member_count or 0)}**\n+{c['arrivees']} / −{c['departs']}")
        embed.add_field(name=f"{e('annonce')} Messages", value=f"**{nombre(c['messages'])}**{evolution(c['messages'], avant['messages'])}")
        embed.add_field(name=f"{e('micro')} Voice", value=f"**{heures(c['vocal'])}**{evolution(c['vocal'], avant['vocal'])}")
        if bavards:
            embed.add_field(name=f"{e('trophee')} Top chatters", inline=False,
                            value='\n'.join(f"`{k + 1}.` {self.nom(guild, u)} · {nombre(x['m'])} messages" for k, (u, x) in enumerate(bavards)))
        if vocal:
            embed.add_field(name=f"{e('micro')} Top voice", inline=False,
                            value='\n'.join(f"`{k + 1}.` {self.nom(guild, u)} · {heures(x['v'])}" for k, (u, x) in enumerate(vocal)))
        if salons:
            embed.add_field(name=f"{e('flamme')} Busiest channels", inline=False,
                            value='\n'.join(f"<#{s}> · {nombre(n)}" for s, n in salons))
        return embed

    async def bilan(self, guild, debut, fin):
        salon = trouver_salon(guild, self.config['salons']['activite'])
        if salon:
            await salon.send(embed=self.embed_bilan(guild, debut, fin))

    async def commande(self, i):
        self.tic()
        aujourdhui = datetime.now(timezone.utc)
        debut = (aujourdhui - timedelta(days=6)).strftime('%Y-%m-%d')
        fin = (aujourdhui + timedelta(days=1)).strftime('%Y-%m-%d')
        c = self.cumul(debut, fin)
        moi = c['membres'].get(str(i.user.id), {'m': 0, 'v': 0})
        place = sorted(c['membres'].values(), key=lambda x: -x['m']).index(moi) + 1 if moi['m'] else None
        g = i.guild
        embed = discord.Embed(title=f"{emoji(g, 'fusee')} {self.config['nom']} · last 7 days", color=self.config['couleur'])
        embed.add_field(name=f"{emoji(g, 'equipe')} Members", value=f"**{nombre(g.member_count or 0)}** (+{c['arrivees']})")
        embed.add_field(name=f"{emoji(g, 'annonce')} Messages", value=f"**{nombre(c['messages'])}**")
        embed.add_field(name=f"{emoji(g, 'micro')} Voice", value=f"**{heures(c['vocal'])}**")
        embed.add_field(name='You', inline=False, value=f"{nombre(moi['m'])} messages" + (f" (#{place})" if place else '') + f" · {heures(moi['v'])} in voice")
        await i.response.send_message(embed=embed, ephemeral=True)

    # ---------- Salons compteurs ----------
    def noms_compteurs(self, guild):
        return {
            'membres': f"👥 Members: {nombre(guild.member_count or 0)}",
            'classes': f"🏆 Ranked: {nombre(len(self.stock.d['classement']))}",
        }

    async def installer(self, guild):
        ids = self.d['compteurs']
        if ids and all(guild.get_channel(ids.get(k) or 0) for k in ('membres', 'classes')):
            await self.compteurs(guild)
            return f"{emoji(guild, 'accepter')} Stat counters: already there"
        lecture = {guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=False),
                   guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True)}
        categorie = guild.get_channel(ids.get('categorie') or 0) or await guild.create_category('📊 Server stats', overwrites=lecture, position=0,
                                                                                              reason='Stat counters')
        noms = self.noms_compteurs(guild)
        for cle in ('membres', 'classes'):
            if guild.get_channel(ids.get(cle) or 0) is None:
                salon = await guild.create_voice_channel(noms[cle], category=categorie, overwrites=lecture, reason='Stat counters')
                ids[cle] = salon.id
        ids['categorie'] = categorie.id
        self.stock.sauver()
        return f"{emoji(guild, 'accepter')} Stat counters: created in « {categorie.name} »"

    async def compteurs(self, guild):
        ids = self.d['compteurs']
        for cle, nom in self.noms_compteurs(guild).items():
            salon = guild.get_channel(ids.get(cle) or 0)
            if salon is not None and salon.name != nom:
                try:
                    await salon.edit(name=nom, reason='Stat counter')
                except (discord.HTTPException, discord.RateLimited):
                    pass
