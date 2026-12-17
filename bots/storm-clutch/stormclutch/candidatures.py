"""Candidatures modo : bouton « Postuler » dans 🛡️・devenir-modo, formulaire, carte pour le staff dans 🛡️・mods (Accepter / Refuser)."""
import logging
import time
from datetime import datetime, timezone

import discord

from .classement import ModalBase, VueBase, signaler
from .outils import echapper, emoji, emoji_bouton, est_modo, nouvel_id, trouver_role, trouver_salon

log = logging.getLogger('stormclutch')
VERT, ROUGE = 0x3DDC84, 0xF04747
QUESTIONS = [
    ('age', 'Âge', None, False, 3),
    ('dispos', 'Pays, fuseau horaire et disponibilités', 'Ex. : France (UTC+1), le soir en semaine et le week-end', True, 300),
    ('langues', 'Langues parlées', 'Ex. : français, anglais', False, 100),
    ('experience', 'Expérience de modération', 'Serveurs, rôle, combien de temps… ou « aucune »', True, 600),
    ('pourquoi', 'Pourquoi toi ?', 'Ce que tu apporterais à l’équipe', True, 1000),
]


def panneau(guild, config):
    embed = discord.Embed(
        title=f"{emoji(guild, 'modo')} Devenir modérateur",
        color=config['couleur'],
        description=(
            f"Tu veux aider à faire vivre **{config['nom']}** ? L'équipe de modération recrute.\n\n"
            f"{emoji(guild, 'puce')} Être actif et connaître le serveur\n"
            f"{emoji(guild, 'puce')} Rester calme, juste et respectueux avec tout le monde\n"
            f"{emoji(guild, 'puce')} Connaître le règlement par cœur\n\n"
            f"{emoji(guild, 'fleche')} Clique sur **Postuler** et réponds au formulaire. "
            f"Tu recevras la réponse en message privé (garde-les ouverts)."))
    embed.set_footer(text='Une seule candidature à la fois · les réponses restent entre toi et le staff')
    return embed


class VuePostuler(VueBase):
    def __init__(self, bot, guild=None):
        super().__init__(timeout=None)
        self.bot = bot
        self.postuler.emoji = emoji_bouton(guild, 'modo')

    @discord.ui.button(label='Postuler', style=discord.ButtonStyle.primary, custom_id='mod:postuler')
    async def postuler(self, interaction, bouton):
        await self.bot.candidatures.ouvrir(interaction)


class ModalCandidature(ModalBase):
    def __init__(self, module):
        super().__init__(title='Candidature modérateur', timeout=1800)
        self.module = module
        self.champs = {}
        for cle, nom, exemple, long, taille in QUESTIONS:
            champ = discord.ui.TextInput(label=nom, placeholder=exemple, max_length=taille, min_length=1 if cle == 'age' else 2,
                                         style=discord.TextStyle.paragraph if long else discord.TextStyle.short)
            self.champs[cle] = champ
            self.add_item(champ)

    async def on_submit(self, interaction):
        await self.module.recevoir(interaction, {cle: champ.value.strip() for cle, champ in self.champs.items()})


class ModalRefusCandidature(ModalBase):
    def __init__(self, module, ident):
        super().__init__(title='Refuser la candidature', timeout=900)
        self.module, self.ident = module, ident
        self.raison = discord.ui.TextInput(label='Raison (envoyée au candidat)', style=discord.TextStyle.paragraph, required=False,
                                           max_length=400, placeholder='Ex. : pas assez actif sur le serveur pour le moment.')
        self.add_item(self.raison)

    async def on_submit(self, interaction):
        await self.module.refuser(interaction, self.ident, self.raison.value.strip())


class BoutonCandidature(discord.ui.DynamicItem[discord.ui.Button], template=r'mod:(?P<action>ok|non):(?P<id>[0-9a-z]+)'):
    def __init__(self, action, ident, guild=None):
        accepter = action == 'ok'
        super().__init__(discord.ui.Button(
            label='Accepter' if accepter else 'Refuser',
            style=discord.ButtonStyle.success if accepter else discord.ButtonStyle.danger,
            emoji=emoji_bouton(guild, 'accepter' if accepter else 'refuser'),
            custom_id=f'mod:{action}:{ident}'))
        self.action, self.ident = action, ident

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match['action'], match['id'])

    async def callback(self, interaction):
        module = interaction.client.candidatures
        try:
            if self.action == 'ok':
                await module.accepter(interaction, self.ident)
            else:
                await module.demander_raison(interaction, self.ident)
        except Exception as erreur:  # noqa: BLE001
            await signaler(interaction, erreur)


