"""Forums suggestions et bugs : votes sc_upvote / sc_downvote sur chaque post, statut choisi par les modos (tag du forum + auteur prévenu)."""
import asyncio
import logging

import discord

from .classement import VueBase
from .outils import EMOJIS, emoji, emoji_bouton, est_modo, est_salon_de, salons_langue

log = logging.getLogger('stormclutch')

# Statuts : clé → (nom du tag, clé de l'émoji, couleur, final ?)
STATUTS = {
    'suggestions': {
        'prevue': ('Planned', 'sablier', 0xFFD166, False),
        'faite': ('Done', 'acceptee', 0x3DDC84, True),
        'refusee': ('Refused', 'refusee', 0xF04747, True),
    },
    'bugs': {
        'confirme': ('Confirmed', 'bug', 0xFFD166, False),
        'corrige': ('Fixed', 'acceptee', 0x3DDC84, True),
        'pasbug': ('Not a bug', 'refusee', 0x747F8D, True),
    },
}
OUVERT = 0x7C5CFF


def type_de(salon, config):
    if not isinstance(salon, discord.ForumChannel):
        return None
    return next((t for t in STATUTS if est_salon_de(salon, t, config)), None)


class VueStatut(VueBase):
    """Boutons du statut, réservés aux modos (un jeu de boutons par type de forum)."""

    def __init__(self, bot, type_, guild=None):
        super().__init__(timeout=None)
        self.bot = bot
        styles = [discord.ButtonStyle.primary, discord.ButtonStyle.success, discord.ButtonStyle.secondary]
        for k, (cle, (nom, cle_emoji, _, _)) in enumerate(STATUTS[type_].items()):
            bouton = discord.ui.Button(label=nom, style=styles[k], emoji=emoji_bouton(guild, cle_emoji), custom_id=f'fo:{type_}:{cle}')
            bouton.callback = self.rappel(cle)
            self.add_item(bouton)

    def rappel(self, cle):
        async def callback(interaction):
            await self.bot.forums.changer(interaction, cle)
        return callback


class Forums:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock

    @property
    def d(self):
        return self.stock.d['forums']

    def vues(self):
        return [VueStatut(self.bot, t) for t in STATUTS]

    # ---------- Nouveau post ----------
    async def nouveau_fil(self, fil):
        forum = fil.parent
        type_ = type_de(forum, self.config)
        if type_ is None or str(fil.id) in self.d or fil.guild.id != self.bot.serveur_id:
            return
        if self.bot.user and fil.owner_id == self.bot.user.id:
            return  # guide épinglé posté par le bot : ni votes ni statut
        guild = fil.guild
        self.d[str(fil.id)] = {'type': type_, 'auteur': fil.owner_id, 'statut': None, 'panneau': None}
        self.stock.sauver()
        # Le message du début du post a le même id que le fil ; il arrive parfois juste après le fil
        depart = fil.get_partial_message(fil.id)
        for essai in range(4):
            try:
                await depart.add_reaction(emoji_bouton(guild, 'vote_pour'))
                await depart.add_reaction(emoji_bouton(guild, 'vote_contre'))
                break
            except discord.NotFound:
                await asyncio.sleep(1 + essai)
            except discord.HTTPException:
                log.exception('Forum : réactions impossibles')
                break
        try:
            panneau = await fil.send(embed=self.embed(guild, type_, None), view=VueStatut(self.bot, type_, guild))
            self.d[str(fil.id)]['panneau'] = panneau.id
            self.stock.sauver()
        except discord.HTTPException:
            log.exception('Forum : panneau impossible')

    def embed(self, guild, type_, statut, modo=None):
        if statut is None:
            quoi = 'idea' if type_ == 'suggestions' else 'report'
            return discord.Embed(color=OUVERT, description=(
                f"{emoji(guild, 'question')} **Status: Open**\n"
                f"Vote with {emoji(guild, 'vote_pour')} / {emoji(guild, 'vote_contre')} on the first message. "
                f"A moderator will update the status of this {quoi} here."))
        nom, cle_emoji, couleur, final = STATUTS[type_][statut]
        texte = f"{emoji(guild, cle_emoji)} **Status: {nom}**" + (f" · by <@{modo}>" if modo else '')
        if final:
            texte += '\nThis post is now locked.'
        return discord.Embed(color=couleur, description=texte)

    # ---------- Statut ----------
    async def changer(self, i, statut):
        fil = i.channel
        x = self.d.get(str(getattr(fil, 'id', 0)))
        if not isinstance(fil, discord.Thread) or x is None:
            return await i.response.send_message('This post is not followed by the bot anymore.', ephemeral=True)
        if not est_modo(i, self.config):
            return await i.response.send_message(f"{emoji(i.guild, 'modo')} Only moderators can change the status.", ephemeral=True)
        guild = i.guild
        type_ = x['type']
        nom, cle_emoji, _, final = STATUTS[type_][statut]
        x['statut'] = statut
        x['modo'] = i.user.id
        self.stock.sauver()
        await i.response.edit_message(embed=self.embed(guild, type_, statut, i.user.id), view=VueStatut(self.bot, type_, guild))
        # Tag du forum : remplace les autres tags de statut, garde ceux choisis par l'auteur
        forum = fil.parent
        noms_statut = {n for n, _, _, _ in STATUTS[type_].values()}
        tags = [t for t in fil.applied_tags if t.name not in noms_statut]
        tag = discord.utils.get(forum.available_tags, name=nom) if forum else None
        if tag:
            tags = [tag] + tags[:4]
        try:
            await fil.edit(applied_tags=tags, locked=final, reason=f'Status: {nom}')
        except discord.HTTPException:
            log.exception('Forum : tag impossible')
        if x.get('auteur') and x['auteur'] != i.user.id:
            quoi = 'suggestion' if type_ == 'suggestions' else 'bug report'
            try:
                await fil.send(f"{emoji(guild, cle_emoji)} <@{x['auteur']}> your {quoi} is now **{nom}**.",
                               allowed_mentions=discord.AllowedMentions(users=True))
            except discord.HTTPException:
                pass

    def oublier(self, fil_id):
        if self.d.pop(str(fil_id), None) is not None:
            self.stock.sauver()

    # ---------- /setup ----------
    async def installer(self, guild):
        lignes = []
        for type_, statuts in STATUTS.items():
            forums = [f for f in salons_langue(guild, type_, self.config).values() if isinstance(f, discord.ForumChannel)]
            if not forums:
                lignes.append(f"{emoji(guild, 'attention')} No « {type_} » forum found")
                continue
            for forum in forums:
                existants = list(forum.available_tags)
                manquants = []
                for nom, cle_emoji, _, _ in statuts.values():
                    if discord.utils.get(existants, name=nom) is None:
                        e = emoji_bouton(guild, cle_emoji)
                        manquants.append(discord.ForumTag(name=nom, emoji=e, moderated=True))
                if not manquants:
                    continue
                if len(existants) + len(manquants) > 20:
                    lignes.append(f"{emoji(guild, 'attention')} {forum.mention}: no room for the status tags (20 tags max)")
                    continue
                try:
                    await forum.edit(available_tags=existants + manquants, reason='Status tags')
                except discord.HTTPException as erreur:
                    lignes.append(f"{emoji(guild, 'attention')} {forum.mention}: tags not added ({erreur.text or erreur.status})")
            lignes.append(f"{emoji(guild, 'accepter')} {type_.capitalize()} forums: " + ', '.join(f.mention for f in forums))
        return lignes


assert all(c in EMOJIS for s in STATUTS.values() for _, c, _, _ in s.values())
