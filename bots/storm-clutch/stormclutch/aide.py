"""/help : ce que le bot propose à la communauté (et aux modos, s'ils la tapent), avec des commandes cliquables."""
import discord

from .outils import emoji, est_modo, mention_salon, salons_langue, sans_accents


def commande(bot, nom):
    """</lfg:123> (cliquable) si Discord a donné l'id de la commande, sinon `/lfg`."""
    cid = getattr(bot, 'ids_commandes', {}).get(nom.split()[0])
    return f'</{nom}:{cid}>' if cid else f'`/{nom}`'


def vocal_createur(bot, guild):
    """Le salon « ➕ Create a voice » ouvert à tous (pas celui d'un rang), cliquable."""
    createurs = bot.vocaux.createurs(guild) if guild is not None and hasattr(bot, 'vocaux') else []
    roles = [sans_accents(r['role']) for r in bot.config['rangs'] if r.get('role')]
    ouverts = [c for c in createurs if not any(r in sans_accents(c.name) for r in roles)]
    salon = (ouverts or createurs or [None])[0]
    return salon.mention if salon else '**Create a voice**'


def contenu(bot, guild, modo):
    c = lambda nom: commande(bot, nom)  # noqa: E731
    e = lambda cle: emoji(guild, cle)  # noqa: E731
    config = bot.config
    mates = ' '.join(s.mention for s in salons_langue(guild, 'mates', config).values()) or 'the find-mates channels'
    blocs = [
        f"# {e('eclair')} {config['nom']} bot\nEverything you can do on the server. Click a command to use it.",
        f"### {e('trophee')} Leaderboard\n"
        f"{c('submit')} · send your rank, your Fortnite username and a screenshot of the map's Statistics panel, a mod checks it\n"
        f"{c('rank')} · your place (or someone else's)\n"
        f"{c('top')} · the leaderboard by platform or region\n"
        f"-# Unreal and Prestige players get their role and can open their private voice.",
        f"### {e('fusee')} You\n"
        f"{c('profile')} · your player card: rank, level, duels, wins\n"
        f"{c('level')} · your level · {c('levels')} · the most active members and the level roles\n"
        f"-# Earn XP by chatting (once a minute) and in voice with friends.",
        f"### {e('equipe')} Play together\n"
        f"{c('mapcode')} · the map code, ready to copy\n"
        f"{c('lfg')} · find mates in {mates}\n"
        f"{c('duel')} · challenge someone to a 1v1 · {c('duels')} · the Elo ranking\n"
        f"{e('micro')} Join {vocal_createur(bot, guild)} to get your own voice channel, with a panel to lock, hide, rename or kick",
        f"### {e('coeur')} Community\n"
        f"{c('stats')} · the server's week and yours\n"
        f"{e('idee')} Post in the suggestions and bugs forums, vote with {e('vote_pour')} / {e('vote_contre')}\n"
        f"{e('giveaway')} Giveaways and tournaments: click **Join** or **Register** on the message\n"
        f"{c('report')} · report a member to the staff (or right-click a message → Apps → **Report message**)\n"
        f"{e('modo')} Want to help the staff? Apply in {mention_salon(guild, config['salons']['candidatures'])}",
    ]
    if modo:
        blocs.append(
            f"### {e('modo')} Staff\n"
            f"{c('setup')} · post or refresh every bot message, check the server\n"
            f"{c('rules')} · post the rules here (with the Translate button) · {c('mapcode-set')} · save the map code and post it in #map-code\n"
            f"{c('tournament create')} · {c('tournament start')} · {c('tournament remove')} · {c('tournament cancel')}\n"
            f"{c('announce')} · announcement in every language\n"
            f"{c('giveaway start')} · {c('giveaway end')} · {c('giveaway reroll')}\n"
            f"{c('lb set')} · {c('lb remove')} · {c('lb season-end')}\n"
            f"{c('youtube add')} · {c('youtube list')} · {c('youtube remove')}")
    return blocs


class VueAide(discord.ui.LayoutView):
    def __init__(self, bot, guild, modo):
        super().__init__(timeout=None)
        elements = []
        for k, texte in enumerate(contenu(bot, guild, modo)):
            if k:
                elements.append(discord.ui.Separator())
            elements.append(discord.ui.TextDisplay(texte))
        self.add_item(discord.ui.Container(*elements, accent_colour=bot.config['couleur']))


async def aide(bot, i):
    await i.response.send_message(view=VueAide(bot, i.guild, est_modo(i, bot.config)), ephemeral=True)
