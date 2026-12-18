"""Émojis fournis avec le bot (assets/emojis) : ajoutés au serveur au démarrage s'ils n'y sont pas."""
import logging
from pathlib import Path

import discord

from .outils import attente

log = logging.getLogger('stormclutch')
DOSSIER = Path(__file__).resolve().parent.parent / 'assets' / 'emojis'


def fournis():
    """Noms des émojis livrés avec le bot (sc_rank_bronze…)."""
    return sorted(f.stem for f in DOSSIER.glob('*.png'))


async def installer(guild):
    """Ajoute au serveur les émojis du dossier qui manquent. Renvoie les noms ajoutés."""
    existants = {e.name for e in guild.emojis}
    manquants = [f for f in sorted(DOSSIER.glob('*.png')) if f.stem not in existants]
    ajoutes = []
    for fichier in manquants:
        try:
            await guild.create_custom_emoji(name=fichier.stem, image=fichier.read_bytes(), reason='Storm Clutch : émojis des rangs')
        except discord.Forbidden:
            log.warning("Émojis non ajoutés : le bot n'a pas la permission « Gérer les expressions ».")
            break
        except discord.RateLimited as erreur:
            log.warning("Discord limite l'ajout d'émojis pendant %s : ils seront ajoutés au prochain démarrage.", attente(erreur.retry_after))
            break
        except discord.HTTPException as erreur:
            if erreur.code == 30008:
                log.warning("Plus de place pour les émojis sur le serveur : %s non ajouté(s). Libère des places puis redémarre le bot.",
                            ', '.join(f.stem for f in manquants[len(ajoutes):]))
            else:
                log.warning("Émoji %s non ajouté (%s %s) : %s", fichier.stem, erreur.status, erreur.code, erreur.text)
            break
        ajoutes.append(fichier.stem)
    if ajoutes:
        log.info('Émojis ajoutés au serveur : %s', ', '.join(ajoutes))
    return ajoutes
