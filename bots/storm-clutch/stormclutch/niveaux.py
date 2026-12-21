"""Niveaux d'activité : de l'XP en écrivant (une fois par minute) et en vocal (à plusieurs), des rôles débloqués, /level et /levels."""
import logging
import random
import re
import time

import discord

from .outils import attente, echapper, emoji, nombre

log = logging.getLogger('stormclutch')


def palier(n):
    """XP pour passer du niveau n au niveau n + 1."""
    return 5 * n * n + 50 * n + 100


def niveau_de(xp):
    """(niveau, XP dans ce niveau, XP pour le suivant)."""
    n = 0
    while xp >= palier(n):
        xp -= palier(n)
        n += 1
    return n, xp, palier(n)


def barre(guild, fait, total, taille=10):
    """Barre de progression en émojis maison (segments pleins et vides)."""
    plein = round(taille * fait / total) if total else 0
    return emoji(guild, 'barre_pleine') * plein + emoji(guild, 'barre_vide') * (taille - plein)


def simple(nom):
    """« ⚡ Spark · Lvl 5 » → « Spark · Lvl 5 »."""
    return re.sub(r'^[^\w]+', '', nom).strip()


class Niveaux:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock

    @property
    def d(self):
        return self.stock.d['niveaux']

    @property
    def paliers(self):
        """[(niveau, nom du rôle, couleur)] du plus bas au plus haut."""
        return sorted((int(n), nom, int(str(c).lstrip('#'), 16) if isinstance(c, str) else c) for n, nom, c in self.config['niveaux']['roles'])

    def xp(self, membre_id):
        return self.d.get(str(membre_id), {}).get('xp', 0)

    def place(self, membre_id):
        liste = sorted(self.d.items(), key=lambda x: -x[1]['xp'])
        return next((k + 1 for k, (u, _) in enumerate(liste) if u == str(membre_id)), None)

    @staticmethod
    def role(guild, nom):
        """Rôle d'un palier : nom exact, ou même nom sans l'émoji du début (« Spark · Lvl 5 »)."""
        return discord.utils.get(guild.roles, name=nom) or next((r for r in guild.roles if simple(r.name) == simple(nom)), None)

    def role_pour(self, guild, niveau):
        """Le rôle du plus haut palier atteint (ou None)."""
        atteints = [nom for n, nom, _ in self.paliers if niveau >= n]
        return self.role(guild, atteints[-1]) if atteints else None

    # ---------- Gagner de l'XP ----------
    async def message(self, message):
        m = message.author
        if m.bot or message.guild is None or message.guild.id != self.bot.serveur_id or not isinstance(m, discord.Member):
            return
        x = self.d.setdefault(str(m.id), {'xp': 0, 'dernier': 0})
        maintenant = time.time()
        if maintenant - x['dernier'] < 60:
            return  # une fois par minute : pas d'XP pour le spam
        x['dernier'] = maintenant
        await self.ajouter(m, random.randint(15, 25), message.channel)

    async def vocal(self, guild):
        """Chaque minute : 5 XP par personne en vocal à plusieurs (pas sourde, pas dans le salon AFK)."""
        for salon in guild.voice_channels:
            if salon == guild.afk_channel:
                continue
            humains = [m for m in salon.members if not m.bot]
            if len(humains) < 2:
                continue
            for m in humains:
                if m.voice and not (m.voice.self_deaf or m.voice.deaf):
                    await self.ajouter(m, 5, salon)

    async def ajouter(self, membre, points, salon=None):
        x = self.d.setdefault(str(membre.id), {'xp': 0, 'dernier': 0})
        avant = niveau_de(x['xp'])[0]
        x['xp'] += points
        self.stock.marquer()
        apres = niveau_de(x['xp'])[0]
        if apres > avant:
            await self.monter(membre, apres, salon)

    async def monter(self, membre, niveau, salon):
        guild = membre.guild
        nouveau = self.role_pour(guild, niveau)
        gagne = None
        if nouveau and nouveau not in membre.roles:
            ids = {r.id for _, nom, _ in self.paliers if (r := self.role(guild, nom))}
            anciens = [r for r in membre.roles if r.id in ids and r != nouveau]
            try:
                await membre.add_roles(nouveau, reason=f'Level {niveau}')
                if anciens:
                    await membre.remove_roles(*anciens, reason=f'Level {niveau}')
                gagne = nouveau
            except discord.HTTPException:
                log.warning('Rôle de niveau impossible à donner (%s) : place le rôle du bot au-dessus.', nouveau.name)
        if salon is None or not self.config['niveaux'].get('annonce', True):
            return
        texte = f"{emoji(guild, 'fusee')} GG {membre.mention}, you reached **level {niveau}**!"
        if gagne:
            texte += f" You unlocked {gagne.mention} {emoji(guild, 'etincelles')}"
        try:
            await salon.send(texte, allowed_mentions=discord.AllowedMentions(users=[membre]))
        except discord.HTTPException:
            pass

    # ---------- Commandes ----------
    def texte_niveau(self, guild, membre_id):
        n, fait, total = niveau_de(self.xp(membre_id))
        place = self.place(membre_id)
        return (f"**Level {n}** · {nombre(fait)} / {nombre(total)} XP" + (f" · #{place} on the server" if place else '')
                + f"\n{barre(guild, fait, total)}")

    async def commande(self, i, membre):
        guild = i.guild
        soi = membre.id == i.user.id
        if not self.xp(membre.id):
            sujet = "You don't" if soi else f"**{echapper(membre.display_name)}** doesn't"
            return await i.response.send_message(f"{emoji(guild, 'sablier')} {sujet} have any XP yet: chat or hang out in voice to level up.",
                                                 ephemeral=True)
        suivant = next(((n, nom) for n, nom, _ in self.paliers if niveau_de(self.xp(membre.id))[0] < n), None)
        texte = f"{emoji(guild, 'fusee')} **{echapper(membre.display_name)}** · {self.texte_niveau(guild, membre.id)}"
        if suivant:
            texte += f"\n{emoji(guild, 'puce')} Next role at level {suivant[0]}: **{simple(suivant[1])}**"
        await i.response.send_message(texte, ephemeral=True)

    async def classement(self, i):
        guild = i.guild
        liste = sorted(self.d.items(), key=lambda x: -x[1]['xp'])[:10]
        medailles = [emoji(guild, 'or'), emoji(guild, 'argent'), emoji(guild, 'bronze')]
        lignes = []
        for k, (u, x) in enumerate(liste):
            m = guild.get_member(int(u))
            nom = f'**{echapper(m.display_name)}**' if m else f'<@{u}>'
            lignes.append(f"{medailles[k] if k < 3 else f'`#{k + 1}`'} {nom} · level {niveau_de(x['xp'])[0]} · {nombre(x['xp'])} XP")
        embed = discord.Embed(title=f"{emoji(guild, 'fusee')} Most active members", color=self.config['couleur'],
                              description='\n'.join(lignes) or 'Nobody has XP yet.')
        roles = ' · '.join(f"Lvl {n}: {r.mention if (r := self.role(guild, nom)) else nom}" for n, nom, _ in self.paliers)
        embed.add_field(name='Level roles', value=roles, inline=False)
        await i.response.send_message(embed=embed, ephemeral=True)

    # ---------- /setup ----------
    async def installer(self, guild):
        """Crée les rôles de niveau qui manquent. Renvoie une ligne pour /setup (et l'écrit dans la console)."""
        crees, manquants, raison, console = [], [], '', ''
        for n, nom, couleur in self.paliers:
            if self.role(guild, nom) is not None:
                continue
            try:
                try:
                    await guild.create_role(name=nom, colour=discord.Colour(couleur), reason=f'Level {n} role')
                except discord.HTTPException as erreur:
                    if erreur.code != 50035 or simple(nom) == nom:
                        raise
                    nom = simple(nom)  # nom refusé (émoji ?) : sans l'émoji du début
                    await guild.create_role(name=nom, colour=discord.Colour(couleur), reason=f'Level {n} role')
                crees.append(nom)
            except discord.RateLimited as limite:
                raison = f"Discord says wait {attente(limite.retry_after)}"
                console = f"Discord demande d'attendre {attente(limite.retry_after)}"
                manquants.append(nom)
            except discord.HTTPException as erreur:
                raison = {50013: "the bot needs the **Manage Roles** permission", 30005: "the server has 250 roles (maximum)"}.get(
                    erreur.code, f"Discord error {erreur.status} {erreur.code}: {erreur.text[:150]}")
                console = {50013: "il manque au bot la permission « Gérer les rôles »", 30005: 'le serveur a déjà 250 rôles'}.get(
                    erreur.code, f"erreur Discord {erreur.status} {erreur.code} : {erreur.text[:150]}")
                manquants.append(nom)
        if crees:
            log.info('Rôles de niveau créés : %s', ', '.join(crees))
        if manquants:
            log.warning('Rôles de niveau NON créés (%s) : %s', console, ', '.join(manquants))
            return f"{emoji(guild, 'attention')} Level roles not created ({raison}): {', '.join(simple(n) for n in manquants)}"
        if not crees:
            log.info('Rôles de niveau : les %d sont déjà sur le serveur.', len(self.paliers))
        return f"{emoji(guild, 'accepter')} Level roles: " + (f"created {', '.join(simple(n) for n in crees)}" if crees else 'already there')
