"""/profile (carte du joueur : leaderboard, niveau, duels, plateforme, activité, victoires) et /mapcode (code de la map à copier)."""
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import discord

from .classement import signaler
from .niveaux import barre, niveau_de
from .outils import code_map, echapper, emoji, emoji_bouton, emoji_libre, nombre, trouver_salon
from .stats import heures

CODE = re.compile(r'^\d{4}-\d{4}-\d{4}$')
BANNIERE = Path(__file__).resolve().parent.parent / 'assets' / 'mapcode.png'


class VueProfil(discord.ui.LayoutView):
    def __init__(self, bot, guild, membre):
        super().__init__(timeout=None)
        tete = f"# {echapper(membre.display_name)}"
        role = bot.niveaux.role_pour(guild, niveau_de(bot.niveaux.xp(membre.id))[0])
        if role:
            tete += f"\n{role.mention}"
        if getattr(membre, 'joined_at', None):
            tete += f"\n-# Member since <t:{int(membre.joined_at.timestamp())}:D>"
        couleur = membre.colour.value if getattr(membre, 'colour', None) and membre.colour.value else bot.config['couleur']
        self.add_item(discord.ui.Container(
            discord.ui.Section(discord.ui.TextDisplay(tete), accessory=discord.ui.Thumbnail(membre.display_avatar.url)),
            discord.ui.Separator(spacing=discord.SeparatorSpacing.large),
            discord.ui.TextDisplay('\n'.join(lignes(bot, guild, membre))),
            accent_colour=couleur))


def lignes(bot, guild, membre):
    e = lambda cle: emoji(guild, cle)  # noqa: E731
    cl = bot.classement
    sortie = []
    place, x = cl.place_de(membre.id)
    sortie.append(f"{e('trophee')} **Leaderboard** · " + (f"#{place} · {cl.texte_rang(guild, x['rang'])}{cl.texte_score(x.get('score'))}"
                                                          if x else 'not ranked yet'))
    xp = bot.niveaux.xp(membre.id)
    n, fait, total = niveau_de(xp)
    rang_xp = bot.niveaux.place(membre.id)
    sortie.append(f"{e('fusee')} **Level {n}** · {barre(fait, total, 10)} {nombre(fait)} / {nombre(total)} XP" + (f" · #{rang_xp}" if rang_xp else ''))
    j = bot.duels.joueur(membre.id)
    sortie.append(f"{e('eclair')} **Duels** · " + (f"{nombre(j['elo'])} Elo · {j['v']}W {j['d']}L" if j['v'] + j['d'] else 'no duel yet'))
    noms = {r.name for r in getattr(membre, 'roles', [])}
    plateformes = [f"{emoji_libre(guild, em, '🎮')} {nom}" for nom, em in bot.config['plateformes'].items() if nom in noms]
    region = next((r for r in bot.config['regions'] if r in noms), None)
    if plateformes or region:
        sortie.append(f"{e('equipe')} **Player** · " + ' · '.join(plateformes + ([f"{e('carte')} {region}"] if region else [])))
    maintenant = datetime.now(timezone.utc)
    c = bot.stats.cumul((maintenant - timedelta(days=29)).strftime('%Y-%m-%d'), (maintenant + timedelta(days=1)).strftime('%Y-%m-%d'))
    moi = c['membres'].get(str(membre.id), {'m': 0, 'v': 0})
    sortie.append(f"{e('annonce')} **Last 30 days** · {nombre(moi['m'])} messages · {heures(moi['v'])} in voice")
    p = bot.stock.d['profils'].get(str(membre.id), {})
    victoires = []
    if p.get('giveaways'):
        victoires.append(f"{p['giveaways']} giveaway{'s' if p['giveaways'] > 1 else ''}")
    if p.get('tournois'):
        victoires.append(f"{p['tournois']} tournament{'s' if p['tournois'] > 1 else ''}")
    if victoires:
        sortie.append(f"{e('cadeau')} **Won** · " + ' · '.join(victoires))
    return sortie


async def profil(bot, i, membre):
    bot.stats.tic()
    await i.response.send_message(view=VueProfil(bot, i.guild, membre))


# ---------- /mapcode ----------
class BoutonCopier(discord.ui.Button):
    def __init__(self, guild=None):
        super().__init__(label='Copy the code', style=discord.ButtonStyle.primary, custom_id='mc:copier', emoji=emoji_bouton(guild, 'copier'))

    async def callback(self, interaction):
        try:
            code = code_map(interaction.client)
            # Message seul (sans mise en forme) : facile à copier, surtout sur téléphone
            await interaction.response.send_message(code or 'No map code yet.', ephemeral=True)
        except Exception as erreur:  # noqa: BLE001
            await signaler(interaction, erreur)


class VueMapcode(discord.ui.LayoutView):
    def __init__(self, bot=None, guild=None):
        super().__init__(timeout=None)
        boutons = [BoutonCopier(guild)]
        if bot is not None:
            code = code_map(bot)
            self.add_item(discord.ui.Container(
                discord.ui.TextDisplay(f"# {emoji(guild, 'carte')} {bot.config['nom']}\n"
                                       f"The Fortnite map by **Noblaze**. Map code:\n## `{code}`"),
                discord.ui.Separator(),
                discord.ui.TextDisplay(f"{emoji(guild, 'puce')} **How to play:** in Fortnite, open **Discover**, click the search icon "
                                       f"and paste the code.\n{emoji(guild, 'puce')} Then show off your rank with `/submit`!"),
                accent_colour=bot.config['couleur']))
            if bot.stock.d['map'].get('lien'):
                boutons.append(discord.ui.Button(label='Open on fortnite.com', url=bot.stock.d['map']['lien'], emoji='🔗'))
        self.add_item(discord.ui.ActionRow(*boutons))


