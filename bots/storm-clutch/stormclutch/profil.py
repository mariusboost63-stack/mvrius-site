"""/profile (carte du joueur : leaderboard, niveau, duels, plateforme, activité, victoires) et /mapcode (code de la map à copier)."""
import re
from datetime import datetime, timedelta, timezone

import discord

from .classement import signaler
from .niveaux import barre, niveau_de
from .outils import echapper, emoji, emoji_libre, nombre
from .stats import heures

CODE = re.compile(r'^\d{4}-\d{4}-\d{4}$')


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
        super().__init__(label='Copy the code', style=discord.ButtonStyle.primary, custom_id='mc:copier', emoji='📋')

    async def callback(self, interaction):
        try:
            code = interaction.client.stock.d['map'].get('code')
            # Message seul (sans mise en forme) : facile à copier, surtout sur téléphone
            await interaction.response.send_message(code or 'No map code yet.', ephemeral=True)
        except Exception as erreur:  # noqa: BLE001
            await signaler(interaction, erreur)


class VueMapcode(discord.ui.LayoutView):
    def __init__(self, bot=None, guild=None):
        super().__init__(timeout=None)
        boutons = [BoutonCopier(guild)]
        if bot is not None:
            m = bot.stock.d['map']
            self.add_item(discord.ui.Container(
                discord.ui.TextDisplay(f"# {emoji(guild, 'carte')} {bot.config['nom']}\n"
                                       f"The Fortnite map by **Noblaze**. Map code:\n## `{m['code']}`"),
                discord.ui.Separator(),
                discord.ui.TextDisplay(f"{emoji(guild, 'puce')} **How to play:** in Fortnite, open **Discover**, click the search icon "
                                       f"and paste the code.\n{emoji(guild, 'puce')} Then show off your rank with `/submit`!"),
                accent_colour=bot.config['couleur']))
            if m.get('lien'):
                boutons.append(discord.ui.Button(label='Open on fortnite.com', url=m['lien'], emoji='🔗'))
        self.add_item(discord.ui.ActionRow(*boutons))


async def mapcode(bot, i):
    if not bot.stock.d['map'].get('code'):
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
    await i.response.send_message(f"{emoji(i.guild, 'acceptee')} Map code saved: `{code}`. Everyone can get it with `/mapcode`.", ephemeral=True)
