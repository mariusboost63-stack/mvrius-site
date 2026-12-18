"""Boosts : carte de remerciement (avatar, pseudo) dans 🚀・boosters à chaque boost du serveur."""
import asyncio
import io
import logging
import time

import discord

from . import bienvenue
from .outils import emoji, nombre, trouver_salon

log = logging.getLogger('stormclutch')
DELAI = 2  # le temps que Discord envoie le nouveau nombre de boosts
ANTI_DOUBLON = 600  # message système + mise à jour du membre pour le même boost
TYPES = {discord.MessageType.premium_guild_subscription, discord.MessageType.premium_guild_tier_1,
         discord.MessageType.premium_guild_tier_2, discord.MessageType.premium_guild_tier_3}
PALIERS = [(1, 2), (2, 7), (3, 14)]  # niveau du serveur → boosts nécessaires
ROSE = 0xFF73FA


class VueBoost(discord.ui.LayoutView):
    def __init__(self, guild, membre, image, nom_serveur):
        super().__init__(timeout=None)
        n, niveau = guild.premium_subscription_count or 0, guild.premium_tier
        progres = ''
        suivant = next(((nv, besoin) for nv, besoin in PALIERS if nv > niveau), None)
        if suivant and suivant[1] > n:
            progres = f" · **{suivant[1] - n}** more for level {suivant[0]}"
        elements = [discord.ui.MediaGallery(discord.MediaGalleryItem('attachment://boost.png'))] if image else []
        elements.append(discord.ui.TextDisplay(
            f"## {emoji(guild, 'fusee')} Thank you for the boost!\n"
            f"{membre.mention} just boosted **{nom_serveur}** {emoji(guild, 'coeur')}\n"
            f"-# {emoji(guild, 'etincelles')} The server now has **{nombre(n)} boost{'s' if n != 1 else ''}** · level **{niveau}**{progres}"))
        self.add_item(discord.ui.Container(*elements, accent_colour=ROSE))


class Boosts:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.derniers = {}  # membre → dernier remerciement

    def salon(self, guild):
        return trouver_salon(guild, self.config['salons']['boosts']) or guild.system_channel

    async def message(self, message):
        """Message système « X a boosté le serveur »."""
        if message.guild is not None and message.type in TYPES and isinstance(message.author, discord.Member):
            await self.remercier(message.author)

    async def membre_maj(self, avant, apres):
        """Premier boost d'un membre : premium_since apparaît (marche même sans message système)."""
        if avant.premium_since is None and apres.premium_since is not None:
            await self.remercier(apres)

    async def remercier(self, membre):
        guild = membre.guild
        if membre.bot or guild.id != self.bot.serveur_id:
            return
        maintenant = time.monotonic()
        if maintenant - self.derniers.get(membre.id, float('-inf')) < ANTI_DOUBLON:
            return
        self.derniers[membre.id] = maintenant
        salon = self.salon(guild)
        if salon is None:
            log.warning('Boost de %s : pas de salon « %s » ni de salon système.', membre, self.config['salons']['boosts'])
            return
        await asyncio.sleep(DELAI)
        fichier = None
        if bienvenue.Image is not None:
            try:
                octets = await membre.display_avatar.replace(size=256, static_format='png').read()
            except (discord.HTTPException, ValueError):
                octets = None
            nom = membre.display_name if bienvenue.lisible(membre.display_name) else (membre.name if bienvenue.lisible(membre.name) else 'Booster')
            try:
                image = await asyncio.to_thread(bienvenue.carte_image, 'boost.png', octets, 'THANK YOU', nom, f"for boosting {self.config['nom']}!",
                                                (255, 143, 250), (233, 213, 255))
                fichier = discord.File(io.BytesIO(image), filename='boost.png')
            except Exception:  # noqa: BLE001
                log.exception('Boost : image impossible')
        try:
            await salon.send(view=VueBoost(guild, membre, fichier is not None, self.config['nom']), files=[fichier] if fichier else [],
                             allowed_mentions=discord.AllowedMentions(users=[membre]))
        except discord.HTTPException:
            log.exception('Boost : message impossible')
