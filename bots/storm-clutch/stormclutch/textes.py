"""Messages fixes postés par /setup (en anglais ; le bouton Translate les donne en FR, ES et AR)."""
import discord

from .traductions import rendu


def _embed(bot, guild, cle, couleur=None):
    titre, texte = rendu(bot, guild, cle, 'en')
    return discord.Embed(title=titre, description=texte, color=couleur or bot.config['couleur'])


def regles(bot, guild):
    return _embed(bot, guild, 'concours')


def panneau_soumissions(bot, guild):
    """#submit-rank : le guide en 5 étapes (l'ancien #how-to-submit) et les boutons."""
    return _embed(bot, guild, 'soumettre')


def pantheon(bot, guild):
    return _embed(bot, guild, 'pantheon', 0xFFD166)
