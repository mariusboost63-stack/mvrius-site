"""Bio du bot (« About Me » de son profil) : écrite par le bot lui-même, avec les émojis du serveur.

Les émojis personnalisés ne s'écrivent qu'avec leur identifiant (<:sc_rocket:123…>), connu seulement sur le serveur :
c'est donc le bot qui met sa bio à jour au démarrage et à chaque /setup. config « bio » : False pour garder une bio écrite à la main.
"""
import logging

import discord

from .outils import emoji, emoji_rang

log = logging.getLogger('stormclutch')
LIMITE = 400  # caractères (Discord), identifiants des émojis compris

# Ordre dans lequel les émojis du serveur redeviennent des émojis standard si la bio dépasse la limite
SACRIFIES = ('etincelles', 'micro', 'soumettre', 'unreal', 'tempete')


def longueur(texte):
    """Longueur comptée comme Discord (unités UTF-16 : un émoji standard compte souvent pour 2)."""
    return len(texte.encode('utf-16-le')) // 2


def _emojis(bot, guild, standard=()):
    rang = next((r for r in bot.config['rangs'] if r['nom'] == 'Unreal'), None)
    e = {
        'tempete': emoji(guild, 'tempete'),
        'soumettre': emoji(guild, 'soumettre'),
        'unreal': (emoji_rang(guild, rang) if rang else None) or '💎',
        'micro': emoji(guild, 'micro'),
        'etincelles': emoji(guild, 'etincelles'),
    }
    secours = {'tempete': '🌪️', 'soumettre': '🚀', 'unreal': '💎', 'micro': '🎙️', 'etincelles': '✨'}
    return {k: (secours[k] if k in standard else v) for k, v in e.items()}


def texte(bot, guild):
    """La bio, mise en forme, sous la limite de Discord."""
    nom = bot.config['nom']
    standard = []
    while True:
        e = _emojis(bot, guild, standard)
        bio = (f"{e['tempete']} **{nom.upper()}** · official bot ⚡\n"
               f"🔍 Search `NBZ` in Fortnite and jump in\n"
               f"{e['soumettre']} `/submit` your rank · climb the leaderboard 🏆\n"
               f"{e['unreal']} Unlock **Unreal** & **Prestige**\n"
               f"{e['micro']} Your own voice · ⚔️ `/duel` · 🎁 giveaways\n"
               f"{e['etincelles']} Chat to level up · `/help`")
        if longueur(bio) <= LIMITE or len(standard) == len(SACRIFIES):
            return bio[:LIMITE]
        standard.append(SACRIFIES[len(standard)])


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
