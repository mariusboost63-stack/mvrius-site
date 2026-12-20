"""/lfg dans les salons cherche-mate : carte avec plateforme, région, rang et vocal ; boutons Join et Close ; expire au bout d'une heure."""
import logging
import time
from datetime import datetime, timezone

import discord

from .classement import VueBase
from .aide import commande
from .outils import echapper, emoji, emoji_bouton, emoji_libre, est_modo, est_modo_membre, est_salon_de, langue_de, rtl, salons_langue

log = logging.getLogger('stormclutch')
DUREE = 3600
AVERTISSEMENT = 60  # le message « utilise /lfg » disparaît au bout d'une minute
TEXTE_FILTRE = {
    'en': "{membre} this channel is only for team searches: use {lfg} to post yours. Your message was deleted.",
    'fr': "{membre} ce salon sert uniquement aux recherches de mates : utilise {lfg} pour poster la tienne. Ton message a été supprimé.",
    'es': "{membre} este canal es solo para buscar compañeros: usa {lfg} para publicar tu búsqueda. Tu mensaje fue eliminado.",
    'ar': "{membre} هذه القناة مخصصة للبحث عن زملاء فقط: استخدم {lfg} لنشر طلبك. تم حذف رسالتك.",
}


class VueLfg(VueBase):
    def __init__(self, bot, guild=None, vocal=None):
        super().__init__(timeout=None)
        self.bot = bot
        self.rejoindre.emoji = emoji_bouton(guild, 'equipe')
        self.fermer.emoji = emoji_bouton(guild, 'refuser')
        if vocal is not None:
            self.add_item(discord.ui.Button(label='Voice', emoji=emoji_bouton(guild, 'micro'), url=vocal.jump_url))

    @discord.ui.button(label='Join', style=discord.ButtonStyle.success, custom_id='lfg:rejoindre')
    async def rejoindre(self, interaction, bouton):
        await self.bot.lfg.rejoindre(interaction)

    @discord.ui.button(label='Close', style=discord.ButtonStyle.secondary, custom_id='lfg:fermer')
    async def fermer(self, interaction, bouton):
        await self.bot.lfg.fermer_bouton(interaction)


