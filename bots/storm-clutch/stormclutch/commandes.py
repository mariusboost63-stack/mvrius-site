"""Commandes slash : /submit et /rank pour tous, /lb pour les modos."""
from typing import Optional

import discord
from discord import app_commands

from .classement import ModalSoumission
from .outils import emoji, est_modo

SCORE_MAX = 999_999_999_999


def creer_commandes(bot):
    cl = bot.classement
    config = bot.config
    choix_rangs = [app_commands.Choice(name=r['nom'], value=r['nom']) for r in reversed(config['rangs'])]
    nom_score = config['score']['nom']

    @app_commands.command(name='submit', description='Submit your rank for the leaderboard')
    @app_commands.describe(screenshot='Screenshot of your rank (leave everything empty to open the form)', rank='Your rank',
                           score=f'Your {nom_score.lower()}')
    @app_commands.choices(rank=choix_rangs)
    @app_commands.guild_only()
    async def submit(i: discord.Interaction, screenshot: Optional[discord.Attachment] = None,
                     rank: Optional[app_commands.Choice[str]] = None, score: Optional[app_commands.Range[int, 0, SCORE_MAX]] = None):
        if screenshot is None and rank is None:
            return await i.response.send_modal(ModalSoumission(cl, i.guild))
        if screenshot is None or rank is None:
            return await i.response.send_message('Add your **screenshot** and your **rank**, or type `/submit` alone to open the form.', ephemeral=True)
        await cl.soumettre(i, rank.value, '' if score is None else str(score), screenshot)

    @app_commands.command(name='rank', description='See your place on the leaderboard (or someone else’s)')
    @app_commands.describe(player='Player to look up (you by default)')
    @app_commands.guild_only()
    async def rank(i: discord.Interaction, player: Optional[discord.Member] = None):
        await cl.montrer_place(i, player or i.user)

    lb = app_commands.Group(name='lb', description='Leaderboard tools (moderators)', guild_only=True,
                            default_permissions=discord.Permissions(manage_roles=True))

    async def refuser_non_modo(i):
        if est_modo(i, config):
            return False
        await i.response.send_message(f"{emoji(i.guild, 'modo')} Moderators only.", ephemeral=True)
        return True

    @lb.command(name='setup', description='Post or refresh the rules, the guide, the submit panel, the leaderboard and the hall of fame')
    async def setup(i: discord.Interaction):
        if not await refuser_non_modo(i):
            await cl.installer(i)

    @lb.command(name='set', description='Put a player on the leaderboard by hand')
    @app_commands.describe(player='Player', rank='Rank', score=nom_score)
    @app_commands.choices(rank=choix_rangs)
    async def fixer(i: discord.Interaction, player: discord.Member, rank: app_commands.Choice[str],
                    score: Optional[app_commands.Range[int, 0, SCORE_MAX]] = None):
        if not await refuser_non_modo(i):
            await cl.fixer(i, player, rank.value, score)

    @lb.command(name='remove', description='Remove a player from the leaderboard')
    @app_commands.describe(player='Player')
    async def retirer(i: discord.Interaction, player: discord.Member):
        if not await refuser_non_modo(i):
            await cl.retirer(i, player)

    @lb.command(name='season-end', description='Close the season: podium to the hall of fame, then empty the leaderboard')
    async def fin_saison(i: discord.Interaction):
        if not await refuser_non_modo(i):
            await cl.proposer_fin_saison(i)

    for commande in (submit, rank, lb):
        bot.tree.add_command(commande)
