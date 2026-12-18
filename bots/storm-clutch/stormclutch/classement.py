"""Leaderboard : soumissions de rang (vérifiées par les modos), classement tenu à jour, hall of fame, saisons."""
import asyncio
import logging
import time
from pathlib import PurePosixPath

import discord

from . import textes
from .emojis import fournis
from .traductions import BoutonTraduire, vue as vue_traduire
from .outils import (echapper, emoji, emoji_bouton, emoji_rang, emojis_manquants, est_modo, mention_salon, nombre,
                     nouvel_id, trouver_role, trouver_salon)

log = logging.getLogger('stormclutch')

TAILLE_MAX = 10 * 1024 * 1024  # 10 Mo : au-delà, le bot ne peut pas renvoyer l'image
ATTENTE_ENTRE_DEUX = 30  # secondes entre deux soumissions d'un même membre
PSEUDO_MIN, PSEUDO_MAX = 2, 32  # pseudo Fortnite (Epic) demandé dans le formulaire
VERT, ROUGE, GRIS, OR = 0x3DDC84, 0xF04747, 0x747F8D, 0xFFD166


class VueBase(discord.ui.View):
    async def on_error(self, interaction, erreur, item):
        await signaler(interaction, erreur)


async def signaler(interaction, erreur):
    log.exception('Erreur pendant une interaction', exc_info=erreur)
    texte = f"{emoji(interaction.guild, 'attention')} Something went wrong. Please try again in a moment."
    try:
        if interaction.response.is_done():
            await interaction.followup.send(texte, ephemeral=True)
        else:
            await interaction.response.send_message(texte, ephemeral=True)
    except discord.HTTPException:
        pass


class ModalBase(discord.ui.Modal):
    async def on_error(self, interaction, erreur):
        await signaler(interaction, erreur)


class VueClassement(VueBase):
    """Boutons « Submit my rank » et « My position » (les clics marchent même après un redémarrage)."""

    def __init__(self, bot, guild=None, position=True, traduire=None):
        super().__init__(timeout=None)
        self.bot = bot
        self.envoyer.emoji = emoji_bouton(guild, 'soumettre')
        self.position.emoji = emoji_bouton(guild, 'position')
        if not position:
            self.remove_item(self.position)
        if traduire:
            self.add_item(BoutonTraduire(traduire, guild))

    @discord.ui.button(label='Submit my rank', style=discord.ButtonStyle.primary, custom_id='sc:envoyer')
    async def envoyer(self, interaction, bouton):
        await interaction.response.send_modal(ModalSoumission(self.bot.classement, interaction.guild, interaction.user))

    @discord.ui.button(label='My position', style=discord.ButtonStyle.secondary, custom_id='sc:position')
    async def position(self, interaction, bouton):
        await self.bot.classement.montrer_place(interaction, interaction.user)


class BoutonAvis(discord.ui.DynamicItem[discord.ui.Button], template=r'sc:(?P<action>ok|non):(?P<id>[0-9a-z]+)'):
    """Boutons Approve / Reject d'une soumission (l'id de la soumission est dans le bouton)."""

    def __init__(self, action, ident, guild=None):
        accepter = action == 'ok'
        super().__init__(discord.ui.Button(
            label='Approve' if accepter else 'Reject',
            style=discord.ButtonStyle.success if accepter else discord.ButtonStyle.danger,
            emoji=emoji_bouton(guild, 'accepter' if accepter else 'refuser'),
            custom_id=f'sc:{action}:{ident}',
        ))
        self.action, self.ident = action, ident

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match['action'], match['id'])

    async def callback(self, interaction):
        try:
            if self.action == 'ok':
                await interaction.client.classement.accepter(interaction, self.ident)
            else:
                await interaction.client.classement.demander_raison(interaction, self.ident)
        except Exception as erreur:  # noqa: BLE001
            await signaler(interaction, erreur)