class Lfg:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock
        self.avertis = {}  # membre → dernier avertissement « utilise /lfg »
        self.droits_signales = False

    @property
    def d(self):
        return self.stock.d['lfg']

    def plateformes(self, guild, membre):
        noms = {r.name for r in getattr(membre, 'roles', [])}
        vus, sortie = set(), []
        for nom, nom_emoji in self.config['plateformes'].items():
            if nom in noms:
                icone = emoji_libre(guild, nom_emoji, '🎮')
                sortie.append(f'{icone} {nom}' if icone not in vus else nom)
                vus.add(icone)
        return ' · '.join(sortie)

    def region(self, membre):
        noms = [r.name for r in getattr(membre, 'roles', [])]
        return next((r for r in self.config['regions'] if r in noms), None)

    def embed(self, guild, x, membre, etat=None):
        cl = self.bot.classement
        nom = membre.display_name if membre else x.get('nom', 'Someone')
        total = x['places'] + 1
        joueurs = [x['auteur']] + x['joueurs']
        couleurs = {None: self.config['couleur'], 'complet': 0x3DDC84, 'ferme': 0x747F8D, 'expire': 0x747F8D}
        titres = {None: f"is looking for {x['places']} mate{'s' if x['places'] > 1 else ''}", 'complet': 'has a full team',
                  'ferme': 'closed the search', 'expire': 'search expired'}
        embed = discord.Embed(title=f"{emoji(guild, 'eclair')} {nom} {titres[etat]}", color=couleurs[etat],
                              description=echapper(x['note']) if x.get('note') else None)
        if membre:
            embed.set_thumbnail(url=membre.display_avatar.url)
        plateformes = self.plateformes(guild, membre)
        if plateformes:
            embed.add_field(name='Platform', value=plateformes)
        region = self.region(membre)
        if region:
            embed.add_field(name='Region', value=f"{emoji(guild, 'carte')} {region}")
        _, place = cl.place_de(x['auteur'])
        if place:
            embed.add_field(name='Rank', value=cl.texte_rang(guild, place['rang']))
        if x.get('vocal'):
            embed.add_field(name='Voice', value=f"<#{x['vocal']}>")
        embed.add_field(name=f"Players {len(joueurs)}/{total}", inline=False,
                        value='\n'.join(f"{emoji(guild, 'puce')} <@{u}>" for u in joueurs))
        if etat is None:
            embed.set_footer(text='Expires')
            embed.timestamp = datetime.fromtimestamp(x['fin'], timezone.utc)
        return embed

    def salons(self, guild):
        return salons_langue(guild, 'mates', self.config)

    async def filtrer(self, message):
        """Salons cherche-mate : seules les cartes /lfg restent. Renvoie True si le message a été supprimé."""
        salon = message.channel
        if (message.guild is None or message.author.bot or message.webhook_id or not isinstance(salon, discord.TextChannel)
                or message.type not in (discord.MessageType.default, discord.MessageType.reply)
                or not est_salon_de(salon, 'mates', self.config) or est_modo_membre(message.author, self.config)):
            return False
        try:
            await message.delete()
        except discord.NotFound:
            return True
        except discord.HTTPException as erreur:
            if not self.droits_signales:
                self.droits_signales = True
                log.warning("Cherche-mate : impossible de supprimer les messages dans #%s (%s). Donne au bot « Gérer les messages ».",
                            salon.name, erreur.status)
            return False
        maintenant = time.monotonic()
        if maintenant - self.avertis.get(message.author.id, float('-inf')) < AVERTISSEMENT:
            return True  # déjà prévenu il y a moins d'une minute
        self.avertis[message.author.id] = maintenant
        langue = langue_de(salon, self.config)
        texte = TEXTE_FILTRE.get(langue, TEXTE_FILTRE['en'])
        try:
            await salon.send(rtl(f"{emoji(message.guild, 'attention')} " + texte.format(membre=message.author.mention, lfg=commande(self.bot, 'lfg')), langue),
                             delete_after=AVERTISSEMENT, allowed_mentions=discord.AllowedMentions(users=[message.author]))
        except discord.HTTPException:
            pass
        return True

    async def creer(self, i, places, note):
        guild = i.guild
        salons = self.salons(guild)
        if i.channel_id not in {s.id for s in salons.values()}:
            liens = ' '.join(s.mention for s in salons.values()) or 'the « find mates » channels'
            return await i.response.send_message(f"{emoji(guild, 'fleche')} Use `/lfg` in {liens}.", ephemeral=True)
        membre = i.user
        vocal = membre.voice.channel if isinstance(membre, discord.Member) and membre.voice and membre.voice.channel else None
        await i.response.defer(ephemeral=True, thinking=True)
        # Une seule recherche ouverte par personne
        for cle, ancien in list(self.d.items()):
            if ancien['auteur'] == membre.id:
                await self.clore(guild, cle, 'ferme')
        x = {'salon': i.channel_id, 'message': None, 'auteur': membre.id, 'nom': membre.display_name, 'places': places, 'joueurs': [],
             'note': note or '', 'vocal': vocal.id if vocal else None, 'fin': int(time.time()) + DUREE}
        try:
            message = await i.channel.send(embed=self.embed(guild, x, membre), view=VueLfg(self.bot, guild, vocal))
        except discord.HTTPException as erreur:
            return await i.followup.send(f"{emoji(guild, 'attention')} I can't post here ({erreur.text or erreur.status}).", ephemeral=True)
        x['message'] = message.id
        self.d[str(message.id)] = x
        self.stock.sauver()
        await i.followup.send(f"{emoji(guild, 'acceptee')} Posted! It closes when your team is full, or in 1 hour.", ephemeral=True)

    async def rejoindre(self, i):
        guild = i.guild
        cle = str(i.message.id)
        x = self.d.get(cle)
        if x is None:
            return await i.response.send_message('This search is over.', ephemeral=True)
        if i.user.id == x['auteur']:
            return await i.response.send_message("That's your own search.", ephemeral=True)
        if i.user.id in x['joueurs']:
            x['joueurs'].remove(i.user.id)
            texte = f"{emoji(guild, 'refusee')} You left the group."
        else:
            if len(x['joueurs']) >= x['places']:
                return await i.response.send_message('The team is already full.', ephemeral=True)
            x['joueurs'].append(i.user.id)
            texte = f"{emoji(guild, 'acceptee')} You joined <@{x['auteur']}>'s group." + (f" Hop in <#{x['vocal']}>!" if x.get('vocal') else '')
        self.stock.sauver()
        auteur = guild.get_member(x['auteur'])
        if len(x['joueurs']) >= x['places']:
            await i.response.send_message(texte, ephemeral=True)
            await self.clore(guild, cle, 'complet')
            return
        vocal = guild.get_channel(x['vocal']) if x.get('vocal') else None
        await i.response.edit_message(embed=self.embed(guild, x, auteur), view=VueLfg(self.bot, guild, vocal))
        await i.followup.send(texte, ephemeral=True)

    async def fermer_bouton(self, i):
        x = self.d.get(str(i.message.id))
        if x is None:
            return await i.response.send_message('This search is over.', ephemeral=True)
        if i.user.id != x['auteur'] and not est_modo(i, self.config):
            return await i.response.send_message('Only the player who posted it can close it.', ephemeral=True)
        await i.response.defer()
        await self.clore(i.guild, str(i.message.id), 'ferme')

    async def clore(self, guild, cle, etat):
        x = self.d.pop(cle, None)
        if x is None:
            return
        self.stock.sauver()
        salon = guild.get_channel_or_thread(x['salon'])
        if salon is None:
            return
        try:
            await salon.get_partial_message(x['message']).edit(embed=self.embed(guild, x, guild.get_member(x['auteur']), etat), view=None)
        except discord.HTTPException:
            pass
        if etat == 'complet':
            joueurs = [x['auteur']] + x['joueurs']
            texte = f"{emoji(guild, 'gg')} Team ready: " + ' '.join(f'<@{u}>' for u in joueurs) + (f" · {emoji(guild, 'micro')} <#{x['vocal']}>" if x.get('vocal') else '')
            try:
                await salon.send(texte, allowed_mentions=discord.AllowedMentions(users=True),
                                 reference=salon.get_partial_message(x['message']).to_reference(fail_if_not_exists=False))
            except discord.HTTPException:
                pass

    async def tic(self, guild):
        maintenant = time.time()
        for cle, x in list(self.d.items()):
            if x['fin'] <= maintenant:
                await self.clore(guild, cle, 'expire')
