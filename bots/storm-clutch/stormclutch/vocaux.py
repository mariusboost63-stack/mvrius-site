"""Vocaux temporaires : rejoindre « ➕ … » crée un vocal à soi, supprimé quand il se vide.

Le vocal reprend les permissions du salon « ➕ » rejoint (le vocal Prestige reste réservé au rôle Prestige),
et son propriétaire le gère avec le panneau posté dans le chat du vocal.
"""
import asyncio
import logging
import time

import discord

from .classement import ModalBase, VueBase
from .outils import attente, echapper, emoji, emoji_bouton, est_modo, nom_pur, sans_accents, sans_icone

log = logging.getLogger('stormclutch')

P = discord.Permissions
CONNECT = P(connect=True).value
VOIR = P(view_channel=True).value
PROPRIO = P(view_channel=True, connect=True, speak=True, stream=True, use_voice_activation=True, move_members=True,
            manage_channels=True, send_messages=True, read_message_history=True).value
INVITE = P(view_channel=True, connect=True).value
BOT = P(view_channel=True, connect=True, manage_channels=True, move_members=True, send_messages=True, embed_links=True,
        read_message_history=True).value


class ModalNom(ModalBase):
    def __init__(self, vocaux, salon):
        super().__init__(title='Rename your voice', custom_id='vc:nom', timeout=600)
        self.vocaux = vocaux
        self.nom = discord.ui.TextInput(default=salon.name[:100], min_length=1, max_length=100)
        self.add_item(discord.ui.Label(text='New name', component=self.nom))

    async def on_submit(self, interaction):
        await self.vocaux.renommer(interaction, self.nom.value.strip())


class ModalLimite(ModalBase):
    def __init__(self, vocaux, salon):
        super().__init__(title='User limit', custom_id='vc:limite', timeout=600)
        self.vocaux = vocaux
        self.limite = discord.ui.TextInput(default=str(salon.user_limit or 0), placeholder='0 = no limit', min_length=1, max_length=2)
        self.add_item(discord.ui.Label(text='Max people (0 = no limit)', component=self.limite))

    async def on_submit(self, interaction):
        await self.vocaux.limiter(interaction, self.limite.value.strip())


class VuePanneauVocal(VueBase):
    """Panneau du vocal (les clics marchent même après un redémarrage)."""

    def __init__(self, bot, guild=None, v=None):
        super().__init__(timeout=None)
        self.bot = bot
        v = v or {}
        self.verrou.label = 'Unlock' if v.get('verrouille') else 'Lock'
        self.verrou.emoji = emoji_bouton(guild, 'verrou')
        self.cacher.label = 'Show' if v.get('cache') else 'Hide'
        self.cacher.emoji = emoji_bouton(guild, 'cacher')
        self.nom.emoji = emoji_bouton(guild, 'renommer')
        self.limite.emoji = emoji_bouton(guild, 'limite')
        self.reclamer.emoji = emoji_bouton(guild, 'reclamer')

    @discord.ui.button(label='Lock', style=discord.ButtonStyle.secondary, custom_id='vc:verrou', row=0)
    async def verrou(self, i, b):
        await self.bot.vocaux.basculer(i, 'verrouille')

    @discord.ui.button(label='Hide', style=discord.ButtonStyle.secondary, custom_id='vc:cacher', row=0)
    async def cacher(self, i, b):
        await self.bot.vocaux.basculer(i, 'cache')

    @discord.ui.button(label='Rename', style=discord.ButtonStyle.secondary, custom_id='vc:nom', row=0)
    async def nom(self, i, b):
        ok = await self.bot.vocaux.verifier(i)
        if ok:
            await i.response.send_modal(ModalNom(self.bot.vocaux, ok[0]))

    @discord.ui.button(label='Limit', style=discord.ButtonStyle.secondary, custom_id='vc:limite', row=0)
    async def limite(self, i, b):
        ok = await self.bot.vocaux.verifier(i)
        if ok:
            await i.response.send_modal(ModalLimite(self.bot.vocaux, ok[0]))

    @discord.ui.button(label='Claim', style=discord.ButtonStyle.primary, custom_id='vc:reclamer', row=0)
    async def reclamer(self, i, b):
        await self.bot.vocaux.reclamer(i)

    @discord.ui.select(cls=discord.ui.UserSelect, custom_id='vc:autoriser', placeholder='Let someone in (even when locked)',
                       min_values=1, max_values=10, row=1)
    async def autoriser(self, i, menu):
        await self.bot.vocaux.choisir(i, autoriser=True)

    @discord.ui.select(cls=discord.ui.UserSelect, custom_id='vc:expulser', placeholder='Kick and block someone',
                       min_values=1, max_values=10, row=2)
    async def expulser(self, i, menu):
        await self.bot.vocaux.choisir(i, autoriser=False)


