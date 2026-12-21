"""Bio du bot (« About Me » de son profil) : écrite par le bot lui-même, avec les émojis du serveur.

Les émojis personnalisés ne s'écrivent qu'avec leur identifiant (<:sc_rocket:123…>), connu seulement sur le serveur :
c'est donc le bot qui met sa bio à jour au démarrage et à chaque /setup. config « bio » : False pour garder une bio écrite à la main.
"""
import logging

import discord

from .outils import emoji, emoji_rang

log = logging.getLogger('stormclutch')
LIMITE = 400  # caractères (Discord), identifiants des émojis compris


def longueur(texte):
    """Longueur comptée comme Discord (unités UTF-16 : un émoji standard compte souvent pour 2)."""
    return len(texte.encode('utf-16-le')) // 2


def lignes(bot, guild):
    """Les lignes de la bio, chacune ouverte par un émoji du serveur (ou de l'application du bot)."""
    e = lambda cle: emoji(guild, cle)  # noqa: E731
    rang = next((r for r in bot.config['rangs'] if r['nom'] == 'Unreal'), None)
    unreal = (emoji_rang(guild, rang) if rang else None) or e('trophee')
    return [
        f"{e('tempete')} **{bot.config['nom'].upper()}** · official bot",
        f"{e('chercher')} Search `NBZ` in Fortnite",
        f"{e('soumettre')} `/submit` your rank, climb the ranks",
        f"{unreal} Unlock **Unreal** & **Prestige**",
        f"{e('micro')} Your own voice · `/duel` · giveaways",
        f"{e('etincelles')} Chat to level up · `/help`",
    ]


def texte(bot, guild):
    """La bio, mise en forme, sous la limite de Discord : si elle déborde, les dernières lignes sautent."""
    morceaux = lignes(bot, guild)
    while longueur('\n'.join(morceaux)) > LIMITE and len(morceaux) > 3:
        morceaux.pop()
    return '\n'.join(morceaux)[:LIMITE]


async def maj(bot, guild):
    """Met la bio à jour si elle a changé. Renvoie une ligne de compte rendu (ou None si rien à dire)."""
    if bot.config.get('bio') is False:
        return None
    nouvelle = texte(bot, guild)
    try:
        app = await bot.application_info()
        if (app.description or '') == nouvelle:
            return f"{emoji(guild, 'accepter')} Bot bio: up to date"
        await app.edit(description=nouvelle)
    except discord.HTTPException as erreur:
        log.warning('Bio du bot non modifiée (%s %s) : %s', erreur.status, erreur.code, erreur.text)
        return f"{emoji(guild, 'attention')} Bot bio not updated ({erreur.status})"
    log.info('Bio du bot mise à jour (%d caractères).', longueur(nouvelle))
    return f"{emoji(guild, 'accepter')} Bot bio: updated with the server emojis"
