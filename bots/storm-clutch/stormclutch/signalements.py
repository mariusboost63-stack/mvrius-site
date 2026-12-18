"""/report et « Report message » (clic droit sur un message) : le signalement arrive en privé dans 🛡️・mods, avec Handled / Dismiss."""
import io
import logging
import time

import discord

from .classement import ModalBase, VueBase
from .outils import echapper, emoji, emoji_bouton, est_modo, trouver_salon

log = logging.getLogger('stormclutch')
ATTENTE = 60  # secondes entre deux signalements d'un même membre
TAILLE_MAX = 10 * 1024 * 1024


class VueSignalement(VueBase):
    def __init__(self, bot, guild=None):
        super().__init__(timeout=None)
        self.bot = bot
        self.traite.emoji = emoji_bouton(guild, 'accepter')
        self.ignore.emoji = emoji_bouton(guild, 'refuser')

    @discord.ui.button(label='Handled', style=discord.ButtonStyle.success, custom_id='rp:ok')
    async def traite(self, interaction, bouton):
        await self.bot.signalements.decider(interaction, 'traite')

    @discord.ui.button(label='Dismiss', style=discord.ButtonStyle.secondary, custom_id='rp:non')
    async def ignore(self, interaction, bouton):
        await self.bot.signalements.decider(interaction, 'ignore')


class ModalSignalement(ModalBase):
    def __init__(self, module, message):
        super().__init__(title='Report this message', timeout=900)
        self.module, self.message = module, message
        self.raison = discord.ui.TextInput(style=discord.TextStyle.paragraph, max_length=500, placeholder='What is the problem?')
        self.add_item(discord.ui.Label(text='Reason', description='Only the moderators will see your report', component=self.raison))

    async def on_submit(self, interaction):
        await self.module.envoyer(interaction, self.message.author, self.raison.value.strip(), message=self.message)


class Signalements:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock
        self.derniers = {}

    @property
    def d(self):
        return self.stock.d['signalements']

    def refus(self, i, cible):
        if cible.bot or cible.id == i.user.id:
            return 'You can only report another member.'
        if time.time() - self.derniers.get(i.user.id, 0) < ATTENTE:
            return 'Wait a minute before sending another report.'
        if trouver_salon(i.guild, self.config['salons']['mods']) is None:
            return 'Reports are closed for now: DM a moderator.'
        return None

    async def depuis_message(self, i, message):
        probleme = self.refus(i, message.author)
        if probleme:
            return await i.response.send_message(probleme, ephemeral=True)
        await i.response.send_modal(ModalSignalement(self, message))

    async def commande(self, i, joueur, raison, preuve):
        probleme = self.refus(i, joueur)
        if probleme:
            return await i.response.send_message(probleme, ephemeral=True)
        if preuve is not None and (not (preuve.content_type or '').startswith('image/') or preuve.size > TAILLE_MAX):
            return await i.response.send_message('The proof must be an image under 10 MB.', ephemeral=True)
        await self.envoyer(i, joueur, raison, preuve=preuve)

    def carte(self, guild, x, image=None):
        couleurs = {'attente': 0xF04747, 'traite': 0x3DDC84, 'ignore': 0x747F8D}
        embed = discord.Embed(title=f"{emoji(guild, 'alerte')} Report", color=couleurs[x['statut']])
        embed.add_field(name='Reported', value=f"<@{x['cible']}>\n`{x['cible']}`")
        embed.add_field(name='By', value=f"<@{x['auteur']}>")
        embed.add_field(name='Where', value=f"<#{x['salon']}>")
        embed.add_field(name='Reason', value=echapper(x['raison'])[:1024] or '—', inline=False)
        if x.get('lien'):
            extrait = echapper(x.get('extrait') or '')[:900]
            embed.add_field(name='Message', value=(f"> {extrait}\n" if extrait else '') + f"[Jump to the message]({x['lien']})", inline=False)
        if x['statut'] != 'attente':
            quoi = 'Handled' if x['statut'] == 'traite' else 'Dismissed'
            embed.add_field(name='Status', value=f"{emoji(guild, 'acceptee' if x['statut'] == 'traite' else 'refusee')} {quoi} by <@{x['modo']}>",
                            inline=False)
        if x.get('image'):
            embed.set_image(url=image or f"attachment://{x['image']}")
        embed.timestamp = discord.utils.utcnow()
        return embed

    async def envoyer(self, i, cible, raison, message=None, preuve=None):
        guild = i.guild
        salon = trouver_salon(guild, self.config['salons']['mods'])
        if salon is None:
            return await i.response.send_message('Reports are closed for now: DM a moderator.', ephemeral=True)
        await i.response.defer(ephemeral=True, thinking=True)
        self.derniers[i.user.id] = time.time()
        x = {'cible': cible.id, 'auteur': i.user.id, 'salon': message.channel.id if message else i.channel_id, 'raison': raison,
             'lien': message.jump_url if message else None, 'extrait': (message.content if message else '') or '', 'statut': 'attente',
             'image': None, 'date': int(time.time())}
        fichier = discord.utils.MISSING
        if preuve is not None:
            x['image'] = 'proof' + ('.gif' if preuve.filename.lower().endswith('.gif') else '.png')
            fichier = discord.File(io.BytesIO(await preuve.read()), filename=x['image'])
        try:
            carte = await salon.send(embed=self.carte(guild, x), view=VueSignalement(self.bot, guild), file=fichier)
        except discord.HTTPException:
            log.exception('Signalement impossible')
            return await i.followup.send(f"{emoji(guild, 'attention')} The report could not be sent: DM a moderator.", ephemeral=True)
        self.d[str(carte.id)] = x
        self.stock.sauver()
        await i.followup.send(f"{emoji(guild, 'acceptee')} Report sent to the moderators. Thanks! Only they can see it.", ephemeral=True)

    async def decider(self, i, statut):
        x = self.d.get(str(i.message.id))
        if x is None:
            return await i.response.send_message('This report is no longer followed.', ephemeral=True)
        if not est_modo(i, self.config):
            return await i.response.send_message('Only moderators can do that.', ephemeral=True)
        if x['statut'] != 'attente':
            return await i.response.send_message('Already handled.', ephemeral=True)
        x.update(statut=statut, modo=i.user.id)
        self.stock.sauver()
        image = i.message.attachments[0].url if i.message.attachments else None
        await i.response.edit_message(embed=self.carte(i.guild, x, image), view=None)
        texte = (f"{emoji(i.guild, 'modo')} Thanks for your report on **{self.config['nom']}**: the moderators "
                 + ('took care of it.' if statut == 'traite' else 'reviewed it and took no action this time.'))
        try:
            utilisateur = self.bot.get_user(x['auteur']) or await self.bot.fetch_user(x['auteur'])
            await utilisateur.send(texte)
        except discord.HTTPException:
            pass