class Candidatures:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock

    @property
    def d(self):
        return self.stock.d['candidatures']

    def en_cours(self, membre_id):
        return next((c for c in self.d.values() if c['membre'] == membre_id and c['statut'] == 'attente'), None)

    async def ouvrir(self, i):
        guild = i.guild
        role = trouver_role(guild, self.config['roleModo'])
        if role and isinstance(i.user, discord.Member) and role in i.user.roles:
            return await i.response.send_message(f"{emoji(guild, 'modo')} Tu fais déjà partie de l'équipe !", ephemeral=True)
        if self.en_cours(i.user.id):
            return await i.response.send_message(f"{emoji(guild, 'attente')} Ta candidature est déjà entre les mains du staff. "
                                                 f"Tu auras la réponse en message privé.", ephemeral=True)
        await i.response.send_modal(ModalCandidature(self))

    def carte(self, guild, c):
        couleurs = {'attente': self.config['couleur'], 'acceptee': VERT, 'refusee': ROUGE}
        embed = discord.Embed(title=f"{emoji(guild, 'modo')} Candidature de {c['nom']}", color=couleurs[c['statut']],
                              description=f"<@{c['membre']}> · compte créé <t:{c['compte']}:R>"
                                          + (f" · arrivé <t:{c['arrivee']}:R>" if c.get('arrivee') else ''))
        for cle, nom, _, _, _ in QUESTIONS:
            embed.add_field(name=nom, value=echapper(c['reponses'].get(cle) or '—')[:1024], inline=cle in ('age', 'langues'))
        if c['statut'] == 'acceptee':
            embed.add_field(name='Décision', inline=False,
                            value=f"{emoji(guild, 'acceptee')} Acceptée par <@{c['modo']}> · donnez-lui le rôle à la main")
        elif c['statut'] == 'refusee':
            embed.add_field(name='Décision', inline=False,
                            value=f"{emoji(guild, 'refusee')} Refusée par <@{c['modo']}>" + (f" : {echapper(c['raison'])}" if c.get('raison') else ''))
        if c.get('avatar'):
            embed.set_thumbnail(url=c['avatar'])
        embed.set_footer(text=f"#{c['id']}")
        embed.timestamp = datetime.fromtimestamp(c['date'], timezone.utc)
        return embed

    def vue(self, guild, c):
        vue = discord.ui.View(timeout=None)
        if c['statut'] == 'attente':
            vue.add_item(BoutonCandidature('ok', c['id'], guild))
            vue.add_item(BoutonCandidature('non', c['id'], guild))
        return vue

    async def recevoir(self, i, reponses):
        guild = i.guild
        if self.en_cours(i.user.id):
            return await i.response.send_message(f"{emoji(guild, 'attente')} Tu as déjà une candidature en cours.", ephemeral=True)
        salon = trouver_salon(guild, self.config['salons']['mods'])
        if salon is None:
            return await i.response.send_message(f"{emoji(guild, 'attention')} Les candidatures sont fermées pour le moment.", ephemeral=True)
        membre = i.user
        c = {'id': nouvel_id(), 'membre': membre.id, 'nom': membre.display_name, 'avatar': membre.display_avatar.url,
             'compte': int(membre.created_at.timestamp()), 'arrivee': int(membre.joined_at.timestamp()) if getattr(membre, 'joined_at', None) else None,
             'reponses': reponses, 'statut': 'attente', 'date': int(time.time()), 'salon': salon.id, 'message': None}
        await i.response.defer(ephemeral=True, thinking=True)
        try:
            message = await salon.send(embed=self.carte(guild, c), view=self.vue(guild, c))
        except discord.HTTPException:
            log.exception('Candidature : carte impossible')
            return await i.followup.send(f"{emoji(guild, 'attention')} Envoi impossible, réessaie plus tard.", ephemeral=True)
        c['message'] = message.id
        self.d[c['id']] = c
        self.stock.sauver()
        await i.followup.send(f"{emoji(guild, 'acceptee')} Candidature envoyée ! Le staff te répondra en message privé.", ephemeral=True)

    def a_traiter(self, i, ident):
        c = self.d.get(ident)
        if c is None or c['statut'] != 'attente':
            return None
        return c

    async def accepter(self, i, ident):
        if not est_modo(i, self.config):
            return await i.response.send_message('Réservé aux modérateurs.', ephemeral=True)
        c = self.a_traiter(i, ident)
        if c is None:
            return await i.response.send_message('Candidature déjà traitée.', ephemeral=True)
        c.update(statut='acceptee', modo=i.user.id)
        self.stock.sauver()
        await i.response.edit_message(embed=self.carte(i.guild, c), view=self.vue(i.guild, c))
        await self.prevenir(c, f"{emoji(i.guild, 'gg')} Bonne nouvelle : ta candidature pour devenir modérateur sur **{self.config['nom']}** "
                               f"est **acceptée** ! Un membre du staff va te contacter.")

    async def demander_raison(self, i, ident):
        if not est_modo(i, self.config):
            return await i.response.send_message('Réservé aux modérateurs.', ephemeral=True)
        if self.a_traiter(i, ident) is None:
            return await i.response.send_message('Candidature déjà traitée.', ephemeral=True)
        await i.response.send_modal(ModalRefusCandidature(self, ident))

    async def refuser(self, i, ident, raison):
        c = self.a_traiter(i, ident)
        if c is None:
            return await i.response.send_message('Candidature déjà traitée.', ephemeral=True)
        c.update(statut='refusee', modo=i.user.id, raison=raison)
        self.stock.sauver()
        salon = i.guild.get_channel(c['salon'])
        if salon:
            try:
                await salon.get_partial_message(c['message']).edit(embed=self.carte(i.guild, c), view=self.vue(i.guild, c))
            except discord.HTTPException:
                pass
        await i.response.send_message(f"{emoji(i.guild, 'acceptee')} Candidature refusée, le candidat est prévenu.", ephemeral=True)
        await self.prevenir(c, f"{emoji(i.guild, 'modo')} Merci pour ta candidature sur **{self.config['nom']}**. Elle n'est pas retenue cette fois"
                               + (f" : {raison}" if raison else '.') + "\nTu pourras retenter ta chance plus tard !")

    async def prevenir(self, c, texte):
        try:
            utilisateur = self.bot.get_user(c['membre']) or await self.bot.fetch_user(c['membre'])
            await utilisateur.send(texte)
        except discord.HTTPException:
            pass

    async def installer(self, guild):
        return await self.bot.classement.publier(guild, 'candidatures', 'candidatures', embed=panneau(guild, self.config),
                                                 view=VuePostuler(self.bot, guild))
