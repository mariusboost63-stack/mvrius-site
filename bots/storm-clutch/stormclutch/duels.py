"""Duels 1v1 : /duel @joueur, l'adversaire accepte, les deux disent qui a gagné (un modo tranche s'ils ne sont pas d'accord), classement Elo."""
import logging
import time

import discord

from .classement import VueBase
from .outils import echapper, emoji, emoji_bouton, est_modo, nombre

log = logging.getLogger('stormclutch')
ELO, K = 1000, 32
ATTENTE_DEFI = 15 * 60  # un défi pas accepté expire au bout de 15 min
DUREE_MAX = 3 * 3600  # un duel sans résultat est annulé au bout de 3 h


class VueDuel(VueBase):
    """Boutons du duel. Sans état : tous les boutons (pour qu'ils marchent après un redémarrage)."""

    def __init__(self, bot, guild=None, x=None):
        super().__init__(timeout=None)
        self.bot = bot
        statut = x['statut'] if x else None
        noms = (x.get('nom_a', 'Player 1'), x.get('nom_b', 'Player 2')) if x else ('Player 1', 'Player 2')
        boutons = []
        if statut in (None, 'defi'):
            boutons += [('du:accepter', 'Accept', discord.ButtonStyle.success, 'accepter'), ('du:refuser', 'Decline', discord.ButtonStyle.danger, 'refuser')]
        if statut in (None, 'en cours', 'conteste'):
            boutons += [('du:a', f'{noms[0][:30]} won', discord.ButtonStyle.primary, 'couronne'),
                        ('du:b', f'{noms[1][:30]} won', discord.ButtonStyle.primary, 'couronne')]
        if statut is not None:
            boutons.append(('du:annuler', 'Cancel', discord.ButtonStyle.secondary, None))
        for cid, label, style, cle in boutons:
            bouton = discord.ui.Button(label=label, style=style, custom_id=cid, emoji=emoji_bouton(guild, cle) if cle else None)
            bouton.callback = self.rappel(cid.split(':')[1])
            self.add_item(bouton)

    def rappel(self, action):
        async def callback(interaction):
            await self.bot.duels.clic(interaction, action)
        return callback


def attendu(ra, rb):
    return 1 / (1 + 10 ** ((rb - ra) / 400))


