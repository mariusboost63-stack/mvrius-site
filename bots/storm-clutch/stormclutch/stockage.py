"""Données du bot dans data/donnees.json, réécrit en entier (et sans risque de fichier coupé) à chaque changement."""
import json
import os
from pathlib import Path


def vide():
    return {
        'saison': 1,
        'soumissions': {},  # id → soumission
        'classement': {},  # id du membre → place acceptée
        'premier': None,  # n° 1 actuel (pour le hall of fame)
        'palmares': [],  # podiums des saisons passées
        'messages': {},  # messages tenus à jour par le bot : clé → {salon, message}
        'vocaux': {},  # vocaux temporaires : id du salon → état
        'stats': {'jours': {}, 'bilan': None, 'compteurs': {}},  # activité par jour (UTC), dernier bilan, salons compteurs
        'semaine': {},  # places du leaderboard au dernier bilan (pour les progressions)
        'giveaways': {},  # id du message → giveaway
        'lfg': {},  # id du message → recherche de mates
        'forums': {},  # id du fil → statut de la suggestion ou du bug
        'candidatures': {},  # id → candidature modo
        'youtube': {},  # id de la chaîne → {nom, vus}
        'niveaux': {},  # id du membre → {xp, dernier}
        'duels': {'joueurs': {}, 'actifs': {}},  # Elo et bilan par joueur ; défis en cours (id du message → duel)
        'tournoi': None,  # tournoi en cours (un à la fois)
        'signalements': {},  # id du message dans #mods → signalement
        'profils': {},  # id du membre → {giveaways, tournois} gagnés
        'map': {},  # code de la map (/mapcode-set)
    }


class Stockage:
    def __init__(self, dossier: Path):
        dossier.mkdir(parents=True, exist_ok=True)
        self.fichier = dossier / 'donnees.json'
        self.d = vide()
        if self.fichier.exists():
            self.d.update(json.loads(self.fichier.read_text(encoding='utf-8')))
        self.sale = False

    def marquer(self):
        """Changement fréquent (compteurs de messages) : écrit au prochain passage de la boucle."""
        self.sale = True

    def sauver(self):
        self.sale = False
        temporaire = self.fichier.with_suffix('.tmp')
        temporaire.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(temporaire, self.fichier)
