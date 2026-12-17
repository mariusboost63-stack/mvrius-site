"""Bilan de la semaine (lundi 9 h UTC par défaut) : stats dans 📊・activity, clip de la semaine et récap du leaderboard dans le hall of fame."""
import logging
from datetime import datetime, timedelta, timezone

import discord

from .outils import emoji, emoji_bouton, salons_langue, trouver_salon

log = logging.getLogger('stormclutch')


class Hebdo:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock

    def dernier_moment(self, maintenant=None):
        """Le dernier lundi 9 h (ou le jour et l'heure de config « bilan ») passé."""
        maintenant = maintenant or datetime.now(timezone.utc)
        b = self.config['bilan']
        moment = (maintenant - timedelta(days=(maintenant.weekday() - int(b['jour'])) % 7)).replace(
            hour=int(b['heure']), minute=0, second=0, microsecond=0)
        if moment > maintenant:
            moment -= timedelta(days=7)
        return moment

    async def verifier(self, guild):
        moment = self.dernier_moment()
        cle = moment.strftime('%Y-%m-%d')
        stats = self.stock.d['stats']
        if stats['bilan'] == cle:
            return
        premier = stats['bilan'] is None
        stats['bilan'] = cle
        self.stock.sauver()
        if premier:
            # Premier démarrage : rien à résumer encore, on prend juste la photo du leaderboard
            self.stock.d['semaine'] = self.bot.classement.instantane()
            self.stock.sauver()
            return
        await self.lancer(guild, moment)

    async def lancer(self, guild, moment):
        debut = (moment - timedelta(days=7)).strftime('%Y-%m-%d')
        fin = moment.strftime('%Y-%m-%d')
        for etape in (lambda: self.bot.stats.bilan(guild, debut, fin), lambda: self.clip(guild, moment), lambda: self.bot.classement.recap(guild)):
            try:
                await etape()
            except Exception:  # noqa: BLE001 — une étape ratée n'empêche pas les autres
                log.exception('Bilan de la semaine')

    async def clip(self, guild, moment):
        """Le message des salons clips avec le plus de réactions sur les 7 derniers jours."""
        depuis = moment - timedelta(days=7)
        meilleur = None
        for salon in salons_langue(guild, 'clips', self.config).values():
            messages = []
            if isinstance(salon, discord.TextChannel):
                try:
                    messages = [m async for m in salon.history(after=depuis, before=moment, limit=1000)]
                except discord.HTTPException:
                    continue
            elif isinstance(salon, discord.ForumChannel):
                for fil in salon.threads:
                    if fil.created_at and depuis <= fil.created_at < moment:
                        try:
                            messages.append(await fil.fetch_message(fil.id))
                        except discord.HTTPException:
                            pass
            for m in messages:
                if m.author.bot:
                    continue
                n = sum(r.count for r in m.reactions)
                if n and (meilleur is None or n > meilleur[0]):
                    meilleur = (n, m)
        salon = trouver_salon(guild, self.config['salons']['pantheon'])
        if meilleur is None or salon is None:
            return
        n, m = meilleur
        embed = discord.Embed(title=f"{emoji(guild, 'clip')} Clip of the week", color=0xFFD166,
                              description=f"By {m.author.mention} in {m.channel.mention} · **{n}** reaction{'s' if n > 1 else ''}\n"
                                          f"{emoji(guild, 'fleche')} [Watch the clip]({m.jump_url})")
        embed.set_thumbnail(url=m.author.display_avatar.url)
        vue = discord.ui.View()
        vue.add_item(discord.ui.Button(label='Watch the clip', url=m.jump_url, emoji=emoji_bouton(guild, 'clip')))
        await salon.send(content=f"{emoji(guild, 'gg')} GG {m.author.mention}!", embed=embed, view=vue,
                         allowed_mentions=discord.AllowedMentions(users=[m.author]))

