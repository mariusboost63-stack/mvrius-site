"""Bienvenue : carte en image (avatar, pseudo, n° de membre) postée dans 👋・welcome à chaque arrivée."""
import asyncio
import io
import logging
from pathlib import Path

import discord

from .outils import emoji, nombre, trouver_salon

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
    """Carte de bienvenue : WELCOME, pseudo, n° de membre."""
    return carte_image('bienvenue.png', avatar_octets, 'WELCOME', nom, f'Member #{nombre(rang)}', (255, 209, 102), (196, 181, 253))


def carte_image(fichier, avatar_octets, titre, nom, sous_titre, couleur_nom, couleur_sous_titre):
    """Avatar dans l'anneau du fond, puis titre, pseudo et sous-titre (même mise en page pour bienvenue et boost)."""
    fond = Image.open(ASSETS / fichier).convert('RGBA')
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
    ecrire(dessin, (TEXTE_X, 92), titre, ajuster(dessin, titre, 'LuckiestGuy-Regular.ttf', 84, TEXTE_LARGEUR), (244, 240, 255), contour=8)
    f = ajuster(dessin, nom, 'LilitaOne-Regular.ttf', 72, TEXTE_LARGEUR)
    ecrire(dessin, (TEXTE_X, 196 + (72 - f.size) // 2), nom, f, couleur_nom)
    ecrire(dessin, (TEXTE_X + 136, 284), sous_titre, ajuster(dessin, sous_titre, 'LilitaOne-Regular.ttf', 34, TEXTE_LARGEUR - 136, 20),
           couleur_sous_titre, contour=4)
    sortie = io.BytesIO()
    fond.convert('RGB').save(sortie, 'PNG', optimize=True)
    return sortie.getvalue()


class Bienvenue:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config

    def texte(self, membre):
        guild = membre.guild
        salons = self.config['salons']
        lignes = [f"{emoji(guild, 'etincelles')} Welcome {membre.mention} to **{self.config['nom']}**!"]
        # Le salon où /rules a été posté, sinon celui qui s'appelle exactement « rules »
        place = self.bot.stock.d['messages'].get('reglement')
        regles = guild.get_channel(place['salon']) if place else None
        regles = regles or trouver_salon(guild, salons['reglement'], exact=True)
        if regles:
            lignes.append(f"{emoji(guild, 'regles')} Read the rules in {regles.mention}")
        # Pas de salon « roles » : la page Salons et rôles de Discord (questions d'arrivée)
        roles = trouver_salon(guild, salons['roles'], exact=True)
        lignes.append(f"{emoji(guild, 'roles')} Pick your platform, region and notifications in {roles.mention if roles else '<id:customize>'}")
        code = trouver_salon(guild, salons.get('mapcode'), exact=True)
        if code:
            lignes.append(f"{emoji(guild, 'carte')} Copy the map code in {code.mention}")
        return '\n'.join(lignes)

    async def arrivee(self, membre):
        if membre.bot or membre.guild.id != self.bot.serveur_id:
            return
        guild = membre.guild
        salon = trouver_salon(guild, self.config['salons']['bienvenue'])
        if salon is None:
            return
        texte = self.texte(membre)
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
