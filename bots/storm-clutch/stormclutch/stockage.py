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
    }


class Stockage:
    def __init__(self, dossier: Path):
        dossier.mkdir(parents=True, exist_ok=True)
        self.fichier = dossier / 'donnees.json'
        self.d = vide()
        if self.fichier.exists():
            self.d.update(json.loads(self.fichier.read_text(encoding='utf-8')))

    def sauver(self):
        temporaire = self.fichier.with_suffix('.tmp')
        temporaire.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(temporaire, self.fichier)