class ModalSoumission(ModalBase):
    def __init__(self, cl, guild, membre=None):
        super().__init__(title='Submit your rank', custom_id='sc:soumission', timeout=1800)
        self.cl = cl
        score = cl.config['score']
        options = [discord.SelectOption(label=r['nom'], value=r['nom'], emoji=emoji_rang(guild, r, bouton=True))
                   for r in reversed(cl.config['rangs'])]
        self.rang = discord.ui.Select(placeholder='Pick your rank', options=options, min_values=1, max_values=1)
        self.score = discord.ui.TextInput(placeholder='e.g. 1250', required=bool(score['obligatoire']), max_length=13)
        self.preuve = discord.ui.FileUpload(required=True, min_values=1, max_values=1)
        self.pseudo = discord.ui.TextInput(placeholder='e.g. Noblaze', min_length=PSEUDO_MIN, max_length=PSEUDO_MAX,
                                           default=cl.dernier_pseudo(membre.id) if membre else None)
        self.add_item(discord.ui.Label(text='Fortnite username', description='Exactly as on your screenshot', component=self.pseudo))
        self.add_item(discord.ui.Label(text='Your rank', component=self.rang))
        self.add_item(discord.ui.Label(text=score['nom'], description='Whole number' + ('' if score['obligatoire'] else ' (optional)'), component=self.score))
        self.add_item(discord.ui.Label(text='Screenshot', description='In front of the Statistics panel, with your username visible', component=self.preuve))

    async def on_submit(self, interaction):
        rang = self.rang.values[0] if self.rang.values else None
        fichier = self.preuve.values[0] if self.preuve.values else capture_brute(interaction)
        if rang is None or fichier is None:
            quoi = 'your rank' if rang is None else 'your screenshot'
            return await interaction.response.send_message(
                f"{emoji(interaction.guild, 'refusee')} Discord didn't send {quoi}. Please try again, or type `/submit` "
                f"and fill in the **screenshot** and **rank** options.", ephemeral=True)
        await self.cl.soumettre(interaction, rang, self.score.value, fichier, self.pseudo.value)


def capture_brute(interaction):
    """La capture lue directement dans les données du formulaire, quand discord.py ne l'a pas trouvée. None si absente."""
    data = interaction.data or {}
    jointes = (data.get('resolved') or {}).get('attachments') or {}
    ids = []

    def parcourir(composants):
        for c in composants or []:
            if c.get('type') == 19:
                ids.extend(str(v) for v in c.get('values') or [])
            parcourir(c.get('components'))
            if c.get('component'):
                parcourir([c['component']])

    parcourir(data.get('components'))
    choix = [jointes[k] for k in ids if k in jointes] or (list(jointes.values()) if len(jointes) == 1 else [])
    if not choix:
        log.warning('Formulaire Submit : capture absente (ids envoyés : %s, pièces jointes reçues : %s)', ids, list(jointes))
        return None
    log.warning('Formulaire Submit : capture retrouvée dans les données brutes (ids %s, pièces jointes %s)', ids, list(jointes))
    return discord.Attachment(data=choix[0], state=interaction._state)


class ModalRefus(ModalBase):
    def __init__(self, cl, ident):
        super().__init__(title='Reject the submission', custom_id=f'sc:raison:{ident}', timeout=900)
        self.cl, self.ident = cl, ident
        self.raison = discord.ui.TextInput(style=discord.TextStyle.paragraph, required=False, max_length=300,
                                           placeholder='e.g. Your name is not visible on the screenshot.')
        self.add_item(discord.ui.Label(text='Reason (sent to the player)', component=self.raison))

    async def on_submit(self, interaction):
        await self.cl.refuser(interaction, self.ident, self.raison.value.strip())


class VueSaison(VueBase):
    def __init__(self, cl, saison):
        super().__init__(timeout=300)
        self.cl, self.saison = cl, saison
        self.fermer.label = f'Close season {saison}'

    @discord.ui.button(style=discord.ButtonStyle.danger)
    async def fermer(self, interaction, bouton):
        await self.cl.fin_saison(interaction, self.saison)