class Duels:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock

    @property
    def d(self):
        return self.stock.d['duels']

    def joueur(self, uid):
        return self.d['joueurs'].get(str(uid), {'elo': ELO, 'v': 0, 'd': 0})

    def texte_joueur(self, uid):
        j = self.joueur(uid)
        return f"{nombre(j['elo'])} Elo · {j['v']}W {j['d']}L"

    def embed(self, guild, x, fin=None):
        a, b = x['a'], x['b']
        titres = {'defi': 'Duel challenge', 'en cours': 'Duel in progress', 'conteste': 'Duel · results disagree', 'fini': 'Duel · result',
                  'refuse': 'Duel declined', 'annule': 'Duel cancelled', 'expire': 'Duel expired'}
        couleurs = {'fini': 0xFFD166, 'conteste': 0xF04747, 'refuse': 0x747F8D, 'annule': 0x747F8D, 'expire': 0x747F8D}
        lignes = [f"<@{a}> ({self.texte_joueur(a)})\n**vs**\n<@{b}> ({self.texte_joueur(b)})"]
        if x.get('note'):
            lignes.append(f"{emoji(guild, 'puce')} {echapper(x['note'])}")
        explications = {
            'defi': f"{emoji(guild, 'fleche')} <@{b}>, accept or decline the challenge.",
            'en cours': f"{emoji(guild, 'eclair')} Play your 1v1, then **both of you** click the winner.",
            'conteste': f"{emoji(guild, 'alerte')} You picked different winners: a moderator will decide.",
        }
        if x['statut'] in explications:
            lignes.append(explications[x['statut']])
        if fin:
            lignes.append(fin)
        embed = discord.Embed(title=f"{emoji(guild, 'eclair')} {titres[x['statut']]}", description='\n\n'.join(lignes),
                              color=couleurs.get(x['statut'], self.config['couleur']))
        embed.set_footer(text='1v1 · Elo ranking: /duels')
        return embed

    async def defier(self, i, adversaire, note):
        guild = i.guild
        if adversaire.bot or adversaire.id == i.user.id:
            return await i.response.send_message('Pick another player.', ephemeral=True)
        paire = {i.user.id, adversaire.id}
        if any({x['a'], x['b']} == paire for x in self.d['actifs'].values()):
            return await i.response.send_message('You already have a duel going on with this player.', ephemeral=True)
        x = {'salon': i.channel_id, 'message': None, 'a': i.user.id, 'b': adversaire.id, 'nom_a': i.user.display_name,
             'nom_b': adversaire.display_name, 'note': note or '', 'statut': 'defi', 'votes': {}, 'debut': int(time.time())}
        await i.response.defer(ephemeral=True, thinking=True)
        try:
            message = await i.channel.send(content=f"{emoji(guild, 'eclair')} {adversaire.mention}", embed=self.embed(guild, x),
                                           view=VueDuel(self.bot, guild, x), allowed_mentions=discord.AllowedMentions(users=[adversaire]))
        except discord.HTTPException as erreur:
            return await i.followup.send(f"{emoji(guild, 'attention')} I can't post here ({erreur.text or erreur.status}).", ephemeral=True)
        x['message'] = message.id
        self.d['actifs'][str(message.id)] = x
        self.stock.sauver()
        await i.followup.send(f"{emoji(guild, 'acceptee')} Challenge sent to {adversaire.mention}.", ephemeral=True)

    async def clic(self, i, action):
        guild = i.guild
        cle = str(i.message.id)
        x = self.d['actifs'].get(cle)
        if x is None:
            return await i.response.send_message('This duel is over.', ephemeral=True)
        joueurs = (x['a'], x['b'])
        modo = est_modo(i, self.config)
        if action in ('accepter', 'refuser'):
            if i.user.id != x['b']:
                return await i.response.send_message(f"Only <@{x['b']}> can answer this challenge.", ephemeral=True)
            if action == 'refuser':
                return await self.clore(i, cle, 'refuse')
            x['statut'] = 'en cours'
            x['debut'] = int(time.time())
            self.stock.sauver()
            return await i.response.edit_message(content=None, embed=self.embed(guild, x), view=VueDuel(self.bot, guild, x))
        if action == 'annuler':
            if i.user.id not in joueurs and not modo:
                return await i.response.send_message('Only the two players can cancel.', ephemeral=True)
            return await self.clore(i, cle, 'annule')
        if x['statut'] == 'defi':
            return await i.response.send_message('The challenge has not been accepted yet.', ephemeral=True)
        gagnant = x['a'] if action == 'a' else x['b']
        if i.user.id not in joueurs:
            if not modo:
                return await i.response.send_message('Only the two players (or a moderator) can report the result.', ephemeral=True)
            return await self.finir(i, cle, gagnant, par_modo=True)
        x['votes'][str(i.user.id)] = gagnant
        autre = str(x['b'] if i.user.id == x['a'] else x['a'])
        if autre not in x['votes']:
            self.stock.sauver()
            await i.response.edit_message(embed=self.embed(guild, x, f"{emoji(guild, 'attente')} <@{i.user.id}> voted. Waiting for <@{autre}>."),
                                          view=VueDuel(self.bot, guild, x))
            return
        if x['votes'][autre] == gagnant:
            return await self.finir(i, cle, gagnant)
        x['statut'] = 'conteste'
        self.stock.sauver()
        await i.response.edit_message(embed=self.embed(guild, x), view=VueDuel(self.bot, guild, x))

    async def finir(self, i, cle, gagnant, par_modo=False):
        guild = i.guild
        x = self.d['actifs'].pop(cle)
        perdant = x['b'] if gagnant == x['a'] else x['a']
        g, p = self.joueur(gagnant), self.joueur(perdant)
        ecart = round(K * (1 - attendu(g['elo'], p['elo'])))
        ecart = max(ecart, 1)
        self.d['joueurs'][str(gagnant)] = {'elo': g['elo'] + ecart, 'v': g['v'] + 1, 'd': g['d']}
        self.d['joueurs'][str(perdant)] = {'elo': max(0, p['elo'] - ecart), 'v': p['v'], 'd': p['d'] + 1}
        x['statut'] = 'fini'
        self.stock.sauver()
        fin = (f"{emoji(guild, 'couronne')} **<@{gagnant}> wins!** +{ecart} Elo · <@{perdant}> −{ecart} Elo"
               + (f"\n-# Decided by <@{i.user.id}>" if par_modo else ''))
        await i.response.edit_message(content=None, embed=self.embed(guild, x, fin), view=None)

    async def clore(self, i, cle, statut):
        x = self.d['actifs'].pop(cle)
        x['statut'] = statut
        self.stock.sauver()
        await i.response.edit_message(content=None, embed=self.embed(i.guild, x), view=None)

    async def classement(self, i):
        guild = i.guild
        liste = sorted(((u, j) for u, j in self.d['joueurs'].items() if j['v'] + j['d']), key=lambda x: -x[1]['elo'])[:10]
        medailles = [emoji(guild, 'or'), emoji(guild, 'argent'), emoji(guild, 'bronze')]
        lignes = [f"{medailles[k] if k < 3 else f'`#{k + 1}`'} <@{u}> · **{nombre(j['elo'])}** Elo · {j['v']}W {j['d']}L"
                  for k, (u, j) in enumerate(liste)]
        embed = discord.Embed(title=f"{emoji(guild, 'eclair')} Duel ranking", color=self.config['couleur'],
                              description='\n'.join(lignes) or 'No duel played yet: challenge someone with `/duel`.')
        await i.response.send_message(embed=embed, ephemeral=True)

    async def tic(self, guild):
        maintenant = time.time()
        for cle, x in list(self.d['actifs'].items()):
            limite = ATTENTE_DEFI if x['statut'] == 'defi' else DUREE_MAX
            if x['statut'] != 'conteste' and maintenant - x['debut'] > limite:
                self.d['actifs'].pop(cle)
                x['statut'] = 'expire'
                self.stock.sauver()
                salon = guild.get_channel_or_thread(x['salon'])
                if salon:
                    try:
                        await salon.get_partial_message(x['message']).edit(content=None, embed=self.embed(guild, x), view=None)
                    except discord.HTTPException:
                        pass
