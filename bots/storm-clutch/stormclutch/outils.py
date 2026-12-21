"""Outils communs : émojis du serveur, salons et rôles retrouvés par leur nom, droits de modération."""
import re
import secrets
import time
import unicodedata

import discord

# Émojis du serveur (dessinés pour Storm Clutch), avec un émoji standard si l'un d'eux manque
EMOJIS_APP = {}  # émojis de l'application du bot (assets/emojis), remplis au démarrage : nom → Emoji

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
    # Annonces, réseaux, giveaways
    'annonce': ('sc_megaphone', '📢'),
    'patch': ('sc_patch', '🛠️'),
    'social': ('sc_social', '📱'),
    'live': ('sc_live', '🔴'),  # animé
    'cloche': ('sc_ring', '🔔'),  # animé
    'giveaway': ('sc_giveaway', '🎁'),  # animé
    'cadeau': ('sc_gift', '🎁'),
    # Stats, forums, mates, candidatures
    'fusee': ('sc_boosted', '🚀'),  # animé
    'coeur': ('sc_heartbeat', '💜'),  # animé
    'vote_pour': ('sc_upvote', '👍'),
    'vote_contre': ('sc_downvote', '👎'),
    'bug': ('sc_bug', '🐛'),
    'question': ('sc_question', '❓'),
    'carte': ('sc_map', '🗺️'),
    'copier': ('sc_copy', '📋'),
    'chercher': ('sc_search', '🔍'),
    'traduire': ('sc_translate', '🌍'),
    'roles': ('sc_roles', '🎭'),
    'gg_fixe': ('sc_gg', '🎉'),
    # Émojis de l'application (assets/emojis) : guides, boutons, barre de niveau
    'ecrire': ('sc_write', '✍️'),
    'credit': ('sc_tag', '🏷️'),
    'lien': ('sc_link', '🔗'),
    'barre_pleine': ('sc_bar_full', '▰'),
    'barre_vide': ('sc_bar_empty', '▱'),
}
DRAPEAUX = {'en': '🇬🇧', 'fr': '🇫🇷', 'es': '🇪🇸', 'ar': '🇦🇪'}  # secours des drapeaux sc_flag_<langue>


def _emoji_serveur(guild, nom):
    """Émoji du serveur portant ce nom, sinon celui de l'application du bot (vraies icônes de rang, copier, traduire…)."""
    if not nom:
        return None
    e = discord.utils.get(guild.emojis, name=nom) if guild is not None else None
    if e is not None and e.available:
        return e
    return EMOJIS_APP.get(nom)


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


def drapeau(guild, langue, bouton=False):
    """Drapeau d'une langue : émoji sc_flag_<langue> de l'application, sinon le drapeau standard."""
    return emoji_libre(guild, f'sc_flag_{langue}', DRAPEAUX.get(langue), bouton)


def nom_emoji_rang(r):
    """Émoji d'un rang : « emojiServeur », sinon sc_rank_<nom> (émojis livrés avec le bot)."""
    return r.get('emojiServeur') or 'sc_rank_' + ''.join(c if c.isalnum() else '_' for c in sans_accents(r['nom']))


def emoji_rang(guild, r, bouton=False):
    """Émoji d'un rang : celui du serveur s'il existe, sinon l'émoji standard."""
    return emoji_libre(guild, nom_emoji_rang(r), r.get('emoji'), bouton)


def emojis_manquants(guild, autres=()):
    noms = {nom for nom, _ in EMOJIS.values()} | {f'sc_flag_{c}' for c in DRAPEAUX} | {n for n in autres if n}
    return sorted(n for n in noms if _emoji_serveur(guild, n) is None)


ARABE = re.compile('[\u0600-\u06FF]')
LRM, RLM, RLI, PDI = '\u200e', '\u200f', '\u2067', '\u2069'  # marques de direction (invisibles)
_PREFIXE_MD = re.compile(r'(?:#{1,3}|-#|>{1,3}|[-*]|\d+\.)\s+')
# Devant une commande, un salon ou une mention (`/submit`, </rank:id>, <#id>, <@id>) : marque gauche-droite, sinon « / » ou « # » passe à la fin
_LATIN_NEUTRE = re.compile('(?<!\u200e)(?=`[/#@]|<[/#@])')


