"""Bot du serveur Storm Clutch : leaderboard, vocaux temporaires, annonces, stats, forums, giveaways, mates, bienvenue,
candidatures modo et vidéos YouTube.

Lancement : python bot.py (après pip install -r requirements.txt et le token dans .env). Voir README.md.
"""
import asyncio
import logging
import time

import discord
from discord import app_commands

from stormclutch.annonces import Annonces
from stormclutch.bienvenue import Bienvenue
from stormclutch.boosts import Boosts
from stormclutch.candidatures import BoutonCandidature, Candidatures, VuePostuler
from stormclutch.classement import BoutonAvis, Classement, VueClassement, signaler
from stormclutch.commandes import creer_commandes
from stormclutch.config import charger
from stormclutch.forums import Forums
from stormclutch.fortnite import Fortnite
from stormclutch.giveaways import Giveaways, VueGiveaway
from stormclutch.hebdo import Hebdo
from stormclutch.lfg import Lfg, VueLfg
from stormclutch.outils import trouver_salon
from stormclutch.reglement import BoutonLangue as BoutonLangueRegle, Reglement
from stormclutch.duels import Duels, VueDuel
from stormclutch.epingles import Epingles
from stormclutch import bio, emojis
from stormclutch.niveaux import Niveaux
from stormclutch.profil import VueMapcode, publier_mapcode
from stormclutch.signalements import Signalements, VueSignalement
from stormclutch.tournois import Tournois, VueInscription, VueTableau
from stormclutch.traductions import BoutonLangue, VueTraductions
from stormclutch.stats import Stats
from stormclutch.stockage import Stockage
from stormclutch.vocaux import Vocaux, VuePanneauVocal
from stormclutch.youtube import Youtube

log = logging.getLogger('stormclutch')
VERSION = '3.9'  # 3.9 : plus d'émojis standard dans les messages : drapeaux, crayon, étiquette, lien et barre de niveau maison (émojis de l'application), bio et /help revus ; 3.8 : /setup retire des salons clips et média les vieux messages épinglés et descriptions qui parlent du clip de la semaine ou du hall of fame ; 3.7 : bio du bot mise en forme avec les émojis du serveur, écrite par le bot ; 3.6 : Elite et Champion I, II, III (23 rangs), hall of fame retiré, corrections de l'arabe ; 3.5 : un seul Elite et un seul Champion (19 rangs) ; 3.4 : tous les rangs de Fortnite (Bronze I → Diamond III, Elite, Champion, Unreal) avec leurs vraies icônes, émojis du bot dans l'application (aucune place sur le serveur) ; 3.3 : fiches de soumission dans le salon staff, pseudo Fortnite dans le formulaire, capture plus en double, formulaire sans capture géré ; 3.2 : Translate en 4 boutons drapeau, langue de la personne détectée ; 3.1 : émoji maison sc_translate sur les boutons Translate ; 3.0 : bouton Translate sur les messages publics, guide fusionné dans #submit-rank, NBZ dans le panneau map code, messages épinglés en 4 langues, compteur 🎮 In game (API Fortnite), contrôle de la visibilité des langues ; 2.9 : émoji maison sc_copy sur le bouton Copy ; 2.8 : consignes de Noblaze (panneau Statistiques), code de la map par défaut, panneau map code dans /setup ; 2.7 : panneau du code de la map, remerciement des boosts ; 2.6 : démarrage plus robuste, raison affichée si les rôles de niveau ne sont pas créés ; 2.5 : rôles de niveau créés au démarrage, salons cherche-mate réservés à /lfg ; 2.4 : émojis des rangs ajoutés au serveur ; 2.3 : niveaux, /profile, /mapcode, /report, duels, tournois ; 2.2 : /rules, /help, liens de bienvenue ; 2.1 : limite de création de salons gérée ; 2.0 : annonces, stats, forums, giveaways, mates, bienvenue, candidatures, YouTube, /setup


class Arbre(app_commands.CommandTree):
    async def on_error(self, interaction, erreur):
        await signaler(interaction, getattr(erreur, 'original', erreur))