class Vocaux:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock
        self.verrou = asyncio.Lock()
        self.dernier_avertissement = float('-inf')  # message « Discord bloque la création de salons » (pas plus d'un par minute)

    @property
    def d(self):
        return self.stock.d['vocaux']

    # ---------- Salons « ➕ » ----------
    def est_createur(self, salon):
        if not isinstance(salon, discord.VoiceChannel):
            return False
        reglages = self.config['vocaux']
        ids = [str(x) for x in reglages.get('createurs') or []]
        if ids:
            return str(salon.id) in ids
        if not salon.name.strip().startswith(reglages['prefixe']):
            return False
        categorie = reglages.get('categorie')
        return not categorie or (salon.category is not None and nom_pur(salon.category.name) == nom_pur(categorie))

    def createurs(self, guild):
        return [c for c in guild.voice_channels if self.est_createur(c)]

    def nom_vocal(self, createur, membre):
        libelle = sans_accents(createur.name)
        rang = next((r for r in self.config['rangs'] if r.get('role') and sans_accents(r['role']) in libelle), None)
        icone = rang['emoji'] if rang and rang.get('emoji') else '🔊'
        return f"{icone} {membre.display_name}'s voice"[:100]

    def droits(self, guild, v):
        """Permissions du vocal : celles du salon « ➕ », plus le verrou, la visibilité et les membres choisis."""
        createur = guild.get_channel(v['createur'])
        paires = {}
        for cible, ow in (createur.overwrites.items() if createur else []):
            a, r = ow.pair()
            paires[cible] = [a.value, r.value]
        if guild.default_role not in paires:
            paires[guild.default_role] = [0, 0]
        for cible, paire in paires.items():
            if isinstance(cible, discord.Role) or (isinstance(cible, discord.Object) and cible.type is discord.Role):
                if v['verrouille']:
                    paire[0] &= ~CONNECT
                    paire[1] |= CONNECT
                if v['cache']:
                    paire[0] &= ~VOIR
                    paire[1] |= VOIR

        def membre(ident, autorise, refuse=0):
            paires[guild.get_member(ident) or discord.Object(ident, type=discord.Member)] = [autorise, refuse]

        for ident in v['autorises']:
            membre(ident, INVITE)
        for ident in v['bloques']:
            membre(ident, 0, CONNECT)
        membre(self.bot.user.id, BOT)
        membre(v['proprio'], PROPRIO)
        return {cible: discord.PermissionOverwrite.from_pair(P(a), P(r)) for cible, (a, r) in paires.items()}

    async def appliquer(self, salon, v):
        await salon.edit(overwrites=self.droits(salon.guild, v), reason='Temporary voice settings')

    # ---------- Événements ----------
    async def etat(self, membre, avant, apres):
        if avant.channel == apres.channel:
            return  # micro coupé, partage d'écran…
        async with self.verrou:
            if avant.channel and str(avant.channel.id) in self.d:
                await self.quitte(avant.channel, membre)
            if apres.channel and not membre.bot and self.est_createur(apres.channel):
                await self.rejoint_createur(apres.channel, membre)

    def salon_supprime(self, salon):
        if self.d.pop(str(salon.id), None) is not None:
            self.stock.sauver()

    async def demarrer(self, guild):
        """Au démarrage : supprime les vocaux vidés pendant l'absence du bot et sert ceux qui attendent dans « ➕ »."""
        async with self.verrou:
            for ident, v in list(self.d.items()):
                salon = guild.get_channel(int(ident))
                if salon is None:
                    self.d.pop(ident, None)
                    continue
                humains = [m for m in salon.members if not m.bot]
                if not humains:
                    await self.supprimer(salon)
                elif v['proprio'] not in [m.id for m in humains]:
                    await self.transmettre(salon, v, humains[0])
            self.stock.sauver()
            for createur in self.createurs(guild):
                for membre in list(createur.members):
                    if not membre.bot:
                        await self.rejoint_createur(createur, membre)

    async def rejoint_createur(self, createur, membre):
        if membre.voice is None or membre.voice.channel != createur:
            return
        # Un seul vocal par personne : on le ramène dans le sien
        for ident, v in self.d.items():
            if v['proprio'] == membre.id:
                salon = createur.guild.get_channel(int(ident))
                if salon is not None:
                    try:
                        await membre.move_to(salon)
                        return
                    except discord.HTTPException:
                        break
        await self.creer(createur, membre)

    async def creer(self, createur, membre):
        guild = createur.guild
        v = {'proprio': membre.id, 'createur': createur.id, 'verrouille': False, 'cache': False, 'autorises': [], 'bloques': [], 'panneau': None}
        try:
            salon = await guild.create_voice_channel(
                self.nom_vocal(createur, membre), category=createur.category, overwrites=self.droits(guild, v),
                bitrate=min(createur.bitrate, int(guild.bitrate_limit)), user_limit=0, rtc_region=createur.rtc_region,
                reason=f'Temporary voice of {membre}')
        except discord.RateLimited as limite:
            log.warning('Discord bloque la création de salons sur ce serveur pendant encore %s.', attente(limite.retry_after))
            maintenant = time.monotonic()
            if maintenant - self.dernier_avertissement > 60:
                self.dernier_avertissement = maintenant
                try:
                    await createur.send(f"{emoji(guild, 'attention')} {membre.mention} Discord doesn't let me create new channels right now "
                                        f"(try again in {attente(limite.retry_after)}). Use a normal voice channel meanwhile.",
                                        delete_after=60, allowed_mentions=discord.AllowedMentions(users=True))
                except discord.HTTPException:
                    pass
            return
        except discord.HTTPException:
            log.exception('Création du vocal impossible')
            return
        self.d[str(salon.id)] = v
        self.stock.sauver()
        try:
            await membre.move_to(salon)
        except discord.HTTPException:
            await self.supprimer(salon)  # parti entre-temps
            return
        try:
            message = await salon.send(content=membre.mention, embed=self.embed_panneau(salon, v), view=VuePanneauVocal(self.bot, guild, v),
                                       allowed_mentions=discord.AllowedMentions(users=True))
            v['panneau'] = message.id
            self.stock.sauver()
        except discord.HTTPException:
            log.exception('Panneau du vocal impossible')

    async def quitte(self, salon, membre):
        v = self.d.get(str(salon.id))
        humains = [m for m in salon.members if not m.bot]
        if not humains:
            await self.supprimer(salon)
        elif membre.id == v['proprio']:
            await self.transmettre(salon, v, humains[0])

    async def supprimer(self, salon):
        self.d.pop(str(salon.id), None)
        self.stock.sauver()
        try:
            await salon.delete(reason='Temporary voice empty')
        except discord.NotFound:
            pass
        except discord.HTTPException:
            log.exception('Suppression du vocal impossible')

    async def transmettre(self, salon, v, nouveau):
        v['proprio'] = nouveau.id
        if nouveau.id in v['bloques']:
            v['bloques'].remove(nouveau.id)
        self.stock.sauver()
        try:
            await self.appliquer(salon, v)
            await self.maj_panneau(salon, v)
            await salon.send(f"{emoji(salon.guild, 'couronne')} {nouveau.mention} is now the owner of this voice.",
                             allowed_mentions=discord.AllowedMentions(users=True))
        except discord.HTTPException:
            log.exception('Transmission du vocal impossible')

    # ---------- Panneau ----------
    def embed_panneau(self, salon, v):
        g = salon.guild
        lignes = [
            f"{emoji(g, 'couronne')} Owner: <@{v['proprio']}>",
            f"{emoji(g, 'verrou')} " + ('**Locked**: only allowed members can join' if v['verrouille'] else '**Open**: anyone who can see it can join'),
            f"{emoji(g, 'cacher')} " + ('**Hidden** from the channel list' if v['cache'] else '**Visible** in the channel list'),
            f"{emoji(g, 'limite')} Limit: **{salon.user_limit or 'none'}**",
        ]
        texte = '\n'.join(lignes) + f"\n\n{emoji(g, 'idee')} The voice is deleted when everyone leaves. If the owner leaves, it goes to someone still inside."
        return discord.Embed(title=f"{emoji(g, 'micro')} {echapper(sans_icone(salon.name))}", description=texte, color=self.config['couleur'])

    async def maj_panneau(self, salon, v):
        if not v.get('panneau'):
            return
        try:
            await salon.get_partial_message(v['panneau']).edit(embed=self.embed_panneau(salon, v), view=VuePanneauVocal(self.bot, salon.guild, v))
        except discord.HTTPException:
            pass

    async def verifier(self, i, proprio=True):
        """Le salon et son état si l'interaction vient du panneau d'un vocal temporaire (et du propriétaire)."""
        salon = i.channel
        v = self.d.get(str(salon.id)) if salon else None
        if v is None:
            await i.response.send_message('This panel only works in the chat of a temporary voice.', ephemeral=True)
            return None
        if proprio and i.user.id != v['proprio'] and not est_modo(i, self.config):
            await i.response.send_message(f"{emoji(i.guild, 'verrou')} Only the owner (<@{v['proprio']}>) can do that.", ephemeral=True,
                                          allowed_mentions=discord.AllowedMentions.none())
            return None
        return salon, v

    async def basculer(self, i, cle):
        ok = await self.verifier(i)
        if not ok:
            return
        salon, v = ok
        v[cle] = not v[cle]
        if v[cle]:  # ceux qui sont déjà dedans gardent l'accès
            for m in salon.members:
                if m.id != v['proprio'] and not m.bot and m.id not in v['autorises']:
                    v['autorises'].append(m.id)
        self.stock.sauver()
        await i.response.defer()
        await self.appliquer(salon, v)
        await i.edit_original_response(embed=self.embed_panneau(salon, v), view=VuePanneauVocal(self.bot, i.guild, v))

    async def renommer(self, i, nom):
        ok = await self.verifier(i)
        if not ok:
            return
        salon, v = ok
        await i.response.defer()
        try:
            await salon.edit(name=nom[:100], reason='Temporary voice renamed')
        except discord.RateLimited as limite:
            minutes = max(1, round(limite.retry_after / 60))
            return await i.followup.send(f"{emoji(i.guild, 'sablier')} Discord allows 2 renames every 10 minutes. Try again in about {minutes} min.",
                                         ephemeral=True)
        except discord.HTTPException:
            return await i.followup.send(f"{emoji(i.guild, 'attention')} Discord refused this name.", ephemeral=True)
        await i.edit_original_response(embed=self.embed_panneau(salon, v), view=VuePanneauVocal(self.bot, i.guild, v))

    async def limiter(self, i, texte):
        ok = await self.verifier(i)
        if not ok:
            return
        salon, v = ok
        if not texte.isdigit() or int(texte) > 99:
            return await i.response.send_message('Type a number from 0 to 99 (0 = no limit).', ephemeral=True)
        await i.response.defer()
        await salon.edit(user_limit=int(texte), reason='Temporary voice limit')
        await i.edit_original_response(embed=self.embed_panneau(salon, v), view=VuePanneauVocal(self.bot, i.guild, v))

    async def reclamer(self, i):
        ok = await self.verifier(i, proprio=False)
        if not ok:
            return
        salon, v = ok
        presents = [m.id for m in salon.members]
        if i.user.id == v['proprio']:
            return await i.response.send_message('You already own this voice.', ephemeral=True)
        if i.user.id not in presents:
            return await i.response.send_message('Join this voice first.', ephemeral=True)
        if v['proprio'] in presents:
            return await i.response.send_message(f"<@{v['proprio']}> is still here: only they can give it away.", ephemeral=True,
                                                 allowed_mentions=discord.AllowedMentions.none())
        await i.response.defer()
        await self.transmettre(salon, v, i.user)

    async def choisir(self, i, autoriser):
        ok = await self.verifier(i)
        if not ok:
            return
        salon, v = ok
        ids = [int(x) for x in (i.data or {}).get('values', [])]
        ids = [x for x in ids if x not in (v['proprio'], self.bot.user.id)]
        if not ids:
            return await i.response.send_message("Pick someone else than yourself.", ephemeral=True)
        await i.response.defer()
        for x in ids:
            if autoriser:
                if x in v['bloques']:
                    v['bloques'].remove(x)
                if x not in v['autorises']:
                    v['autorises'].append(x)
            else:
                if x in v['autorises']:
                    v['autorises'].remove(x)
                if x not in v['bloques']:
                    v['bloques'].append(x)
        self.stock.sauver()
        await self.appliquer(salon, v)
        if not autoriser:
            for x in ids:
                m = salon.guild.get_member(x)
                if m and m.voice and m.voice.channel == salon:
                    try:
                        await m.move_to(None, reason='Kicked from a temporary voice')
                    except discord.HTTPException:
                        pass
        noms = ', '.join(f'<@{x}>' for x in ids)
        texte = (f"{emoji(i.guild, 'autoriser')} {noms} can now join." if autoriser
                 else f"{emoji(i.guild, 'expulser')} {noms} kicked and blocked from this voice.")
        await i.edit_original_response(embed=self.embed_panneau(salon, v), view=VuePanneauVocal(self.bot, i.guild, v))
        await i.followup.send(texte, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
