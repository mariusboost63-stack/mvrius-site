"""Bienvenue : carte en image (avatar, pseudo, n° de membre) postée dans 👋・welcome à chaque arrivée."""
import asyncio
import io
import logging
from pathlib import Path

import discord

from .outils import emoji, mention_salon, nombre, trouver_salon

log = logging.getLogger('stormclutch')
ASSETS = Path(__file__).resolve().parent.parent / 'assets'
AVATAR = (84, 74, 252)  # x, y, diamètre du trou de l'anneau dans le fond
TEXTE_X, TEXTE_LARGEUR = 392, 660

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # Pillow absent : message sans image
    Image = None


def lisible(nom):
    """Les polices n'ont que l'alphabet latin : on garde le pseudo s'il s'écrit avec."""
    return bool(nom) and all(ord(c) < 0x250 or c in '’‘“”–—…' for c in nom) and any(c.isalnum() for c in nom)


def police(fichier, taille):
    return ImageFont.truetype(str(ASSETS / fichier), taille)


def ajuster(dessin, texte, fichier, taille, largeur, minimum=28):
    while True:
        f = police(fichier, taille)
        if dessin.textlength(texte, font=f) <= largeur or taille <= minimum:
            return f
        taille -= 4


def ecrire(dessin, xy, texte, f, couleur, ombre=(11, 6, 32), contour=6):
    x, y = xy
    dessin.text((x, y + 5), texte, font=f, fill=ombre, stroke_width=contour, stroke_fill=ombre)
    dessin.text((x, y), texte, font=f, fill=couleur, stroke_width=contour, stroke_fill=(29, 18, 56))


def carte(avatar_octets, nom, rang):
    fond = Image.open(ASSETS / 'bienvenue.png').convert('RGBA')
    x, y, d = AVATAR
    if avatar_octets:
        try:
            avatar = Image.open(io.BytesIO(avatar_octets)).convert('RGBA').resize((d * 2, d * 2), Image.LANCZOS)
            masque = Image.new('L', (d * 2, d * 2), 0)
            ImageDraw.Draw(masque).ellipse((0, 0, d * 2 - 1, d * 2 - 1), fill=255)
            avatar.putalpha(masque)
            fond.alpha_composite(avatar.resize((d, d), Image.LANCZOS), (x, y))
        except Exception:  # noqa: BLE001 — avatar illisible : l'anneau reste vide
            log.warning('Bienvenue : avatar illisible')
    dessin = ImageDraw.Draw(fond)
    ecrire(dessin, (TEXTE_X, 92), 'WELCOME', police('LuckiestGuy-Regular.ttf', 84), (244, 240, 255), contour=8)
    f = ajuster(dessin, nom, 'LilitaOne-Regular.ttf', 72, TEXTE_LARGEUR)
    ecrire(dessin, (TEXTE_X, 196 + (72 - f.size) // 2), nom, f, (255, 209, 102))
    ecrire(dessin, (TEXTE_X + 136, 284), f'Member #{nombre(rang)}', police('LilitaOne-Regular.ttf', 34), (196, 181, 253), contour=4)
    sortie = io.BytesIO()
    fond.convert('RGB').save(sortie, 'PNG', optimize=True)
    return sortie.getvalue()


class Bienvenue:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config

    async def arrivee(self, membre):
        if membre.bot or membre.guild.id != self.bot.serveur_id:
            return
        guild = membre.guild
        salon = trouver_salon(guild, self.config['salons']['bienvenue'])
        if salon is None:
            return
        texte = (f"{emoji(guild, 'etincelles')} Welcome {membre.mention} to **{self.config['nom']}**!\n"
                 f"{emoji(guild, 'regles')} Read {mention_salon(guild, self.config['salons']['reglement'])} · "
                 f"{emoji(guild, 'roles')} pick your roles in {mention_salon(guild, self.config['salons']['roles'])}")
        fichier = None
        if Image is not None:
            try:
                octets = await membre.display_avatar.replace(size=256, static_format='png').read()
            except (discord.HTTPException, ValueError):
                octets = None
            nom = membre.display_name if lisible(membre.display_name) else (membre.name if lisible(membre.name) else 'New member')
            try:
                image = await asyncio.to_thread(carte, octets, nom, guild.member_count or 0)
                fichier = discord.File(io.BytesIO(image), filename='welcome.png')
            except Exception:  # noqa: BLE001
                log.exception('Bienvenue : image impossible')
        try:
            await salon.send(texte, file=fichier or discord.utils.MISSING, allowed_mentions=discord.AllowedMentions(users=True))
        except discord.HTTPException:
            log.exception('Bienvenue : message impossible')
