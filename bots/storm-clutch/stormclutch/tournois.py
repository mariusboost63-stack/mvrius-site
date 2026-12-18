"""Tournois : /tournament create (inscriptions en solo ou en équipe), /tournament start (tableau à élimination directe),
les modos donnent le vainqueur de chaque match dans le menu du tableau, le champion va dans le hall of fame."""
import logging
import random
import time

import discord

from .classement import ModalBase, VueBase
from .outils import echapper, emoji, emoji_bouton, est_modo, nombre, trouver_salon

log = logging.getLogger('stormclutch')
FORMATS = {1: 'Solo', 2: 'Duos', 3: 'Trios', 4: 'Squads'}


def nom_tour(nb_matchs):
    return {1: 'Final', 2: 'Semifinals', 4: 'Quarterfinals'}.get(nb_matchs, f'Round of {nb_matchs * 2}')


class VueInscription(VueBase):
    def __init__(self, bot, guild=None, t=None):
        super().__init__(timeout=None)
        self.bot = bot
        self.inscrire.emoji = emoji_bouton(guild, 'soumettre')
        if t:
            plein = len(t['equipes']) >= t['taille']
            self.inscrire.disabled = plein
            self.inscrire.label = 'Full' if plein else ('Register' if t['format'] == 1 else 'Register my team')

    @discord.ui.button(label='Register', style=discord.ButtonStyle.success, custom_id='to:inscrire')
    async def inscrire(self, interaction, bouton):
        await self.bot.tournois.inscrire(interaction)

    @discord.ui.button(label='Leave', style=discord.ButtonStyle.secondary, custom_id='to:quitter')
    async def quitter(self, interaction, bouton):
        await self.bot.tournois.quitter(interaction)


class ChoixMatch(discord.ui.Select):
    def __init__(self, k, options=None):
        super().__init__(placeholder='Moderators: pick the winner of a match', custom_id=f'to:match:{k}',
                         options=options or [discord.SelectOption(label='…', value='-')], min_values=1, max_values=1)

    async def callback(self, interaction):
        await interaction.client.tournois.resultat(interaction, self.values[0])


