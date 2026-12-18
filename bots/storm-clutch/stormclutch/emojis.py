"""Émojis livrés avec le bot (assets/emojis) : envoyés au démarrage comme émojis de l'application.

Les émojis de l'application ne prennent aucune place sur le serveur : le bot peut les mettre dans ses messages,
ses menus et ses boutons, partout. Un émoji du serveur qui porte le même nom reste prioritaire.
"""
import logging
from pathlib import Path

import discord

from .outils import EMOJIS_APP, attente

log = logging.getLogger('stormclutch')
DOSSIER = Path(__file__).resolve().parent.parent / 'assets' / 'emojis'
# Anciens émojis de rang que le bot ajoutait au serveur (avant les vraies icônes) : retirés pour libérer leurs places.
ANCIENS = ('sc_rank_bronze', 'sc_rank_silver', 'sc_rank_gold', 'sc_rank_platinum', 'sc_rank_diamond')
# Émojis de l'application de la 3.4 (Elite et Champion avec des divisions) : retirés de l'application.
OBSOLETES = tuple(f'sc_rank_{r}_{n}' for r in ('elite', 'champion') for n in (1, 2, 3))


def fichiers():
    """Images des émojis livrés avec le bot (sans les anciens fichiers de rang restés après une mise à jour)."""
    return sorted(f for f in DOSSIER.glob('*.png') if f.stem not in ANCIENS + OBSOLETES)


def fournis():
    """Noms des émojis livrés avec le bot (sc_rank_bronze_1…)."""
    return [f.stem for f in fichiers()]


async def installer(bot):
    """Ajoute aux émojis de l'application ceux du dossier qui manquent. Renvoie les noms ajoutés."""
    try:
        existants = await bot.fetch_application_emojis()
    except (discord.HTTPException, discord.MissingApplicationID) as erreur:
        log.warning("Émojis du bot (rangs, copier, traduire) non chargés : %s. Les émojis standard sont utilisés.", erreur)
        return []
    EMOJIS_APP.clear()
    for e in existants:
        if e.name not in OBSOLETES:
            EMOJIS_APP[e.name] = e
            continue
        try:
            await e.delete()
            log.info("Émoji %s retiré de l'application (remplacé)", e.name)
        except discord.HTTPException as erreur:
            log.warning("Émoji %s non retiré de l'application (%s %s)", e.name, erreur.status, erreur.code)
    manquants = [f for f in fichiers() if f.stem not in EMOJIS_APP]
    ajoutes = []
    for fichier in manquants:
        try:
            e = await bot.create_application_emoji(name=fichier.stem, image=fichier.read_bytes())
        except discord.RateLimited as erreur:
            log.warning("Discord limite l'ajout d'émojis pendant %s : les autres seront ajoutés au prochain démarrage.", attente(erreur.retry_after))
            break
        except discord.HTTPException as erreur:
            log.warning("Émoji %s non ajouté à l'application (%s %s) : %s", fichier.stem, erreur.status, erreur.code, erreur.text)
            if erreur.status in (401, 403):
                break  # refus pour tous : inutile d'essayer les autres
            continue
        EMOJIS_APP[e.name] = e
        ajoutes.append(e.name)
    if ajoutes:
        log.info("Émojis ajoutés à l'application du bot : %s", ', '.join(ajoutes))
    return ajoutes


async def nettoyer(guild, moi):
    """Retire du serveur les anciens émojis de rang que le bot y avait ajoutés lui-même. Renvoie les noms retirés."""
    retires = []
    for e in [e for e in guild.emojis if e.name in ANCIENS]:
        try:
            complet = await guild.fetch_emoji(e.id)
            if complet.user is None or complet.user.id != moi.id:
                continue  # ajouté par quelqu'un d'autre : on n'y touche pas
            await complet.delete(reason='Storm Clutch : remplacé par les vraies icônes de rang')
        except discord.HTTPException:
            continue
        retires.append(e.name)
    if retires:
        log.info('Anciens émojis de rang retirés du serveur : %s', ', '.join(retires))
    return retires