def rtl(texte, langue='ar'):
    """Texte arabe : chaque ligne isolée de droite à gauche (RLM + RLI … PDI, invisibles), pour qu'un nom latin, un code ou la
    ponctuation finale restent à leur place même quand Discord affiche le texte de gauche à droite. Les marques Markdown
    du début de ligne (#, -#, >) restent devant. Les autres langues ne changent pas."""
    if langue != 'ar' or not texte:
        return texte
    lignes = []
    for ligne in texte.split('\n'):
        if ARABE.search(ligne) and RLI not in ligne:
            m = _PREFIXE_MD.match(ligne)
            debut = m.group(0) if m else ''
            corps = _LATIN_NEUTRE.sub(LRM, ligne[len(debut):])
            ligne = f'{debut}{RLM}{RLI}{corps}{PDI}'
        lignes.append(ligne)
    return '\n'.join(lignes)


def sans_accents(s):
    s = unicodedata.normalize('NFD', str(s or ''))
    return ''.join(c for c in s if not unicodedata.combining(c)).lower()


def sans_icone(nom):
    """« 🔊 Alice's voice » → « Alice's voice » : retire l'émoji standard (et le séparateur) du début d'un nom, pour l'afficher
    à côté d'un émoji maison. La casse et le reste du nom ne changent pas."""
    k = 0
    while k < len(nom) and (unicodedata.category(nom[k]) in ('So', 'Sk', 'Zs', 'Mn', 'Cf') or nom[k] in '・·|'):
        k += 1
    return nom[k:] or nom


def nom_pur(s):
    """« 📤・submit-rank » → « submit-rank » (sans l'émoji ni le séparateur du début, toutes écritures)."""
    s = sans_accents(s)
    debut = next((k for k, c in enumerate(s) if c.isalnum()), len(s))
    return s[debut:].strip()


def langue_de(salon, config):
    """Langue d'un salon, lue à la fin du nom de sa catégorie : « Storm Clutch · FR » → « fr »."""
    categorie = getattr(salon, 'category', None)
    m = re.search(r'([A-Za-z]{2})\s*$', categorie.name) if categorie else None
    code = m.group(1).lower() if m else None
    return code if code in config['langues'] else None


def salons_langue(guild, cle, config):
    """Le salon « cle » de chaque langue : {'fr': salon, 'en': salon…} (salons texte, annonces ou forums)."""
    noms = {nom_pur(n) for n in config['salonsLangue'].get(cle, [])}
    resultat = {}
    for salon in guild.channels:
        if isinstance(salon, (discord.TextChannel, discord.ForumChannel)) and nom_pur(salon.name) in noms:
            code = langue_de(salon, config)
            if code and code not in resultat:
                resultat[code] = salon
    return resultat


def est_salon_de(salon, cle, config):
    return salon is not None and nom_pur(salon.name) in {nom_pur(n) for n in config['salonsLangue'].get(cle, [])}


def _trouver(elements, cle, exact=False):
    """Par identifiant, par nom exact (sans l'émoji du début), puis (sauf exact=True) par nom qui le contient."""
    if not cle:
        return None
    cle = str(cle)
    if cle.isdigit():
        return discord.utils.get(elements, id=int(cle))
    voulu = nom_pur(cle)
    trouve = next((x for x in elements if nom_pur(x.name) == voulu), None)
    if trouve is None and not exact:
        trouve = next((x for x in elements if voulu in nom_pur(x.name)), None)
    return trouve


def trouver_salon(guild, cle, exact=False):
    return _trouver(guild.text_channels, cle, exact)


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


def est_modo_membre(membre, config):
    """Modo d'après ses rôles sur le serveur (pour les messages, sans interaction)."""
    if not isinstance(membre, discord.Member):
        return False
    p = membre.guild_permissions
    if p.administrator or p.manage_guild or p.manage_roles or p.manage_messages:
        return True
    role = trouver_role(membre.guild, config['roleModo'])
    return bool(role and role in membre.roles)


def code_map(bot):
    """Code de la map : celui de /mapcode-set, sinon celui de la config."""
    return bot.stock.d['map'].get('code') or bot.config.get('codeMap') or ''


def attente(secondes):
    """« 22 h 34 min », « 12 min »."""
    minutes = max(1, round(secondes / 60))
    return f'{minutes // 60} h {minutes % 60:02d} min' if minutes >= 60 else f'{minutes} min'


def nombre(n):
    return f'{int(n):,}'


def nouvel_id():
    return format(int(time.time() * 1000), 'x') + secrets.token_hex(2)


def echapper(texte):
    return discord.utils.escape_markdown(discord.utils.escape_mentions(str(texte)))
