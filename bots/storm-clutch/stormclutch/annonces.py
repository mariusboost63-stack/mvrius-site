"""/announce : une annonce écrite en 4 langues, postée d'un coup dans le salon de chaque langue."""
import io

import discord

from .classement import ModalBase
from .outils import drapeau, emoji, salons_langue, trouver_role

TYPES = {
    'annonces': ('Announcement', 'annonce'),
    'patch': ('Patch notes', 'patch'),
    'avenir': ('Coming soon', 'sablier'),
    'socials': ('Socials', 'social'),
}


def sans_drapeau(nom):
    """« 🇫🇷 Français » → « Français » (le drapeau maison est mis à part)."""
    return nom.split(' ', 1)[-1] if nom[:1] >= '\U0001F1E6' else nom


class ModalAnnonce(ModalBase):
    def __init__(self, module, type_, role, image):
        super().__init__(title=f'{TYPES[type_][0]} in every language', timeout=1800)
        self.module, self.type_, self.role, self.image = module, type_, role, image
        self.titre = discord.ui.TextInput(required=False, max_length=200, placeholder='e.g. Storm Clutch v2.3 is out!')
        self.add_item(discord.ui.Label(text='Title (optional)', component=self.titre))
        self.textes = {}
        for code, nom in module.config['langues'].items():
            champ = discord.ui.TextInput(style=discord.TextStyle.paragraph, required=False, max_length=4000)
            self.textes[code] = champ
            self.add_item(discord.ui.Label(text=sans_drapeau(nom)[:45], description='Leave empty to skip this language', component=champ))

    async def on_submit(self, interaction):
        textes = {code: champ.value.strip() for code, champ in self.textes.items() if champ.value.strip()}
        await self.module.publier(interaction, self.type_, self.role, self.image, self.titre.value.strip(), textes)


class Annonces:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config

    def role_ping(self, guild, cle):
        nom = self.config['pings'].get(cle) if cle else None
        return trouver_role(guild, nom) if nom else None

    async def ouvrir(self, i, type_, ping, image):
        if image is not None and not (image.content_type or '').startswith('image/'):
            return await i.response.send_message('The attachment must be an image.', ephemeral=True)
        role = self.role_ping(i.guild, ping)
        if ping and role is None:
            return await i.response.send_message(f"Role « {self.config['pings'][ping]} » not found.", ephemeral=True)
        await i.response.send_modal(ModalAnnonce(self, type_, role, image))

    async def publier(self, i, type_, role, image, titre, textes):
        guild = i.guild
        if not textes:
            return await i.response.send_message('Write the text in at least one language.', ephemeral=True)
        await i.response.defer(ephemeral=True, thinking=True)
        salons = salons_langue(guild, type_, self.config)
        octets = await image.read() if image else None
        lignes = []
        for code, nom in self.config['langues'].items():
            if code not in textes:
                continue
            salon = salons.get(code)
            if salon is None:
                lignes.append(f"{emoji(guild, 'attention')} {drapeau(guild, code)} {sans_drapeau(nom)}: channel not found")
                continue
            embed = discord.Embed(title=f"{emoji(guild, TYPES[type_][1])} {titre}" if titre else None, description=textes[code],
                                  color=self.config['couleur'], timestamp=discord.utils.utcnow())
            embed.set_footer(text=self.config['nom'])
            fichier = None
            if octets:
                nom_fichier = 'image' + ('.gif' if image.filename.lower().endswith('.gif') else '.png')
                fichier = discord.File(io.BytesIO(octets), filename=nom_fichier)
                embed.set_image(url=f'attachment://{nom_fichier}')
            try:
                message = await salon.send(content=role.mention if role else None, embed=embed, file=fichier or discord.utils.MISSING,
                                           allowed_mentions=discord.AllowedMentions(roles=[role]) if role else discord.AllowedMentions.none())
                lignes.append(f"{emoji(guild, 'accepter')} {drapeau(guild, code)} {sans_drapeau(nom)}: {message.jump_url}")
            except discord.HTTPException as erreur:
                lignes.append(f"{emoji(guild, 'attention')} {drapeau(guild, code)} {sans_drapeau(nom)}: {erreur.text or erreur.status}")
        await i.followup.send('\n'.join(lignes), ephemeral=True)