class VueTableau(VueBase):
    def __init__(self, bot, options=None):
        super().__init__(timeout=None)
        self.bot = bot
        if options is None:  # enregistrement au démarrage
            self.add_item(ChoixMatch(0))
            self.add_item(ChoixMatch(1))
        else:
            for k in range(0, len(options), 25):
                self.add_item(ChoixMatch(k // 25, options[k:k + 25]))


class ModalEquipe(ModalBase):
    def __init__(self, module, t):
        super().__init__(title=f"Register for {t['nom']}"[:45], timeout=900)
        self.module = module
        self.nom = discord.ui.TextInput(max_length=32, placeholder='e.g. Storm Chasers')
        self.mates = discord.ui.UserSelect(min_values=t['format'] - 1, max_values=t['format'] - 1, placeholder='Pick your teammates')
        self.add_item(discord.ui.Label(text='Team name', component=self.nom))
        self.add_item(discord.ui.Label(text=f"Teammates ({t['format'] - 1})", description='You are the captain', component=self.mates))

    async def on_submit(self, interaction):
        await self.module.ajouter(interaction, self.nom.value.strip(), list(self.mates.values))


class Tournois:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock

    @property
    def t(self):
        return self.stock.d.get('tournoi')

    def actif(self):
        return self.t if self.t and self.t['statut'] in ('inscriptions', 'en cours') else None

    def equipe_de(self, uid):
        t = self.t
        return next((k for k, e in enumerate(t['equipes']) if uid in e['joueurs']), None) if t else None

    def nom_equipe(self, k):
        return echapper(self.t['equipes'][k]['nom']) if k is not None else '—'

    # ---------- Cartes ----------
    def embed_inscriptions(self, guild):
        t = self.t
        couleur = {'inscriptions': self.config['couleur'], 'en cours': 0xFFD166, 'fini': 0x3DDC84, 'annule': 0x747F8D}[t['statut']]
        lignes = [f"{emoji(guild, 'equipe')} **{FORMATS[t['format']]}** · {nombre(len(t['equipes']))}/{t['taille']} "
                  f"{'players' if t['format'] == 1 else 'teams'}"]
        if t.get('debut'):
            lignes.append(f"{emoji(guild, 'sablier')} Starts: **{echapper(t['debut'])}**")
        if t.get('prix'):
            lignes.append(f"{emoji(guild, 'cadeau')} Prize: **{echapper(t['prix'])}**")
        statut = {'inscriptions': f"{emoji(guild, 'fleche')} Registrations are open!",
                  'en cours': f"{emoji(guild, 'eclair')} Registrations closed · the bracket is below",
                  'fini': f"{emoji(guild, 'champion')} Finished · winner: **{self.nom_equipe(t.get('champion'))}**",
                  'annule': f"{emoji(guild, 'refusee')} Cancelled"}
        lignes.append(statut[t['statut']])
        embed = discord.Embed(title=f"{emoji(guild, 'trophee')} {echapper(t['nom'])}", description='\n'.join(lignes), color=couleur)
        if t['equipes']:
            liste = [f"`{k + 1}.` **{echapper(e['nom'])}**" + ('' if t['format'] == 1 else ' · ' + ' '.join(f'<@{u}>' for u in e['joueurs']))
                     for k, e in enumerate(t['equipes'])]
            texte = '\n'.join(liste)
            embed.add_field(name='Registered', value=texte if len(texte) <= 1024 else texte[:1000] + '\n…', inline=False)
        return embed

    def embed_tableau(self, guild):
        t = self.t
        embed = discord.Embed(title=f"{emoji(guild, 'trophee')} {echapper(t['nom'])} · Bracket", color=0xFFD166)
        for tour in t['tours']:
            lignes = []
            for k, m in enumerate(tour):
                if m['b'] is None:
                    lignes.append(f"`{k + 1}` **{self.nom_equipe(m['a'])}** · bye")
                    continue
                a, b = self.nom_equipe(m['a']), self.nom_equipe(m['b'])
                if m['g'] is None:
                    lignes.append(f"`{k + 1}` {a} vs {b} {emoji(guild, 'attente')}")
                else:
                    a, b = (f'**{a}**', f'~~{b}~~') if m['g'] == m['a'] else (f'~~{a}~~', f'**{b}**')
                    lignes.append(f"`{k + 1}` {a} vs {b}")
            embed.add_field(name=nom_tour(len(tour)), value='\n'.join(lignes)[:1024], inline=False)
        if t['statut'] == 'fini':
            embed.description = f"{emoji(guild, 'champion')} Champion: **{self.nom_equipe(t['champion'])}**"
        return embed

    def options(self):
        t = self.t
        if t['statut'] != 'en cours':
            return []
        r = len(t['tours']) - 1
        sortie = []
        for k, m in enumerate(t['tours'][r]):
            if m['g'] is None and m['b'] is not None:
                for cote, autre in (('a', 'b'), ('b', 'a')):
                    sortie.append(discord.SelectOption(label=f"{t['equipes'][m[cote]]['nom']} beats {t['equipes'][m[autre]]['nom']}"[:100],
                                                       value=f"{r}:{k}:{cote}", description=f"{nom_tour(len(t['tours'][r]))} · match {k + 1}"))
        return sortie

    def salon(self, guild):
        return guild.get_channel_or_thread(self.t['salon'])

    async def maj(self, guild):
        t = self.t
        salon = self.salon(guild)
        if salon is None:
            return
        try:
            vue = VueInscription(self.bot, guild, t) if t['statut'] == 'inscriptions' else None
            await salon.get_partial_message(t['message']).edit(embed=self.embed_inscriptions(guild), view=vue)
            if t.get('tableau'):
                options = self.options()
                await salon.get_partial_message(t['tableau']).edit(embed=self.embed_tableau(guild),
                                                                   view=VueTableau(self.bot, options) if options else None)
        except discord.HTTPException:
            log.exception('Tournoi : mise à jour impossible')

    # ---------- Commandes des modos ----------
    async def creer(self, i, nom, taille, format_, prix, debut):
        if self.actif():
            return await i.response.send_message(f"**{echapper(self.t['nom'])}** is still running: `/tournament cancel` it first.", ephemeral=True)
        guild = i.guild
        self.stock.d['tournoi'] = {'nom': nom, 'taille': taille, 'format': format_, 'prix': prix or '', 'debut': debut or '', 'salon': i.channel_id,
                                   'message': None, 'tableau': None, 'equipes': [], 'statut': 'inscriptions', 'tours': [], 'champion': None,
                                   'date': int(time.time())}
        await i.response.defer(ephemeral=True, thinking=True)
        message = await i.channel.send(embed=self.embed_inscriptions(guild), view=VueInscription(self.bot, guild, self.t))
        self.t['message'] = message.id
        self.stock.sauver()
        await i.followup.send(f"{emoji(guild, 'acceptee')} Tournament created: {message.jump_url}", ephemeral=True)

    async def lancer(self, i):
        t = self.actif()
        if t is None or t['statut'] != 'inscriptions':
            return await i.response.send_message('No tournament waiting to start.', ephemeral=True)
        if len(t['equipes']) < 2:
            return await i.response.send_message('At least 2 registrations are needed.', ephemeral=True)
        guild = i.guild
        await i.response.defer(ephemeral=True, thinking=True)
        ordre = list(range(len(t['equipes'])))
        random.shuffle(ordre)
        places = 1
        while places < len(ordre):
            places *= 2
        moitie = places // 2
        haut, bas = ordre[:moitie], ordre[moitie:] + [None] * (places - len(ordre))
        t['tours'] = [[{'a': a, 'b': b, 'g': a if b is None else None} for a, b in zip(haut, bas)]]
        t['statut'] = 'en cours'
        self.stock.sauver()
        salon = self.salon(guild)
        tableau = await salon.send(embed=self.embed_tableau(guild), view=VueTableau(self.bot, self.options()))
        t['tableau'] = tableau.id
        self.stock.sauver()
        await self.annoncer_tour(guild, t['tours'][0])
        await self.avancer(guild)
        await self.maj(guild)
        await i.followup.send(f"{emoji(guild, 'acceptee')} Bracket posted: {tableau.jump_url}", ephemeral=True)

    async def annuler(self, i):
        t = self.actif()
        if t is None:
            return await i.response.send_message('No tournament running.', ephemeral=True)
        t['statut'] = 'annule'
        self.stock.sauver()
        await i.response.defer(ephemeral=True, thinking=True)
        await self.maj(i.guild)
        await i.followup.send(f"{emoji(i.guild, 'acceptee')} **{echapper(t['nom'])}** cancelled.", ephemeral=True)

    async def retirer(self, i, k):
        t = self.actif()
        if t is None or t['statut'] != 'inscriptions' or not 0 <= k < len(t['equipes']):
            return await i.response.send_message('Registration not found (or the tournament has started).', ephemeral=True)
        e = t['equipes'].pop(k)
        self.stock.sauver()
        await i.response.defer(ephemeral=True, thinking=True)
        await self.maj(i.guild)
        await i.followup.send(f"{emoji(i.guild, 'acceptee')} **{echapper(e['nom'])}** removed.", ephemeral=True)

    def choix_equipes(self):
        t = self.actif()
        return [(e['nom'][:100], k) for k, e in enumerate(t['equipes'])] if t and t['statut'] == 'inscriptions' else []

    # ---------- Inscriptions ----------
    async def inscrire(self, i):
        t = self.actif()
        if t is None or t['statut'] != 'inscriptions' or i.message.id != t['message']:
            return await i.response.send_message('Registrations are closed.', ephemeral=True)
        if self.equipe_de(i.user.id) is not None:
            return await i.response.send_message("You're already registered.", ephemeral=True)
        if len(t['equipes']) >= t['taille']:
            return await i.response.send_message('The tournament is full.', ephemeral=True)
        if t['format'] == 1:
            return await self.ajouter(i, i.user.display_name, [])
        await i.response.send_modal(ModalEquipe(self, t))

    async def ajouter(self, i, nom, mates):
        t = self.actif()
        guild = i.guild
        if t is None or t['statut'] != 'inscriptions':
            return await i.response.send_message('Registrations are closed.', ephemeral=True)
        ids = [i.user.id] + [m.id for m in mates]
        if any(getattr(m, 'bot', False) for m in mates) or len(set(ids)) != len(ids):
            return await i.response.send_message('Pick other teammates (no bots, not yourself).', ephemeral=True)
        deja = [u for u in ids if self.equipe_de(u) is not None]
        if deja:
            return await i.response.send_message(f"Already registered: {' '.join(f'<@{u}>' for u in deja)}", ephemeral=True)
        if any(e['nom'].lower() == nom.lower() for e in t['equipes']):
            return await i.response.send_message('This team name is taken.', ephemeral=True)
        if len(t['equipes']) >= t['taille']:
            return await i.response.send_message('The tournament is full.', ephemeral=True)
        t['equipes'].append({'nom': nom, 'capitaine': i.user.id, 'joueurs': ids})
        self.stock.sauver()
        await i.response.send_message(f"{emoji(guild, 'acceptee')} **{echapper(nom)}** is registered for **{echapper(t['nom'])}**. Good luck!",
                                      ephemeral=True)
        await self.maj(guild)

    async def quitter(self, i):
        t = self.actif()
        k = self.equipe_de(i.user.id)
        if t is None or t['statut'] != 'inscriptions' or k is None:
            return await i.response.send_message("You're not registered (or the tournament has started).", ephemeral=True)
        e = t['equipes'].pop(k)
        self.stock.sauver()
        await i.response.send_message(f"{emoji(i.guild, 'refusee')} **{echapper(e['nom'])}** left the tournament.", ephemeral=True)
        await self.maj(i.guild)

    # ---------- Résultats ----------
    async def resultat(self, i, valeur):
        t = self.actif()
        if not est_modo(i, self.config):
            return await i.response.send_message('Only moderators can report results.', ephemeral=True)
        try:
            r, k, cote = valeur.split(':')
            m = t['tours'][int(r)][int(k)]
        except (TypeError, ValueError, IndexError, AttributeError, KeyError):
            return await i.response.send_message('This match is over.', ephemeral=True)
        if int(r) != len(t['tours']) - 1 or m['g'] is not None:
            return await i.response.send_message('This match already has a winner.', ephemeral=True)
        m['g'] = m[cote]
        self.stock.sauver()
        await i.response.defer()
        await self.avancer(i.guild)
        await self.maj(i.guild)

    async def avancer(self, guild):
        """Tour terminé : le suivant (avec les mentions des joueurs), ou le champion."""
        t = self.t
        tour = t['tours'][-1]
        if any(m['g'] is None for m in tour):
            return
        gagnants = [m['g'] for m in tour]
        if len(gagnants) == 1:
            return await self.couronner(guild, gagnants[0])
        suivant = [{'a': gagnants[k], 'b': gagnants[k + 1], 'g': None} for k in range(0, len(gagnants), 2)]
        t['tours'].append(suivant)
        self.stock.sauver()
        await self.annoncer_tour(guild, suivant)

    async def annoncer_tour(self, guild, tour):
        """Les matchs du tour, avec la mention des joueurs."""
        t = self.t
        salon = self.salon(guild)
        lignes = [f"{emoji(guild, 'eclair')} **{nom_tour(len(tour))}** of **{echapper(t['nom'])}**"]
        for m in tour:
            if m['b'] is None:
                continue
            a, b = t['equipes'][m['a']], t['equipes'][m['b']]
            lignes.append(f"{emoji(guild, 'puce')} **{echapper(a['nom'])}** ({' '.join(f'<@{u}>' for u in a['joueurs'])}) vs "
                          f"**{echapper(b['nom'])}** ({' '.join(f'<@{u}>' for u in b['joueurs'])})")
        if salon:
            try:
                await salon.send('\n'.join(lignes)[:2000], allowed_mentions=discord.AllowedMentions(users=True))
            except discord.HTTPException:
                pass

    async def couronner(self, guild, k):
        t = self.t
        t['statut'] = 'fini'
        t['champion'] = k
        equipe = t['equipes'][k]
        for u in equipe['joueurs']:
            p = self.stock.d['profils'].setdefault(str(u), {})
            p['tournois'] = p.get('tournois', 0) + 1
        self.stock.sauver()
        salon = trouver_salon(guild, self.config['salons']['pantheon']) or self.salon(guild)
        if salon is None:
            return
        mentions = ' '.join(f'<@{u}>' for u in equipe['joueurs'])
        embed = discord.Embed(title=f"{emoji(guild, 'champion')} {echapper(t['nom'])} · Champion{'s' if len(equipe['joueurs']) > 1 else ''}",
                              description=f"**{echapper(equipe['nom'])}** wins the tournament!\n{mentions}"
                                          + (f"\n{emoji(guild, 'cadeau')} Prize: **{echapper(t['prix'])}**" if t.get('prix') else ''),
                              color=0xFFD166, timestamp=discord.utils.utcnow())
        embed.set_footer(text=f"{FORMATS[t['format']]} · {len(t['equipes'])} {'players' if t['format'] == 1 else 'teams'}")
        try:
            await salon.send(content=f"{emoji(guild, 'gg')} GG {mentions}", embed=embed, allowed_mentions=discord.AllowedMentions(users=True))
        except discord.HTTPException:
            log.exception('Tournoi : annonce du champion impossible')
