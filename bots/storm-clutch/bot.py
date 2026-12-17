"""Bot du serveur Storm Clutch : leaderboard et vocaux temporaires.

Lancement : python bot.py (après pip install -r requirements.txt et le token dans .env). Voir README.md.
"""
import logging

import discord
from discord import app_commands

from stormclutch.classement import BoutonAvis, Classement, VueClassement, signaler
from stormclutch.commandes import creer_commandes
from stormclutch.config import charger
from stormclutch.stockage import Stockage
from stormclutch.vocaux import Vocaux, VuePanneauVocal
from stormclutch.outils import trouver_salon

log = logging.getLogger('stormclutch')


class Arbre(app_commands.CommandTree):
    async def on_error(self, interaction, erreur):
        await signaler(interaction, getattr(erreur, 'original', erreur))


class StormClutch(discord.Client):
    def __init__(self, config):
        intents = discord.Intents.none()
        intents.guilds = True
        intents.voice_states = True
        intents.emojis_and_stickers = True
        super().__init__(intents=intents, allowed_mentions=discord.AllowedMentions.none(), max_ratelimit_timeout=30.0,
                         activity=discord.Game(name=config['nom']))
        self.config = config
        self.stock = Stockage(config['dossier'])
        self.tree = Arbre(self)
        self.classement = Classement(self)
        self.vocaux = Vocaux(self)
        self.serveur_id = None
        self.commandes_envoyees = False

    async def setup_hook(self):
        # Boutons et menus des anciens messages : ils marchent encore après un redémarrage
        self.add_view(VueClassement(self))
        self.add_view(VuePanneauVocal(self))
        self.add_dynamic_items(BoutonAvis)
        creer_commandes(self)

    def choisir_serveur(self):
        if self.config['guild_id']:
            return self.get_guild(int(self.config['guild_id']))
        if len(self.guilds) == 1:
            return self.guilds[0]
        # Plusieurs serveurs : celui qui a le salon des soumissions
        return next((g for g in self.guilds if trouver_salon(g, self.config['salons']['soumissions'])), None)

    async def on_ready(self):
        guild = self.choisir_serveur()
        if guild is None:
            log.error("Serveur introuvable : invite le bot sur le serveur, ou indique GUILD_ID dans .env.")
            return
        self.serveur_id = guild.id
        if not self.commandes_envoyees:
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            self.commandes_envoyees = True
        await self.vocaux.demarrer(guild)
        log.info('Connecté en tant que %s sur « %s » (%d salon(s) « ➕ »).', self.user, guild.name, len(self.vocaux.createurs(guild)))

    async def on_voice_state_update(self, membre, avant, apres):
        if membre.guild.id == self.serveur_id:
            await self.vocaux.etat(membre, avant, apres)

    async def on_guild_channel_delete(self, salon):
        self.vocaux.salon_supprime(salon)


def main():
    config = charger()
    if not config['token']:
        raise SystemExit("Il manque le token : copie .env.exemple en .env et colle le token du bot après DISCORD_TOKEN=.")
    StormClutch(config).run(config['token'], root_logger=True)


if __name__ == '__main__':
    main()
