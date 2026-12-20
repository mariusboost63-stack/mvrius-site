"""Bilan de la semaine (lundi 9 h UTC par défaut) : stats dans 📊・activity."""
import logging
from datetime import datetime, timedelta, timezone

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
            return  # premier démarrage : rien à résumer encore
        await self.lancer(guild, moment)

    async def lancer(self, guild, moment):
        debut = (moment - timedelta(days=7)).strftime('%Y-%m-%d')
        fin = moment.strftime('%Y-%m-%d')
        try:
            await self.bot.stats.bilan(guild, debut, fin)
        except Exception:  # noqa: BLE001 — la boucle continue
            log.exception('Bilan de la semaine')