class StormClutch(discord.Client):
    def __init__(self, config, membres=True):
        intents = discord.Intents.none()
        intents.guilds = True
        intents.voice_states = True
        intents.emojis_and_stickers = True
        intents.guild_messages = True  # compter les messages (sans lire leur texte)
        intents.members = membres  # intent privilégié : bienvenue et arrivées (à activer dans le Developer Portal)
        super().__init__(intents=intents, allowed_mentions=discord.AllowedMentions.none(), max_ratelimit_timeout=30.0,
                         activity=discord.Game(name=config['nom']))
        self.config = config
        self.stock = Stockage(config['dossier'])
        self.tree = Arbre(self)
        self.classement = Classement(self)
        self.vocaux = Vocaux(self)
        self.annonces = Annonces(self)
        self.stats = Stats(self)
        self.forums = Forums(self)
        self.giveaways = Giveaways(self)
        self.lfg = Lfg(self)
        self.bienvenue = Bienvenue(self)
        self.boosts = Boosts(self)
        self.epingles = Epingles(self)
        self.fortnite = Fortnite(self)
        self.candidatures = Candidatures(self)
        self.youtube = Youtube(self)
        self.hebdo = Hebdo(self)
        self.reglement = Reglement(self)
        self.niveaux = Niveaux(self)
        self.duels = Duels(self)
        self.signalements = Signalements(self)
        self.tournois = Tournois(self)
        self.ids_commandes = {}  # nom → id, pour les commandes cliquables de /help
        self.serveur_id = None
        self.commandes_envoyees = False
        self.boucle_lancee = False
        self.rythme = {'court': 30, 'moyen': 60, 'long': 600}  # secondes entre deux passages de la boucle

    async def setup_hook(self):
        # Boutons et menus des anciens messages : ils marchent encore après un redémarrage
        self.add_view(VueClassement(self))
        self.add_view(VuePanneauVocal(self))
        self.add_view(VueGiveaway(self))
        self.add_view(VueLfg(self))
        self.add_view(VuePostuler(self))
        for vue in self.forums.vues() + self.reglement.vues():
            self.add_view(vue)
        for vue in (VueDuel(self), VueSignalement(self), VueInscription(self), VueTableau(self), VueMapcode(),
                    VueTraductions()):
            self.add_view(vue)
        self.add_dynamic_items(BoutonAvis, BoutonCandidature, BoutonLangue, BoutonLangueRegle)
        creer_commandes(self)

    def choisir_serveur(self):
        if self.config['guild_id']:
            return self.get_guild(int(self.config['guild_id']))
        if len(self.guilds) == 1:
            return self.guilds[0]
        # Plusieurs serveurs : celui qui a le salon des soumissions
        return next((g for g in self.guilds if trouver_salon(g, self.config['salons']['soumissions'])), None)

    @property
    def serveur(self):
        return self.get_guild(self.serveur_id) if self.serveur_id else None

    async def on_ready(self):
        guild = self.choisir_serveur()
        if guild is None:
            log.error("Serveur introuvable : invite le bot sur le serveur, ou indique GUILD_ID dans .env.")
            return
        self.serveur_id = guild.id
        if not self.commandes_envoyees:
            self.tree.copy_global_to(guild=guild)
            try:
                envoyees = await self.tree.sync(guild=guild)
                self.commandes_envoyees = True
                self.ids_commandes = {c.name: c.id for c in envoyees}
                log.info('Commandes slash à jour : %s', ' '.join('/' + c.name for c in envoyees))
            except discord.HTTPException as erreur:
                log.error('Discord refuse les commandes slash (%s %s) : %s', erreur.status, erreur.code, erreur.text)
        asyncio.create_task(self.roles_niveaux(guild))
        asyncio.create_task(self.emojis_rangs(guild))
        for nom, etape in (('vocaux', self.vocaux.demarrer), ('stats', self.stats.demarrer)):
            try:
                resultat = etape(guild)
                if asyncio.iscoroutine(resultat):
                    await resultat
            except Exception:  # une étape qui échoue ne bloque pas le reste du démarrage
                log.exception('Démarrage (%s) : erreur', nom)
        if not self.boucle_lancee:
            self.boucle_lancee = True
            asyncio.create_task(self.boucle())
        log.info('Storm Clutch %s connecté en tant que %s sur « %s » (%d salon(s) « ➕ »).', VERSION, self.user, guild.name,
                 len(self.vocaux.createurs(guild)))
        if not self.intents.members:
            log.warning("Server Members Intent désactivé : pas de carte de bienvenue ni de stats d'arrivées.")

    async def roles_niveaux(self, guild):
        """Crée les rôles de niveau qui manquent (aussi fait par /setup)."""
        try:
            await self.niveaux.installer(guild)
        except Exception:
            log.exception('Rôles de niveau : erreur')

    async def emojis_rangs(self, guild):
        """Charge les émojis du bot (vraies icônes de rang, copier, loupe, traduire) comme émojis de l'application, en ajoute
        ceux qui manquent, retire du serveur les anciens émojis de rang, puis met à jour les messages déjà postés."""
        try:
            ajoutes = await emojis.installer(self)
            retires = await emojis.nettoyer(guild, self.user)
            await bio.maj(self, guild)  # bio du profil, avec les émojis du serveur
            if not ajoutes and not retires:
                return
            if self.stock.d['messages'].get('classement'):
                await self.classement.maj_classement(guild)
            if self.stock.d['messages'].get('mapcode'):
                await publier_mapcode(self, guild, None)
            # Messages avec un menu des rangs ou un bouton Translate
            await self.classement.rafraichir(guild)
            await self.reglement.rafraichir(guild)
            if self.stock.d['messages'].get('candidatures'):
                await self.candidatures.installer(guild)
        except Exception:
            log.exception("Émojis du bot : erreur")

    # ---------- Boucle : giveaways, mates, compteurs, YouTube, bilan de la semaine ----------
    async def boucle(self):
        await self.youtube.demarrer()
        derniers = {'moyen': float('-inf'), 'long': float('-inf')}
        while not self.is_closed():
            guild = self.serveur
            maintenant = time.monotonic()
            taches = [self.giveaways.tic, self.lfg.tic, self.duels.tic]
            if maintenant - derniers['long'] >= self.rythme['long']:
                derniers['long'] = maintenant
                self.stats.tic()
                taches += [self.stats.compteurs, self.youtube.tic, self.hebdo.verifier]
            if guild is not None:
                for tache in taches:
                    try:
                        await tache(guild)
                    except Exception:  # noqa: BLE001 — la boucle continue quoi qu'il arrive
                        log.exception('Boucle : %s', getattr(tache, '__qualname__', tache))
            if maintenant - derniers['moyen'] >= self.rythme['moyen']:
                derniers['moyen'] = maintenant
                if guild is not None:
                    try:
                        await self.niveaux.vocal(guild)
                    except Exception:  # noqa: BLE001
                        log.exception('Boucle : XP en vocal')
                if self.stock.sale:
                    self.stock.sauver()
            await asyncio.sleep(self.rythme['court'])

    async def close(self):
        for membre_id in list(self.stats.sessions):
            self.stats.crediter(membre_id)
        if self.stock.sale:
            self.stock.sauver()
        await self.youtube.fermer()
        await self.fortnite.fermer()
        await super().close()

    # ---------- Évènements ----------
    async def on_voice_state_update(self, membre, avant, apres):
        if membre.guild.id == self.serveur_id:
            self.stats.voix(membre, avant, apres)
            await self.vocaux.etat(membre, avant, apres)

    async def on_guild_channel_delete(self, salon):
        self.vocaux.salon_supprime(salon)

    async def on_message(self, message):
        if message.type == discord.MessageType.pins_add and self.user and message.author.id == self.user.id:
            # « Storm Clutch a épinglé un message » : inutile, le message est déjà dans les épinglés
            try:
                await message.delete()
            except discord.HTTPException:
                pass
            return
        await self.boosts.message(message)
        if await self.lfg.filtrer(message):
            return
        self.stats.message(message)
        await self.niveaux.message(message)

    async def on_member_update(self, avant, apres):
        await self.boosts.membre_maj(avant, apres)

    async def on_member_join(self, membre):
        if membre.guild.id == self.serveur_id:
            self.stats.arrivee(membre)
            await self.bienvenue.arrivee(membre)

    async def on_member_remove(self, membre):
        if membre.guild.id == self.serveur_id:
            self.stats.depart(membre)

    async def on_thread_create(self, fil):
        await self.forums.nouveau_fil(fil)

    async def on_raw_thread_delete(self, payload):
        self.forums.oublier(payload.thread_id)


async def lancer(config, membres):
    async with StormClutch(config, membres) as bot:
        await bot.start(config['token'])


def main():
    config = charger()
    if not config['token']:
        raise SystemExit("Il manque le token : copie .env.exemple en .env et colle le token du bot après DISCORD_TOKEN=.")
    discord.utils.setup_logging(root=True)
    try:
        asyncio.run(lancer(config, membres=True))
    except discord.PrivilegedIntentsRequired:
        log.warning("Server Members Intent désactivé dans le Developer Portal (Bot → Privileged Gateway Intents) : "
                    "le bot démarre sans la carte de bienvenue ni les stats d'arrivées.")
        asyncio.run(lancer(config, membres=False))
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
