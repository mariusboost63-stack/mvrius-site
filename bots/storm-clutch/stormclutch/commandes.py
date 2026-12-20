"""Commandes slash.

Pour tous : /help, /submit, /rank, /top, /lfg, /stats, /profile, /level, /levels, /mapcode, /report (et « Report message »), /duel, /duels.
Modos : /setup, /rules, /mapcode-set, /tournament, /lb (set, remove, season-end), /announce, /giveaway (start, end, reroll), /youtube (add, remove, list).
"""
import logging
from typing import Optional

import discord
from discord import app_commands

from .aide import aide
from .profil import fixer_mapcode, installer_mapcode, mapcode, profil
from .tournois import FORMATS
from . import bio, visibilite
from .classement import ModalSoumission
from .outils import attente, echapper, emoji, est_modo, salons_langue, trouver_role, trouver_salon

log = logging.getLogger('stormclutch')
SCORE_MAX = 999_999_999_999
MODOS = discord.Permissions(manage_roles=True)


def creer_commandes(bot):
    cl = bot.classement
    config = bot.config
    choix_rangs = [app_commands.Choice(name=r['nom'], value=r['nom']) for r in reversed(config['rangs'])]
    choix_plateformes = [app_commands.Choice(name=g, value=g) for g in cl.groupes_plateformes()][:25]
    choix_regions = [app_commands.Choice(name=r, value=r) for r in config['regions']][:25]
    nom_score = config['score']['nom']

    async def refuser_non_modo(i):
        if est_modo(i, config):
            return False
        await i.response.send_message(f"{emoji(i.guild, 'modo')} Moderators only.", ephemeral=True)
        return True

    # ---------- Pour tous ----------
    @app_commands.command(name='submit', description='Submit your rank for the leaderboard')
    @app_commands.describe(screenshot='Screenshot of your rank (leave everything empty to open the form)', rank='Your rank',
                           username='Your Fortnite username, as on your screenshot', score=f'Your {nom_score.lower()}')
    @app_commands.choices(rank=choix_rangs)
    @app_commands.guild_only()
    async def submit(i: discord.Interaction, screenshot: Optional[discord.Attachment] = None,
                     rank: Optional[app_commands.Choice[str]] = None, username: Optional[app_commands.Range[str, 2, 32]] = None,
                     score: Optional[app_commands.Range[int, 0, SCORE_MAX]] = None):
        if screenshot is None and rank is None and username is None:
            return await i.response.send_modal(ModalSoumission(cl, i.guild, i.user))
        if screenshot is None or rank is None or username is None:
            return await i.response.send_message('Add your **screenshot**, your **rank** and your **username**, or type `/submit` alone to open the form.',
                                                 ephemeral=True)
        await cl.soumettre(i, rank.value, '' if score is None else str(score), screenshot, username)

    @app_commands.command(name='rank', description='See your place on the leaderboard (or someone else’s)')
    @app_commands.describe(player='Player to look up (you by default)')
    @app_commands.guild_only()
    async def rank(i: discord.Interaction, player: Optional[discord.Member] = None):
        await cl.montrer_place(i, player or i.user)

    @app_commands.command(name='top', description='Leaderboard by platform or region')
    @app_commands.describe(platform='Only players with this platform role', region='Only players with this region role')
    @app_commands.choices(platform=choix_plateformes, region=choix_regions)
    @app_commands.guild_only()
    async def top(i: discord.Interaction, platform: Optional[app_commands.Choice[str]] = None, region: Optional[app_commands.Choice[str]] = None):
        await cl.top(i, platform and platform.value, region and region.value)

    @app_commands.command(name='lfg', description='Look for mates (in the find-mates channels)')
    @app_commands.describe(players='How many mates you need', note='Mode, level, mic… (optional)')
    @app_commands.guild_only()
    async def lfg(i: discord.Interaction, players: app_commands.Range[int, 1, 9], note: Optional[app_commands.Range[str, 1, 200]] = None):
        await bot.lfg.creer(i, players, note)

    @app_commands.command(name='stats', description='Server activity over the last 7 days, and yours')
    @app_commands.guild_only()
    async def stats(i: discord.Interaction):
        await bot.stats.commande(i)

    @app_commands.command(name='help', description='What the bot can do for you')
    @app_commands.guild_only()
    async def help_(i: discord.Interaction):
        await aide(bot, i)

    @app_commands.command(name='profile', description='Your player card (or someone else’s)')
    @app_commands.describe(player='Player (you by default)')
    @app_commands.guild_only()
    async def profile(i: discord.Interaction, player: Optional[discord.Member] = None):
        await profil(bot, i, player or i.user)

    @app_commands.command(name='level', description='Your activity level and XP (or someone else’s)')
    @app_commands.describe(player='Player (you by default)')
    @app_commands.guild_only()
    async def level(i: discord.Interaction, player: Optional[discord.Member] = None):
        await bot.niveaux.commande(i, player or i.user)

    @app_commands.command(name='levels', description='The most active members and the level roles')
    @app_commands.guild_only()
    async def levels(i: discord.Interaction):
        await bot.niveaux.classement(i)

    @app_commands.command(name='mapcode', description='The Storm Clutch map code, ready to copy')
    @app_commands.guild_only()
    async def mapcode_(i: discord.Interaction):
        await mapcode(bot, i)

    @app_commands.command(name='report', description='Report a member to the moderators (only they will see it)')
    @app_commands.describe(player='Member to report', reason='What happened', proof='Screenshot (optional)')
    @app_commands.guild_only()
    async def report(i: discord.Interaction, player: discord.Member, reason: app_commands.Range[str, 3, 500],
                     proof: Optional[discord.Attachment] = None):
        await bot.signalements.commande(i, player, reason, proof)

    @app_commands.context_menu(name='Report message')
    @app_commands.guild_only()
    async def report_message(i: discord.Interaction, message: discord.Message):
        await bot.signalements.depuis_message(i, message)

    @app_commands.command(name='duel', description='Challenge a player to a 1v1')
    @app_commands.describe(opponent='Who you want to fight', note='Mode, rules… (optional)')
    @app_commands.guild_only()
    async def duel(i: discord.Interaction, opponent: discord.Member, note: Optional[app_commands.Range[str, 1, 200]] = None):
        await bot.duels.defier(i, opponent, note)

    @app_commands.command(name='duels', description='The 1v1 Elo ranking')
    @app_commands.guild_only()
    async def duels(i: discord.Interaction):
        await bot.duels.classement(i)

    # ---------- Modos ----------
    @app_commands.command(name='mapcode-set', description='Save the map code and post it in #map-code (moderators)')
    @app_commands.describe(code='Island code, like 1234-5678-9012', link='Page of the map on fortnite.com (optional)')
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_roles=True)
    async def mapcode_set(i: discord.Interaction, code: app_commands.Range[str, 14, 14], link: Optional[app_commands.Range[str, 9, 300]] = None):
        if not await refuser_non_modo(i):
            await fixer_mapcode(bot, i, code, link)

    tournoi = app_commands.Group(name='tournament', description='Tournaments (moderators)', guild_only=True, default_permissions=MODOS)

    @tournoi.command(name='create', description='Open registrations for a tournament in this channel')
    @app_commands.describe(name='Tournament name', size='Max players or teams', team_size='Players per team',
                           prize='Prize (optional)', starts='When it starts, e.g. Saturday 8 PM CET (optional)')
    @app_commands.choices(size=[app_commands.Choice(name=str(n), value=n) for n in (4, 8, 16, 32)],
                          team_size=[app_commands.Choice(name=f'{nom} ({n})', value=n) for n, nom in FORMATS.items()])
    async def to_create(i: discord.Interaction, name: app_commands.Range[str, 2, 60], size: app_commands.Choice[int],
                        team_size: app_commands.Choice[int], prize: Optional[app_commands.Range[str, 1, 100]] = None,
                        starts: Optional[app_commands.Range[str, 1, 80]] = None):
        if not await refuser_non_modo(i):
            await bot.tournois.creer(i, name, size.value, team_size.value, prize, starts)

    @tournoi.command(name='start', description='Close registrations and post the bracket')
    async def to_start(i: discord.Interaction):
        if not await refuser_non_modo(i):
            await bot.tournois.lancer(i)

    @tournoi.command(name='cancel', description='Cancel the tournament')
    async def to_cancel(i: discord.Interaction):
        if not await refuser_non_modo(i):
            await bot.tournois.annuler(i)

    async def to_equipes(i: discord.Interaction, courant: str):
        return [app_commands.Choice(name=n, value=k) for n, k in bot.tournois.choix_equipes() if courant.lower() in n.lower()][:25]

    @tournoi.command(name='remove', description='Remove a registration (before the start)')
    @app_commands.describe(entry='Player or team')
    @app_commands.autocomplete(entry=to_equipes)
    async def to_remove(i: discord.Interaction, entry: int):
        if not await refuser_non_modo(i):
            await bot.tournois.retirer(i, entry)

    @app_commands.command(name='rules', description='Post the server rules in this channel, with a Translate button (moderators)')
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_roles=True)
    async def rules(i: discord.Interaction):
        if not await refuser_non_modo(i):
            await bot.reglement.publier(i)

    @app_commands.command(name='setup', description='Post or refresh every bot message and check the server (moderators)')
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_roles=True)
    async def setup(i: discord.Interaction):
        if await refuser_non_modo(i):
            return
        await i.response.defer(ephemeral=True, thinking=True)
        guild = i.guild
        lignes = []
        for nom, etape in (('Leaderboard', cl.installer), ('Applications', bot.candidatures.installer), ('Forums', bot.forums.installer),
                           ('Map code', lambda g: installer_mapcode(bot, g)), ('Pinned guides', bot.epingles.installer),
                           ('Level roles', bot.niveaux.installer), ('Stat counters', bot.stats.installer), ('Bot bio', lambda g: bio.maj(bot, g))):
            try:
                resultat = await etape(guild)
            except discord.RateLimited as limite:
                resultat = f"{emoji(guild, 'attention')} {nom}: Discord says wait {attente(limite.retry_after)}, then run `/setup` again."
            except Exception:  # noqa: BLE001 — on continue avec les autres étapes
                log.exception('/setup : %s', nom)
                resultat = f"{emoji(guild, 'attention')} {nom}: error (see the bot console)"
            if resultat is not None:
                lignes += resultat if isinstance(resultat, list) else [resultat]
        lignes += verifications(guild)
        # Plusieurs embeds si le compte rendu est long (4 000 caractères par embed)
        blocs = ['']
        for ligne in lignes:
            ligne = ligne[:3900]
            if len(blocs[-1]) + len(ligne) + 1 > 3900:
                blocs.append('')
            blocs[-1] += ('\n' if blocs[-1] else '') + ligne
        embeds = [discord.Embed(description=b, color=config['couleur']) for b in blocs[:10]]
        embeds[0].title = f"{emoji(guild, 'eclair')} Setup"
        await i.followup.send(embeds=embeds, ephemeral=True)

    def verifications(guild):
        lignes = []
        manquent = [cle for cle in ('bienvenue', 'reglement', 'roles', 'activite', 'mods') if trouver_salon(guild, config['salons'][cle]) is None]
        if manquent:
            lignes.append(f"{emoji(guild, 'attention')} Channels not found: " + ', '.join(f"#{config['salons'][c]}" for c in manquent))
        for cle in ('annonces', 'patch', 'avenir', 'socials', 'clips', 'mates'):
            trouves = salons_langue(guild, cle, config)
            if len(trouves) < len(config['langues']):
                absents = [code.upper() for code in config['langues'] if code not in trouves]
                lignes.append(f"{emoji(guild, 'attention')} « {cle} » not found for: {', '.join(absents)}")
        for nom in config['pings'].values():
            if trouver_role(guild, nom) is None:
                lignes.append(f"{emoji(guild, 'attention')} Role « {nom} » not found")
        if not bot.intents.members:
            lignes.append(f"{emoji(guild, 'attention')} **Server Members Intent** is off (Developer Portal → Bot): "
                          "no welcome card, no join stats.")
        lignes += visibilite.verifier(guild, config)
        lignes.append(f"{emoji(guild, 'acceptee')} Done.")
        return lignes

    lb = app_commands.Group(name='lb', description='Leaderboard tools (moderators)', guild_only=True, default_permissions=MODOS)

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

    @lb.command(name='season-end', description='Close the season: save the podium, then empty the leaderboard')
    async def fin_saison(i: discord.Interaction):
        if not await refuser_non_modo(i):
            await cl.proposer_fin_saison(i)

    @app_commands.command(name='announce', description='Post an announcement in every language at once (moderators)')
    @app_commands.describe(type='Which channels', ping='Role to ping (optional)', image='Image under the text (optional)')
    @app_commands.choices(
        type=[app_commands.Choice(name='📢 Announcements', value='annonces'), app_commands.Choice(name='🛠️ Patch notes', value='patch'),
              app_commands.Choice(name='⏳ Coming soon', value='avenir'), app_commands.Choice(name='📱 Socials', value='socials')],
        ping=[app_commands.Choice(name=f'@{nom}', value=cle) for cle, nom in config['pings'].items()])
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_roles=True)
    async def announce(i: discord.Interaction, type: app_commands.Choice[str], ping: Optional[app_commands.Choice[str]] = None,
                       image: Optional[discord.Attachment] = None):
        if not await refuser_non_modo(i):
            await bot.annonces.ouvrir(i, type.value, ping and ping.value, image)

    giveaway = app_commands.Group(name='giveaway', description='Giveaways (moderators)', guild_only=True, default_permissions=MODOS)

    @giveaway.command(name='start', description='Start a giveaway in this channel')
    @app_commands.describe(prize='What people can win', duration='How long: 30m, 2h, 1d, 1d12h…', winners='Number of winners',
                           ping=f"Ping @{config['pings']['giveaway']}")
    async def gw_start(i: discord.Interaction, prize: app_commands.Range[str, 1, 200], duration: str,
                       winners: app_commands.Range[int, 1, 20] = 1, ping: bool = False):
        if not await refuser_non_modo(i):
            await bot.giveaways.lancer(i, prize, duration, winners, ping)

    async def gw_actifs(i: discord.Interaction, courant: str):
        return [app_commands.Choice(name=n[:100], value=v) for n, v in bot.giveaways.choix(True) if courant.lower() in n.lower()][:25]

    async def gw_finis(i: discord.Interaction, courant: str):
        return [app_commands.Choice(name=n[:100], value=v) for n, v in bot.giveaways.choix(False) if courant.lower() in n.lower()][:25]

    @giveaway.command(name='end', description='End a giveaway now and draw the winners')
    @app_commands.describe(giveaway='Running giveaway')
    @app_commands.autocomplete(giveaway=gw_actifs)
    async def gw_end(i: discord.Interaction, giveaway: str):
        if not await refuser_non_modo(i):
            await bot.giveaways.terminer_commande(i, giveaway)

    @giveaway.command(name='reroll', description='Draw new winners for an ended giveaway')
    @app_commands.describe(giveaway='Ended giveaway', winners='How many new winners')
    @app_commands.autocomplete(giveaway=gw_finis)
    async def gw_reroll(i: discord.Interaction, giveaway: str, winners: app_commands.Range[int, 1, 20] = 1):
        if not await refuser_non_modo(i):
            await bot.giveaways.relancer(i, giveaway, winners)

    youtube = app_commands.Group(name='youtube', description='YouTube channels posted in socials (moderators)', guild_only=True,
                                 default_permissions=MODOS)

    @youtube.command(name='add', description='Post the new videos of a YouTube channel in socials')
    @app_commands.describe(channel='Channel link (youtube.com/@name), @name or id (UC…)')
    async def yt_add(i: discord.Interaction, channel: app_commands.Range[str, 2, 200]):
        if await refuser_non_modo(i):
            return
        await i.response.defer(ephemeral=True, thinking=True)
        resultat = await bot.youtube.ajouter(channel)
        if isinstance(resultat, str):
            return await i.followup.send(f"{emoji(i.guild, 'attention')} {resultat}", ephemeral=True)
        _, nom = resultat
        await i.followup.send(f"{emoji(i.guild, 'acceptee')} **{echapper(nom)}** followed: its next videos will be posted in socials.", ephemeral=True)

    async def yt_suivies(i: discord.Interaction, courant: str):
        return [app_commands.Choice(name=x['nom'][:100], value=cid) for cid, x in bot.youtube.d.items()
                if courant.lower() in x['nom'].lower()][:25]

    @youtube.command(name='remove', description='Stop posting a YouTube channel')
    @app_commands.describe(channel='Followed channel')
    @app_commands.autocomplete(channel=yt_suivies)
    async def yt_remove(i: discord.Interaction, channel: str):
        if await refuser_non_modo(i):
            return
        x = bot.youtube.retirer(channel)
        texte = f"{emoji(i.guild, 'acceptee')} **{echapper(x['nom'])}** is no longer followed." if x else 'Channel not followed.'
        await i.response.send_message(texte, ephemeral=True)

    @youtube.command(name='list', description='Followed YouTube channels')
    async def yt_list(i: discord.Interaction):
        if await refuser_non_modo(i):
            return
        lignes = [f"{emoji(i.guild, 'live')} [{echapper(x['nom'])}](https://www.youtube.com/channel/{cid})" for cid, x in bot.youtube.d.items()]
        await i.response.send_message('\n'.join(lignes) or 'No channel followed yet: `/youtube add`.', ephemeral=True, suppress_embeds=True)

    for commande in (help_, submit, rank, top, lfg, stats, profile, level, levels, mapcode_, report, report_message, duel, duels,
                     setup, rules, mapcode_set, tournoi, lb, announce, giveaway, youtube):
        bot.tree.add_command(commande)

