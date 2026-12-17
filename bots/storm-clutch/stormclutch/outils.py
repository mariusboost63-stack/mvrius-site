"""Outils communs : émojis du serveur, salons et rôles retrouvés par leur nom, droits de modération."""
import re
import secrets
import time
import unicodedata

import discord

# Émojis du serveur (dessinés pour Storm Clutch), avec un émoji standard si l'un d'eux manque
EMOJIS = {
    # Leaderboard
    'trophee': ('sc_trophy', '🏆'),
    'champion': ('sc_champion', '🏆'),  # animé
    'or': ('sc_gold', '🥇'),
    'argent': ('sc_silver', '🥈'),
    'bronze': ('sc_bronze', '🥉'),
    'roi': ('sc_king', '👑'),  # animé
    'couronne': ('sc_crown', '👑'),
    'soumettre': ('sc_rocket', '🚀'),
    'position': ('sc_eyes', '👀'),  # animé
    'accepter': ('sc_check', '✅'),
    'refuser': ('sc_cross', '❌'),
    'attente': ('sc_loading', '⏳'),  # animé
    'acceptee': ('sc_done', '✅'),  # animé
    'refusee': ('sc_nope', '❌'),  # animé
    'remplacee': ('sc_arrow', '↪️'),
    'etincelles': ('sc_sparkle', '✨'),  # animé
    'flamme': ('sc_flame', '🔥'),  # animé
    'tempete': ('sc_stormy', '🌪️'),  # animé
    'eclair': ('sc_clutch', '⚡'),
    'regles': ('sc_rules', '📜'),
    'fleche': ('sc_this', '👉'),  # animé
    'puce': ('sc_arrow', '▸'),
    'attention': ('sc_warn', '⚠️'),
    'alerte': ('sc_alert', '🚨'),  # animé
    'modo': ('sc_mod', '🛡️'),
    'clip': ('sc_clip', '🎬'),
    'idee': ('sc_idea', '💡'),
    'sablier': ('sc_soon', '⏳'),
    'gg': ('sc_ggwp', '🎉'),  # animé
    'nouveau': ('sc_newflash', '🆕'),  # animé
    'monter': ('sc_upvote', '⬆️'),
    'equipe': ('sc_team', '👥'),
    # Vocaux
    'micro': ('sc_mic', '🎙️'),
    'verrou': ('sc_mod', '🔒'),
    'cacher': ('sc_eyes', '🙈'),  # animé
    'renommer': ('sc_patch', '✏️'),
    'limite': ('sc_team', '👥'),
    'reclamer': ('sc_crown', '👑'),
    'expulser': ('sc_skull', '👢'),
    'autoriser': ('sc_check', '✅'),
}


def _emoji_serveur(guild, nom):
    if guild is None or not nom:
        return None
    e = discord.utils.get(guild.emojis, name=nom)
    return e if e is not None and e.available else None


def emoji(guild, cle):
    """Émoji à écrire dans un texte : <:sc_trophy:id>, ou l'émoji standard de secours."""
    nom, secours = EMOJIS[cle]
    e = _emoji_serveur(guild, nom)
    return str(e) if e else secours


def emoji_bouton(guild, cle):
    """Émoji pour un bouton ou un menu (objet Emoji du serveur, ou émoji standard)."""
    nom, secours = EMOJIS[cle]
    return _emoji_serveur(guild, nom) or secours


def emoji_libre(guild, nom, secours, bouton=False):
    """Émoji d'un rang : celui du serveur s'il existe, sinon l'émoji de secours."""
    e = _emoji_serveur(guild, nom)
    if e:
        return e if bouton else str(e)
    return secours or None


def emojis_manquants(guild, autres=()):
    noms = {nom for nom, _ in EMOJIS.values()} | {n for n in autres if n}
    return sorted(n for n in noms if _emoji_serveur(guild, n) is None)


def sans_accents(s):
    s = unicodedata.normalize('NFD', str(s or ''))
    return ''.join(c for c in s if not unicodedata.combining(c)).lower()


def nom_pur(s):
    """« 📤・submit-rank » → « submit-rank » (sans l'émoji ni le séparateur du début)."""
    return re.sub(r'^[^a-z0-9]+', '', sans_accents(s)).strip()


def _trouver(elements, cle):
    if not cle:
        return None
    cle = str(cle)
    if cle.isdigit():
        return discord.utils.get(elements, id=int(cle))
    voulu = nom_pur(cle)
    return next((x for x in elements if nom_pur(x.name) == voulu), None) or next((x for x in elements if voulu in nom_pur(x.name)), None)


def trouver_salon(guild, cle):
    return _trouver(guild.text_channels, cle)


def trouver_role(guild, cle):
    return _trouver([r for r in guild.roles if not r.is_default() and not r.managed], cle)


def mention_salon(guild, cle):
    salon = trouver_salon(guild, cle)
    return salon.mention if salon else f'#{cle}'


def est_modo(interaction, config):
    p = interaction.permissions
    if p.administrator or p.manage_guild or p.manage_roles:
        return True
    role = interaction.guild and trouver_role(interaction.guild, config['roleModo'])
    return bool(role and isinstance(interaction.user, discord.Member) and role in interaction.user.roles)


def nombre(n):
    return f'{int(n):,}'


def nouvel_id():
    return format(int(time.time() * 1000), 'x') + secrets.token_hex(2)


def echapper(texte):
    return discord.utils.escape_markdown(discord.utils.escape_mentions(str(texte)))
