"""Giveaways : /giveaway start, bouton pour participer, tirage au sort à la fin, /giveaway end et /giveaway reroll."""
import logging
import random
import re
import time

import discord

from .classement import VueBase
from .outils import echapper, emoji, emoji_bouton, nombre, trouver_role

log = logging.getLogger('stormclutch')
UNITES = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400, 'w': 604800}
GARDE = 7 * 86400  # un giveaway fini reste en mémoire une semaine (pour /giveaway reroll)


def lire_duree(texte):
    """« 30m », « 2h », « 1d12h » → secondes (None si illisible)."""
    texte = (texte or '').lower().replace(' ', '')
    morceaux = re.findall(r'(\d+)([smhdw])', texte)
    if not morceaux or ''.join(n + u for n, u in morceaux) != texte:
        return None
    return sum(int(n) * UNITES[u] for n, u in morceaux)


class VueGiveaway(VueBase):
    def __init__(self, bot, guild=None, fini=False, participants=0):
        super().__init__(timeout=None)
        self.bot = bot
        self.entrer.emoji = emoji_bouton(guild, 'giveaway')
        self.entrer.label = f'Join · {nombre(participants)}' if participants else 'Join'
        if fini:
            self.entrer.disabled = True
            self.entrer.label = f'Ended · {nombre(participants)}'

    @discord.ui.button(label='Join', style=discord.ButtonStyle.success, custom_id='gw:entrer')
    async def entrer(self, interaction, bouton):
        await self.bot.giveaways.basculer(interaction)