class Classement:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock
        self.verrou = asyncio.Lock()
        self.dernieres = {}  # membre → instant de sa dernière soumission
        self.migrer_rangs()

    @property
    def d(self):
        return self.stock.d

    # ---------- Rangs ----------
    def index_rang(self, nom):
        return next((k for k, r in enumerate(self.config['rangs']) if r['nom'] == nom), -1)

    def nom_actuel(self, nom):
        """Rang d'une ancienne version : sans division (« Diamond ») → sa première division (« Diamond I ») ;
        division d'un rang qui n'en a pas (« Elite II ») → le rang seul (« Elite »)."""
        if self.index_rang(nom) >= 0:
            return nom
        base = nom.rsplit(' ', 1)[0] if nom.rsplit(' ', 1)[-1] in ('I', 'II', 'III') else None
        if base and self.index_rang(base) >= 0:
            return base
        return next((r['nom'] for r in self.config['rangs'] if r['nom'].startswith(f'{nom} ')), nom)

    def migrer_rangs(self):
        """Données enregistrées avec les anciens rangs : passées aux rangs actuels (une fois)."""
        entrees = [*self.d['classement'].values(), *self.d['soumissions'].values(),
                   *(x for p in self.d['palmares'] for x in p.get('top', []))]
        change = False
        for x in entrees:
            if isinstance(x, dict) and x.get('rang') and self.nom_actuel(x['rang']) != x['rang']:
                x['rang'] = self.nom_actuel(x['rang'])
                change = True
        if change:
            self.stock.sauver()

    def rang(self, nom):
        k = self.index_rang(nom)
        return self.config['rangs'][k] if k >= 0 else None

    def texte_rang(self, guild, nom):
        r = self.rang(nom)
        if not r:
            return echapper(nom)
        icone = emoji_rang(guild, r)
        return f"{icone} {r['nom']}" if icone else r['nom']

    def texte_score(self, valeur):
        return '' if valeur is None else f" · **{nombre(valeur)}**"

    def tries(self):
        desc = self.config['score'].get('ordre', 'desc') != 'asc'

        def cle(x):
            score = x.get('score')
            return (-self.index_rang(x['rang']), score is None, (-score if desc else score) if score is not None else 0, x.get('date', 0))

        return sorted(self.d['classement'].values(), key=cle)

    def place_de(self, membre_id):
        for k, x in enumerate(self.tries()):
            if x['membre'] == membre_id:
                return k + 1, x
        return None, None

    # ---------- Messages tenus à jour ----------
    async def publier(self, guild, cle, salon_cle, **contenu):
        nom = self.config['salons'][salon_cle]
        salon = trouver_salon(guild, nom)
        if salon is None:
            return f"{emoji(guild, 'attention')} #{nom}: channel not found"
        m = self.d['messages'].get(cle)
        if m and m['salon'] == salon.id:
            try:
                await salon.get_partial_message(m['message']).edit(**contenu)
                return f"{emoji(guild, 'accepter')} {salon.mention}: updated"
            except discord.NotFound:
                pass
        message = await salon.send(**contenu)
        self.d['messages'][cle] = {'salon': salon.id, 'message': message.id}
        self.stock.sauver()
        return f"{emoji(guild, 'accepter')} {salon.mention}: posted"

    async def rafraichir(self, guild):
        """Remet à jour les messages fixes déjà postés (émojis des boutons ajoutés au serveur), sans rien poster de nouveau."""
        b = self.bot
        for cle, salon_cle, contenu in (
                ('regles', 'regles', lambda: {'embed': textes.regles(b, guild), 'view': vue_traduire(guild, 'concours')}),
                ('panneau', 'soumissions', lambda: {'embed': textes.panneau_soumissions(b, guild), 'view': VueClassement(b, guild, traduire='soumettre')}),
                ('pantheon', 'pantheon', lambda: {'embed': textes.pantheon(b, guild), 'view': vue_traduire(guild, 'pantheon')})):
            if self.d['messages'].get(cle):
                await self.publier(guild, cle, salon_cle, **contenu())

    async def retirer_guide(self, guild):
        """L'ancien message de #how-to-submit (avant la v3.0) : son contenu est maintenant dans #submit-rank."""
        m = self.d['messages'].pop('guide', None)
        if not m:
            return None
        self.stock.sauver()
        salon = guild.get_channel(m['salon'])
        if salon is None:
            return None
        try:
            await salon.get_partial_message(m['message']).delete()
        except discord.HTTPException:
            pass
        return (f"{emoji(guild, 'remplacee')} {salon.mention}: old guide removed, it's now in "
                f"{mention_salon(guild, self.config['salons']['soumissions'])} (you can delete {salon.mention})")

    def embed_classement(self, guild):
        liste = self.tries()
        medailles = [emoji(guild, 'or'), emoji(guild, 'argent'), emoji(guild, 'bronze')]
        lignes = []
        for k, x in enumerate(liste[: self.config['taille']]):
            tete = medailles[k] if k < 3 else f'`#{k + 1}`'
            lignes.append(f"{tete} **{echapper(x['nom'])}** · {self.texte_rang(guild, x['rang'])}{self.texte_score(x.get('score'))}")
        description = '\n'.join(lignes) or f"{emoji(guild, 'sablier')} No approved submissions yet. Be the first!"
        embed = discord.Embed(title=f"{emoji(guild, 'trophee')} {self.config['nom']} Leaderboard · Season {self.d['saison']}",
                              description=description, color=self.config['couleur'], timestamp=discord.utils.utcnow())
        embed.set_footer(text=f"{len(liste)} ranked player{'s' if len(liste) != 1 else ''} · Updated")
        return embed

    async def maj_classement(self, guild, annoncer=True):
        async with self.verrou:
            ligne = await self.publier(guild, 'classement', 'classement', embed=self.embed_classement(guild), view=VueClassement(self.bot, guild))
            liste = self.tries()
            haut = liste[0]['membre'] if liste else None
            if haut != self.d.get('premier'):
                self.d['premier'] = haut
                self.stock.sauver()
                if haut and annoncer:
                    await self.annoncer_premier(guild, liste[0])
            return ligne

    async def annoncer_premier(self, guild, x):
        salon = trouver_salon(guild, self.config['salons']['pantheon'])
        if salon is None:
            return
        embed = discord.Embed(
            title=f"{emoji(guild, 'roi')} New #1 on the leaderboard!",
            description=f"**{echapper(x['nom'])}** takes the top spot · {self.texte_rang(guild, x['rang'])}{self.texte_score(x.get('score'))}",
            color=OR, timestamp=discord.utils.utcnow())
        embed.set_footer(text=f"Season {self.d['saison']}")
        if x.get('avatar'):
            embed.set_thumbnail(url=x['avatar'])
        try:
            await salon.send(content=f"{emoji(guild, 'etincelles')} <@{x['membre']}>", embed=embed,
                             allowed_mentions=discord.AllowedMentions(users=True))
        except discord.HTTPException:
            log.exception('Hall of fame : message impossible')

    # ---------- Soumissions ----------
    def carte(self, guild, s, image):
        statut = s['statut']
        lignes = {
            'attente': f"{emoji(guild, 'attente')} Waiting for a moderator",
            'acceptee': f"{emoji(guild, 'acceptee')} Approved by <@{s.get('moderateur')}>",
            'refusee': f"{emoji(guild, 'refusee')} Rejected by <@{s.get('moderateur')}>" + (f"\n> {echapper(s['raison'])}" if s.get('raison') else ''),
            'remplacee': f"{emoji(guild, 'remplacee')} Replaced by a newer submission",
        }
        couleurs = {'attente': self.config['couleur'], 'acceptee': VERT, 'refusee': ROUGE, 'remplacee': GRIS}
        embed = discord.Embed(title=f"{emoji(guild, 'soumettre')} Rank submission", color=couleurs[statut],
                              timestamp=discord.utils.utcnow() if statut != 'attente' else None)
        embed.set_author(name=s['nom'], icon_url=s.get('avatar'))
        if s.get('pseudo'):
            embed.add_field(name='Fortnite username', value=f"**{echapper(s['pseudo'])}**", inline=True)
        embed.add_field(name='Rank', value=self.texte_rang(guild, s['rang']), inline=True)
        if s.get('score') is not None:
            embed.add_field(name=self.config['score']['nom'], value=f"**{nombre(s['score'])}**", inline=True)
        embed.add_field(name='Status', value=lignes[statut], inline=False)
        if image:
            embed.set_image(url=image)
        embed.set_footer(text=f"Player ID {s['membre']} · #{s['id']}")
        return embed

    @staticmethod
    def image_de(message):
        """L'image de la fiche, à remettre quand on la modifie. attachment://… garde la capture dans la fiche :
        avec l'adresse du CDN, Discord afficherait aussi la pièce jointe au-dessus."""
        if message and message.attachments:
            return f'attachment://{message.attachments[0].filename}'
        if message and message.embeds and message.embeds[0].image:
            return message.embeds[0].image.url
        return None

    def vue_avis(self, guild, ident):
        vue = discord.ui.View(timeout=None)
        vue.add_item(BoutonAvis('ok', ident, guild))
        vue.add_item(BoutonAvis('non', ident, guild))
        return vue

    def lire_score(self, texte):
        brut = ''.join(c for c in str(texte or '') if c not in " ,.'’_\u202f\u00a0")
        if not brut:
            return None, None
        if not brut.isdigit() or len(brut) > 12:
            return None, f"Your {self.config['score']['nom'].lower()} must be a whole number, like 1250."
        return int(brut), None

    def dernier_pseudo(self, membre_id):
        """Le pseudo Fortnite donné à la dernière soumission (pour pré-remplir le formulaire)."""
        siennes = [s for s in self.d['soumissions'].values() if s['membre'] == membre_id and s.get('pseudo')]
        return max(siennes, key=lambda s: s['cree'])['pseudo'] if siennes else None

    def salon_verification(self, guild):
        """Le salon staff où arrivent les fiches à vérifier (sinon #logs). Jamais un salon public."""
        s = self.config['salons']
        return trouver_salon(guild, s.get('verification')) or trouver_salon(guild, s['logs'])

    async def soumettre(self, i, rang, score_texte, fichier, pseudo=''):
        guild = i.guild
        e = lambda cle: emoji(guild, cle)  # noqa: E731
        refus = None
        score, erreur_score = self.lire_score(score_texte)
        pseudo = ' '.join((pseudo or '').split())
        if self.rang(rang) is None:
            refus = 'Unknown rank.'
        elif not PSEUDO_MIN <= len(pseudo) <= PSEUDO_MAX:
            refus = 'Add your Fortnite username (as on your screenshot).'
        elif erreur_score:
            refus = erreur_score
        elif score is None and self.config['score']['obligatoire']:
            refus = f"Add your {self.config['score']['nom'].lower()}."
        elif fichier is None or not (fichier.content_type or '').startswith('image/'):
            refus = 'Your screenshot must be an image (PNG or JPG).'
        elif fichier.size > TAILLE_MAX:
            refus = 'Your screenshot is too heavy (10 MB max).'
        elif time.time() - self.dernieres.get(i.user.id, 0) < ATTENTE_ENTRE_DEUX:
            refus = 'Slow down! Wait a few seconds before submitting again.'
        if refus:
            return await i.response.send_message(f"{e('refusee')} {refus}", ephemeral=True)
        salon = self.salon_verification(guild)
        if salon is None:
            return await i.response.send_message(f"{e('attention')} The staff channel for submissions is missing. Please tell a moderator.", ephemeral=True)
        self.dernieres[i.user.id] = time.time()
        await i.response.defer(ephemeral=True, thinking=True)

        extension = PurePosixPath(fichier.filename).suffix.lower()
        nom_fichier = 'proof' + (extension if extension in ('.png', '.jpg', '.jpeg', '.webp', '.gif') else '.png')
        image = await fichier.to_file(filename=nom_fichier)
        s = {
            'id': nouvel_id(), 'membre': i.user.id, 'nom': i.user.display_name, 'avatar': i.user.display_avatar.url,
            'rang': rang, 'score': score, 'pseudo': pseudo, 'statut': 'attente', 'cree': int(time.time()),
        }
        # Une nouvelle soumission remplace celle qui attend encore
        for ancienne in self.d['soumissions'].values():
            if ancienne['membre'] == i.user.id and ancienne['statut'] == 'attente':
                ancienne['statut'] = 'remplacee'
                await self.maj_carte(guild, ancienne)
        message = await salon.send(content=i.user.mention, embed=self.carte(guild, s, f'attachment://{nom_fichier}'), file=image,
                                   view=self.vue_avis(guild, s['id']), allowed_mentions=discord.AllowedMentions.none())
        s['salon'], s['message'] = salon.id, message.id
        self.d['soumissions'][s['id']] = s
        self.stock.sauver()
        await i.followup.send(f"{e('acceptee')} Submission sent! A moderator will check it. You'll get a DM with the result.", ephemeral=True)

    async def maj_carte(self, guild, s):
        salon = guild.get_channel(s.get('salon') or 0)
        if salon is None:
            return
        try:
            message = await salon.fetch_message(s['message'])
            await message.edit(embed=self.carte(guild, s, self.image_de(message)), view=None)
        except discord.HTTPException:
            pass

    def soumission_en_attente(self, i, ident):
        s = self.d['soumissions'].get(ident)
        if s is None or s['statut'] != 'attente':
            return None, 'This submission was already handled.'
        return s, None

    async def accepter(self, i, ident):
        guild = i.guild
        if not est_modo(i, self.config):
            return await i.response.send_message(f"{emoji(guild, 'modo')} Only moderators can review submissions.", ephemeral=True)
        s, erreur = self.soumission_en_attente(i, ident)
        if erreur:
            return await i.response.send_message(erreur, ephemeral=True)
        s.update(statut='acceptee', moderateur=i.user.id, traitee=int(time.time()))
        self.d['classement'][str(s['membre'])] = {
            'membre': s['membre'], 'nom': s['nom'], 'avatar': s.get('avatar'), 'rang': s['rang'], 'score': s.get('score'), 'pseudo': s.get('pseudo'),
            'preuve': i.message.jump_url if i.message else None, 'date': int(time.time()),
        }
        self.stock.sauver()
        await i.response.edit_message(embed=self.carte(guild, s, self.image_de(i.message)), view=None)

        probleme = await self.donner_role(guild, s['membre'], s['rang'])
        await self.maj_classement(guild)
        place, _ = self.place_de(s['membre'])
        await self.message_prive(s['membre'], f"{emoji(guild, 'acceptee')} Your rank on **{guild.name}** was approved: {self.texte_rang(guild, s['rang'])}"
                                              f"{self.texte_score(s.get('score'))}. You're **#{place}** on the leaderboard! {emoji(guild, 'gg')}")
        await self.journal(guild, f"{emoji(guild, 'acceptee')} {i.user.mention} approved **{echapper(s['nom'])}** · {self.texte_rang(guild, s['rang'])}"
                                  f"{self.texte_score(s.get('score'))} → #{place}")
        if probleme:
            await i.followup.send(probleme, ephemeral=True)

    async def demander_raison(self, i, ident):
        if not est_modo(i, self.config):
            return await i.response.send_message(f"{emoji(i.guild, 'modo')} Only moderators can review submissions.", ephemeral=True)
        _, erreur = self.soumission_en_attente(i, ident)
        if erreur:
            return await i.response.send_message(erreur, ephemeral=True)
        await i.response.send_modal(ModalRefus(self, ident))

    async def refuser(self, i, ident, raison):
        guild = i.guild
        s, erreur = self.soumission_en_attente(i, ident)
        if erreur:
            return await i.response.send_message(erreur, ephemeral=True)
        s.update(statut='refusee', moderateur=i.user.id, raison=raison, traitee=int(time.time()))
        self.stock.sauver()
        if i.message:
            await i.response.edit_message(embed=self.carte(guild, s, self.image_de(i.message)), view=None)
        else:
            await self.maj_carte(guild, s)
            await i.response.send_message('Submission rejected.', ephemeral=True)
        await self.message_prive(s['membre'], f"{emoji(guild, 'refusee')} Your rank submission on **{guild.name}** was rejected."
                                              + (f"\n> {raison}" if raison else '')
                                              + f"\nYou can submit again in {mention_salon(guild, self.config['salons']['soumissions'])}.")
        await self.journal(guild, f"{emoji(guild, 'refusee')} {i.user.mention} rejected **{echapper(s['nom'])}**" + (f" · {echapper(raison)}" if raison else ''))

    # ---------- Rôles, messages privés, journal ----------
    async def donner_role(self, guild, membre_id, rang):
        r = self.rang(rang)
        if not r or not r.get('role'):
            return None
        role = trouver_role(guild, r['role'])
        if role is None:
            return f"{emoji(guild, 'attention')} Role **{r['role']}** not found: no role given."
        try:
            membre = guild.get_member(membre_id) or await guild.fetch_member(membre_id)
            if role not in membre.roles:
                await membre.add_roles(role, reason=f'Leaderboard: {rang} approved')
        except discord.NotFound:
            return f"{emoji(guild, 'attention')} This player left the server: no role given."
        except discord.Forbidden:
            return f"{emoji(guild, 'attention')} I can't give {role.mention}: put my role above it (Server Settings → Roles)."
        return None

    async def message_prive(self, membre_id, texte):
        try:
            utilisateur = self.bot.get_user(membre_id) or await self.bot.fetch_user(membre_id)
            await utilisateur.send(texte)
        except discord.HTTPException:
            pass  # messages privés fermés

    async def journal(self, guild, texte):
        salon = trouver_salon(guild, self.config['salons'].get('logs'))
        if salon:
            try:
                await salon.send(texte)
            except discord.HTTPException:
                pass

    # ---------- Commandes ----------
    async def montrer_place(self, i, membre):
        guild = i.guild
        soi = membre.id == i.user.id
        place, x = self.place_de(membre.id)
        total = len(self.d['classement'])
        if x:
            sujet = "You're" if soi else f"**{echapper(membre.display_name)}** is"
            texte = f"{emoji(guild, 'position')} {sujet} **#{place}** of {total} · {self.texte_rang(guild, x['rang'])}{self.texte_score(x.get('score'))}"
            if x.get('preuve'):
                texte += f"\n{emoji(guild, 'puce')} [Approved submission]({x['preuve']})"
        else:
            sujet = "You're" if soi else f"**{echapper(membre.display_name)}** is"
            texte = f"{emoji(guild, 'sablier')} {sujet} not on the leaderboard yet."
            if any(s['membre'] == membre.id and s['statut'] == 'attente' for s in self.d['soumissions'].values()):
                texte += f"\n{emoji(guild, 'attente')} A submission is waiting for a moderator."
            elif soi:
                texte += f"\n{emoji(guild, 'soumettre')} Use **Submit my rank** or `/submit` to get in."
        await i.response.send_message(texte, ephemeral=True)

    async def installer(self, guild):
        """Messages du leaderboard (règles, envoi du rang, classement, hall of fame) et vérifications : lignes du compte rendu."""
        c = self.config
        b = self.bot
        lignes = [
            await self.publier(guild, 'regles', 'regles', embed=textes.regles(b, guild), view=vue_traduire(guild, 'concours')),
            await self.publier(guild, 'panneau', 'soumissions', embed=textes.panneau_soumissions(b, guild),
                               view=VueClassement(b, guild, traduire='soumettre')),
            await self.maj_classement(guild, annoncer=False),
            await self.publier(guild, 'pantheon', 'pantheon', embed=textes.pantheon(b, guild), view=vue_traduire(guild, 'pantheon')),
        ]
        ancien = await self.retirer_guide(guild)
        if ancien:
            lignes.insert(1, ancien)
        createurs = self.bot.vocaux.createurs(guild)
        if createurs:
            lignes.append(f"{emoji(guild, 'micro')} Voice creators: " + ', '.join(x.mention for x in createurs))
        else:
            lignes.append(f"{emoji(guild, 'attention')} No voice channel starting with « {c['vocaux']['prefixe']} » in « {c['vocaux']['categorie']} »")
        for r in c['rangs']:
            if r.get('role') and trouver_role(guild, r['role']) is None:
                lignes.append(f"{emoji(guild, 'attention')} Role « {r['role']} » not found")
        manquants = emojis_manquants(guild, [r.get('emojiServeur') for r in c['rangs']] + fournis() + list(c['plateformes'].values()))
        if manquants:
            lignes.append(f"{emoji(guild, 'attention')} {len(manquants)} emoji(s) missing, standard ones used instead: " + ', '.join(manquants[:12]))
        return lignes

    # ---------- /top et récap de la semaine ----------
    def groupes_plateformes(self):
        """{'PlayStation': ['PlayStation 5', 'PlayStation 4'], 'PC': ['PC']…} : rôles regroupés par émoji."""
        groupes = {}
        for nom, nom_emoji in self.config['plateformes'].items():
            groupe = next((g for g, (e, _) in groupes.items() if e == nom_emoji), None)
            if groupe is None:
                groupes[nom.split()[0]] = (nom_emoji, [nom])
            else:
                groupes[groupe][1].append(nom)
        return {g: roles for g, (_, roles) in groupes.items()}

    async def top(self, i, plateforme, region):
        guild = i.guild
        await i.response.defer(ephemeral=True, thinking=True)
        liste = self.tries()
        if plateforme or region:
            roles_plateforme = set(self.groupes_plateformes().get(plateforme, [])) if plateforme else None
            gardes, recherches = [], 0
            for x in liste:
                m = guild.get_member(x['membre'])
                if m is None and not guild.chunked and recherches < 100:
                    recherches += 1
                    try:
                        m = await guild.fetch_member(x['membre'])
                    except discord.HTTPException:
                        m = None
                if m is None:
                    continue
                noms = {r.name for r in m.roles}
                if (roles_plateforme is None or noms & roles_plateforme) and (region is None or region in noms):
                    gardes.append(x)
            liste = gardes
        filtre = ' · '.join(f for f in (plateforme, region) if f)
        medailles = [emoji(guild, 'or'), emoji(guild, 'argent'), emoji(guild, 'bronze')]
        lignes = [f"{medailles[k] if k < 3 else f'`#{k + 1}`'} **{echapper(x['nom'])}** · {self.texte_rang(guild, x['rang'])}{self.texte_score(x.get('score'))}"
                  for k, x in enumerate(liste[:15])]
        embed = discord.Embed(title=f"{emoji(guild, 'trophee')} Top{' · ' + filtre if filtre else ''}", color=self.config['couleur'],
                              description='\n'.join(lignes) or f"{emoji(guild, 'sablier')} Nobody here yet.")
        embed.set_footer(text=f"Season {self.d['saison']} · {len(liste)} player{'s' if len(liste) != 1 else ''}")
        await i.followup.send(embed=embed, ephemeral=True)

    def instantane(self):
        return {str(x['membre']): k + 1 for k, x in enumerate(self.tries())}

    async def recap(self, guild):
        """Bilan de la semaine : qui est monté, qui est arrivé dans le leaderboard (posté dans le hall of fame)."""
        avant = self.d.get('semaine') or {}
        apres = self.instantane()
        self.d['semaine'] = apres
        self.stock.sauver()
        salon = trouver_salon(guild, self.config['salons']['pantheon'])
        if not avant or not apres or salon is None:
            return
        par_id = {str(x['membre']): x for x in self.tries()}
        montees = sorted(((avant[u] - p, p, u) for u, p in apres.items() if u in avant and avant[u] > p), key=lambda m: (-m[0], m[1]))[:5]
        nouveaux = sorted((p, u) for u, p in apres.items() if u not in avant)[:5]
        if not montees and not nouveaux:
            return
        haut = self.tries()[0]
        embed = discord.Embed(title=f"{emoji(guild, 'monter')} Leaderboard · week recap", color=self.config['couleur'],
                              description=f"{emoji(guild, 'couronne')} #1 **{echapper(haut['nom'])}** · {self.texte_rang(guild, haut['rang'])}"
                                          f"{self.texte_score(haut.get('score'))}")
        if montees:
            embed.add_field(name=f"{emoji(guild, 'flamme')} Biggest climbs", inline=False, value='\n'.join(
                f"`#{p}` **{echapper(par_id[u]['nom'])}** ▲ {gain}" for gain, p, u in montees))
        if nouveaux:
            embed.add_field(name=f"{emoji(guild, 'nouveau')} New on the leaderboard", inline=False, value='\n'.join(
                f"`#{p}` **{echapper(par_id[u]['nom'])}** · {self.texte_rang(guild, par_id[u]['rang'])}" for p, u in nouveaux))
        embed.set_footer(text=f"Season {self.d['saison']} · {len(apres)} ranked")
        try:
            await salon.send(embed=embed)
        except discord.HTTPException:
            log.exception('Récap du leaderboard impossible')

    async def fixer(self, i, membre, rang, score):
        guild = i.guild
        self.d['classement'][str(membre.id)] = {
            'membre': membre.id, 'nom': membre.display_name, 'avatar': membre.display_avatar.url, 'rang': rang, 'score': score,
            'preuve': None, 'date': int(time.time()),
        }
        self.stock.sauver()
        await i.response.defer(ephemeral=True, thinking=True)
        probleme = await self.donner_role(guild, membre.id, rang)
        await self.maj_classement(guild)
        place, _ = self.place_de(membre.id)
        await self.journal(guild, f"{emoji(guild, 'modo')} {i.user.mention} set **{echapper(membre.display_name)}** to {self.texte_rang(guild, rang)}"
                                  f"{self.texte_score(score)} → #{place}")
        await i.followup.send(f"{emoji(guild, 'acceptee')} {membre.mention} is now **#{place}** · {self.texte_rang(guild, rang)}{self.texte_score(score)}"
                              + (f"\n{probleme}" if probleme else ''), ephemeral=True)

    async def retirer(self, i, membre):
        guild = i.guild
        if self.d['classement'].pop(str(membre.id), None) is None:
            return await i.response.send_message(f"{membre.mention} is not on the leaderboard.", ephemeral=True)
        self.stock.sauver()
        await i.response.defer(ephemeral=True, thinking=True)
        await self.maj_classement(guild, annoncer=False)
        await self.journal(guild, f"{emoji(guild, 'modo')} {i.user.mention} removed **{echapper(membre.display_name)}** from the leaderboard")
        await i.followup.send(f"{emoji(guild, 'acceptee')} {membre.mention} was removed from the leaderboard.", ephemeral=True)

    async def proposer_fin_saison(self, i):
        n = self.d['saison']
        await i.response.send_message(
            f"{emoji(i.guild, 'attention')} Close **season {n}**? The podium goes to the hall of fame, then the leaderboard is emptied "
            f"(roles are kept).", view=VueSaison(self, n), ephemeral=True)

    async def fin_saison(self, i, n):
        guild = i.guild
        if not est_modo(i, self.config):
            return await i.response.send_message('Only moderators can do that.', ephemeral=True)
        if self.d['saison'] != n:
            return await i.response.edit_message(content=f'Season {n} is already closed.', view=None)
        await i.response.edit_message(content=f"{emoji(guild, 'attente')} Closing season {n}…", view=None)
        liste = self.tries()
        if liste:
            medailles = [emoji(guild, 'or'), emoji(guild, 'argent'), emoji(guild, 'bronze')]
            lignes = [f"{medailles[k]} **{echapper(x['nom'])}** · {self.texte_rang(guild, x['rang'])}{self.texte_score(x.get('score'))}"
                      for k, x in enumerate(liste[:3])]
            suite = [f"`#{k + 4}` {echapper(x['nom'])} · {self.texte_rang(guild, x['rang'])}{self.texte_score(x.get('score'))}"
                     for k, x in enumerate(liste[3:10])]
            embed = discord.Embed(title=f"{emoji(guild, 'champion')} Season {n} · Final podium",
                                  description='\n'.join(lignes) + ('\n\n' + '\n'.join(suite) if suite else ''),
                                  color=OR, timestamp=discord.utils.utcnow())
            embed.set_footer(text=f"{len(liste)} ranked player{'s' if len(liste) != 1 else ''}")
            salon = trouver_salon(guild, self.config['salons']['pantheon'])
            if salon:
                mentions = ' '.join(f"<@{x['membre']}>" for x in liste[:3])
                await salon.send(content=f"{emoji(guild, 'gg')} GG {mentions}", embed=embed, allowed_mentions=discord.AllowedMentions(users=True))
        self.d['palmares'].append({'saison': n, 'date': int(time.time()), 'top': liste[:10]})
        self.d['classement'] = {}
        self.d['premier'] = None
        self.d['semaine'] = {}
        self.d['saison'] = n + 1
        self.stock.sauver()
        await self.maj_classement(guild, annoncer=False)
        await self.journal(guild, f"{emoji(guild, 'champion')} {i.user.mention} closed season {n}")
        await i.edit_original_response(content=f"{emoji(guild, 'acceptee')} Season {n} closed. Season {n + 1} starts now!")