def boutons_mapcode(bot, guild):
    boutons = [BoutonCopier(guild)]
    lien = bot.stock.d['map'].get('lien')
    if lien:
        boutons.append(discord.ui.Button(label='Open on fortnite.com', url=lien, emoji='🔗'))
    return discord.ui.ActionRow(*boutons)


class PanneauMapcode(discord.ui.LayoutView):
    """Le message du salon #map-code : bannière, code en grand, comment jouer, Copy et lien."""
    def __init__(self, bot, guild):
        super().__init__(timeout=None)
        c = bot.config
        code = code_map(bot)
        soumettre = trouver_salon(guild, c['salons']['soumissions'])
        envoi = f"in {soumettre.mention} (`/submit`)" if soumettre else 'with `/submit`'
        elements = [discord.ui.MediaGallery(discord.MediaGalleryItem('attachment://mapcode.png'))] if BANNIERE.exists() else []
        elements += [
            discord.ui.TextDisplay(f"# {emoji(guild, 'carte')} {c['nom']}\n"
                                   'The Fortnite map by **Noblaze**. Jump in, clutch up and climb the leaderboard!'),
            discord.ui.Separator(spacing=discord.SeparatorSpacing.large),
            discord.ui.TextDisplay(f"### {emoji(guild, 'eclair')} Map code\n# `{code}`"),
            discord.ui.Separator(spacing=discord.SeparatorSpacing.large),
            discord.ui.TextDisplay(f"### {emoji(guild, 'fleche')} How to play\n"
                                   f"`1` Launch **Fortnite** and open **Discover**.\n"
                                   f"`2` Click the 🔍 search icon and paste the code.\n"
                                   f"`3` Press **Play**, take a screenshot in front of the **Statistics** panel (your username visible) "
                                   f"and send it {envoi}.\n"
                                   f"-# {emoji(guild, 'puce')} **Copy the code** sends you the code alone, easy to copy on mobile."),
            boutons_mapcode(bot, guild),
        ]
        self.add_item(discord.ui.Container(*elements, accent_colour=c['couleur']))


async def publier_mapcode(bot, guild, salon_defaut):
    """Met à jour le panneau déjà posté, sinon le poste dans #map-code (ou dans le salon de la commande)."""
    vue = PanneauMapcode(bot, guild)
    fichiers = lambda: [discord.File(BANNIERE, filename='mapcode.png')] if BANNIERE.exists() else []  # noqa: E731
    place = bot.stock.d['messages'].get('mapcode')
    ancien = guild.get_channel(place['salon']) if place else None
    if ancien is not None:
        try:
            message = await ancien.get_partial_message(place['message']).edit(view=vue, attachments=fichiers())
            return message, 'updated'
        except discord.NotFound:
            pass
    salon = trouver_salon(guild, bot.config['salons']['mapcode'], exact=True) or salon_defaut
    if salon is None:
        return None, 'not posted'
    message = await salon.send(view=vue, files=fichiers())
    bot.stock.d['messages']['mapcode'] = {'salon': salon.id, 'message': message.id}
    bot.stock.sauver()
    return message, 'posted'


async def installer_mapcode(bot, guild):
    """/setup : poste ou met à jour le panneau du code de la map dans #map-code."""
    if not code_map(bot):
        return f"{emoji(guild, 'attention')} Map code: not set, use `/mapcode-set`"
    message, quoi = await publier_mapcode(bot, guild, None)
    if message is None:
        return (f"{emoji(guild, 'attention')} Map code: no « {bot.config['salons']['mapcode']} » channel "
                f"(type `/mapcode-set` where you want the panel)")
    return f"{emoji(guild, 'accepter')} {message.channel.mention}: map code {quoi}"


async def mapcode(bot, i):
    if not code_map(bot):
        return await i.response.send_message(f"{emoji(i.guild, 'sablier')} The map code is not set yet. Moderators: `/mapcode-set`.", ephemeral=True)
    await i.response.send_message(view=VueMapcode(bot, i.guild))


async def fixer_mapcode(bot, i, code, lien):
    code = code.strip()
    if not CODE.match(code):
        return await i.response.send_message('The code looks like `1234-5678-9012`.', ephemeral=True)
    if lien and not lien.startswith('https://'):
        return await i.response.send_message('The link must start with https://', ephemeral=True)
    bot.stock.d['map'] = {'code': code, 'lien': lien or ''}
    bot.stock.sauver()
    await i.response.defer(ephemeral=True, thinking=True)
    texte = f"{emoji(i.guild, 'acceptee')} Map code saved: `{code}`. Everyone can get it with `/mapcode`."
    try:
        message, quoi = await publier_mapcode(bot, i.guild, i.channel)
        texte += f"\n{emoji(i.guild, 'carte')} Map code panel {quoi}: {message.jump_url}"
    except discord.HTTPException as erreur:
        texte += f"\n{emoji(i.guild, 'attention')} I couldn't post the map code panel ({erreur.text or erreur.status})."
    await i.followup.send(texte, ephemeral=True)