class Giveaways:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock
        self.a_rafraichir = set()

    @property
    def d(self):
        return self.stock.d['giveaways']

    def embed(self, guild, g):
        fini = g['fini']
        lignes = [f"{emoji(guild, 'cadeau')} **{echapper(g['prix'])}**", '']
        if fini:
            if g['gagnants_ids']:
                lignes.append(f"{emoji(guild, 'gg')} Winner{'s' if len(g['gagnants_ids']) > 1 else ''}: " + ', '.join(f"<@{u}>" for u in g['gagnants_ids']))
            else:
                lignes.append(f"{emoji(guild, 'refusee')} No valid entries.")
            lignes.append(f"{emoji(guild, 'sablier')} Ended <t:{g['fin']}:R>")
        else:
            lignes.append(f"{emoji(guild, 'sablier')} Ends <t:{g['fin']}:R> (<t:{g['fin']}:f>)")
            lignes.append(f"{emoji(guild, 'fleche')} Click **Join** to enter (click again to leave)")
        lignes.append(f"{emoji(guild, 'equipe')} {g['gagnants']} winner{'s' if g['gagnants'] > 1 else ''} · {nombre(len(g['participants']))} "
                      f"entr{'ies' if len(g['participants']) != 1 else 'y'}")
        lignes.append(f"{emoji(guild, 'modo')} Hosted by <@{g['hote']}>")
        embed = discord.Embed(title=f"{emoji(guild, 'giveaway')} GIVEAWAY" + (' · ENDED' if fini else ''), description='\n'.join(lignes),
                              color=0x747F8D if fini else self.config['couleur'])
        embed.set_footer(text=self.config['nom'])
        return embed

    def vue(self, guild, g):
        return VueGiveaway(self.bot, guild, g['fini'], len(g['participants']))

    # ---------- Commandes ----------
    async def lancer(self, i, prix, duree_texte, gagnants, ping):
        duree = lire_duree(duree_texte)
        if duree is None or not 60 <= duree <= 30 * 86400:
            return await i.response.send_message('Duration: between **1m** and **30d**, like `30m`, `2h`, `1d` or `1d12h`.', ephemeral=True)
        guild = i.guild
        role = trouver_role(guild, self.config['pings']['giveaway']) if ping else None
        if ping and role is None:
            return await i.response.send_message(f"Role « {self.config['pings']['giveaway']} » not found.", ephemeral=True)
        g = {'salon': i.channel_id, 'message': None, 'prix': prix, 'fin': int(time.time()) + duree, 'gagnants': gagnants,
             'participants': [], 'hote': i.user.id, 'fini': False, 'gagnants_ids': []}
        await i.response.defer(ephemeral=True, thinking=True)
        try:
            message = await i.channel.send(content=role.mention if role else None, embed=self.embed(guild, g), view=self.vue(guild, g),
                                           allowed_mentions=discord.AllowedMentions(roles=[role]) if role else discord.AllowedMentions.none())
        except discord.HTTPException as erreur:
            return await i.followup.send(f"{emoji(guild, 'attention')} I can't post here ({erreur.text or erreur.status}).", ephemeral=True)
        g['message'] = message.id
        self.d[str(message.id)] = g
        self.stock.sauver()
        await i.followup.send(f"{emoji(guild, 'giveaway')} Giveaway started: {message.jump_url}", ephemeral=True)

    async def basculer(self, i):
        g = self.d.get(str(i.message.id)) if i.message else None
        if g is None or g['fini']:
            return await i.response.send_message('This giveaway is over.', ephemeral=True)
        guild = i.guild
        if i.user.id in g['participants']:
            g['participants'].remove(i.user.id)
            texte = f"{emoji(guild, 'refusee')} You left the giveaway."
        else:
            g['participants'].append(i.user.id)
            texte = f"{emoji(guild, 'acceptee')} You're in! Good luck {emoji(guild, 'etincelles')}"
        self.stock.marquer()
        self.a_rafraichir.add(str(i.message.id))
        await i.response.send_message(texte, ephemeral=True)

    def choix(self, actifs):
        """Pour l'autocomplétion : (texte, id du message)."""
        liste = [(cle, g) for cle, g in self.d.items() if g['fini'] != actifs]
        liste.sort(key=lambda x: -x[1]['fin'])
        return [(f"{g['prix'][:80]} · {'ends' if actifs else 'ended'} {time.strftime('%d/%m %H:%M', time.gmtime(g['fin']))} UTC", cle)
                for cle, g in liste[:25]]

    async def terminer_commande(self, i, cle):
        g = self.d.get(cle)
        if g is None or g['fini']:
            return await i.response.send_message('Giveaway not found (or already ended).', ephemeral=True)
        await i.response.defer(ephemeral=True, thinking=True)
        await self.terminer(i.guild, cle)
        await i.followup.send(f"{emoji(i.guild, 'acceptee')} Giveaway ended.", ephemeral=True)

    async def relancer(self, i, cle, nombre_gagnants):
        g = self.d.get(cle)
        if g is None or not g['fini']:
            return await i.response.send_message('Pick a giveaway that has ended.', ephemeral=True)
        guild = i.guild
        exclus = set(g['gagnants_ids'])
        nouveaux = self.tirer(guild, [u for u in g['participants'] if u not in exclus], nombre_gagnants or 1)
        if not nouveaux:
            return await i.response.send_message('Nobody left to draw.', ephemeral=True)
        g['gagnants_ids'] += nouveaux
        self.compter(nouveaux)
        self.stock.sauver()
        await i.response.defer(ephemeral=True, thinking=True)
        await self.annoncer(guild, g, nouveaux, relance=True)
        await self.maj_message(guild, cle)
        await i.followup.send(f"{emoji(guild, 'acceptee')} New winner{'s' if len(nouveaux) > 1 else ''}: " + ', '.join(f'<@{u}>' for u in nouveaux),
                              ephemeral=True)

    # ---------- Tirage ----------
    def compter(self, gagnants):
        """Giveaways gagnés, pour /profile."""
        for u in gagnants:
            p = self.stock.d['profils'].setdefault(str(u), {})
            p['giveaways'] = p.get('giveaways', 0) + 1

    @staticmethod
    def tirer(guild, candidats, n):
        presents = [u for u in candidats if guild.get_member(u) is not None or not guild.chunked]
        return random.sample(presents, min(n, len(presents)))

    async def terminer(self, guild, cle):
        g = self.d[cle]
        g['fini'] = True
        g['gagnants_ids'] = self.tirer(guild, g['participants'], g['gagnants'])
        self.compter(g['gagnants_ids'])
        self.stock.sauver()
        await self.maj_message(guild, cle)
        await self.annoncer(guild, g, g['gagnants_ids'])

    async def annoncer(self, guild, g, gagnants, relance=False):
        salon = guild.get_channel_or_thread(g['salon'])
        if salon is None:
            return
        if gagnants:
            texte = (f"{emoji(guild, 'gg')} {'New winner' if relance else 'Congrats'} " + ', '.join(f'<@{u}>' for u in gagnants)
                     + f"! You won **{echapper(g['prix'])}** {emoji(guild, 'cadeau')}\nOpen a ticket or DM <@{g['hote']}> to claim it.")
        else:
            texte = f"{emoji(guild, 'refusee')} Nobody joined the giveaway for **{echapper(g['prix'])}**."
        try:
            await salon.send(texte, reference=salon.get_partial_message(g['message']).to_reference(fail_if_not_exists=False),
                             allowed_mentions=discord.AllowedMentions(users=[discord.Object(u) for u in gagnants]))
        except discord.HTTPException:
            log.exception('Giveaway : annonce impossible')

    async def maj_message(self, guild, cle):
        g = self.d[cle]
        salon = guild.get_channel_or_thread(g['salon'])
        if salon is None:
            return
        try:
            await salon.get_partial_message(g['message']).edit(embed=self.embed(guild, g), view=self.vue(guild, g))
        except discord.NotFound:
            if not g['fini']:
                self.d.pop(cle, None)  # message supprimé : giveaway annulé
                self.stock.sauver()
        except discord.HTTPException:
            pass

    async def tic(self, guild):
        """Toutes les 30 secondes : fin des giveaways, nombre de participants à jour, ménage."""
        maintenant = time.time()
        for cle, g in list(self.d.items()):
            if not g['fini'] and g['fin'] <= maintenant:
                self.a_rafraichir.discard(cle)
                await self.terminer(guild, cle)
            elif g['fini'] and g['fin'] + GARDE < maintenant:
                del self.d[cle]
                self.stock.marquer()
        for cle in list(self.a_rafraichir):
            self.a_rafraichir.discard(cle)
            if cle in self.d:
                await self.maj_message(guild, cle)
