"""Réglages du bot : valeurs par défaut, complétées par config.json (facultatif) et le fichier .env."""
import copy
import json
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent

# Salons et rôles : leur nom (sans l'émoji du début) ou leur identifiant
DEFAUT = {
    'nom': 'Storm Clutch',
    'couleur': 0x7C5CFF,
    'salons': {
        'regles': 'contest-rules',
        'guide': 'how-to-submit',
        'soumissions': 'submit-rank',
        'classement': 'leaderboard',
        'pantheon': 'hall-of-fame',
        'logs': 'logs',
    },
    'roleModo': 'Moderator',
    # Du plus bas au plus haut. « role » : rôle donné quand une soumission de ce rang est acceptée.
    # « emojiServeur » : émoji du serveur à utiliser (sinon « emoji »).
    'rangs': [
        {'nom': 'Bronze', 'emoji': '🟫'},
        {'nom': 'Silver', 'emoji': '⬜'},
        {'nom': 'Gold', 'emoji': '🟨'},
        {'nom': 'Platinum', 'emoji': '💠'},
        {'nom': 'Diamond', 'emoji': '🔷'},
        {'nom': 'Elite', 'emoji': '🔥', 'emojiServeur': 'sc_fire'},
        {'nom': 'Champion', 'emoji': '🏆', 'emojiServeur': 'sc_champion'},
        {'nom': 'Unreal', 'emoji': '💎', 'emojiServeur': 'sc_unreal', 'role': 'Unreal'},
        {'nom': 'Prestige', 'emoji': '⭐', 'emojiServeur': 'sc_prestige', 'role': 'Prestige'},
    ],
    # Le score départage les joueurs d'un même rang. « desc » : le plus grand gagne.
    'score': {'nom': 'Score', 'ordre': 'desc', 'obligatoire': False},
    'taille': 25,  # joueurs affichés dans le leaderboard
    'vocaux': {
        'categorie': 'Create a voice',  # catégorie des salons « ➕ »
        'prefixe': '➕',  # un salon vocal dont le nom commence par ça crée un vocal
        'createurs': [],  # ou directement leurs identifiants
    },
}


def lire_env():
    """Lit .env (CLE=valeur) sans écraser les variables déjà données par l'hébergeur."""
    fichier = RACINE / '.env'
    if not fichier.exists():
        return
    for ligne in fichier.read_text(encoding='utf-8').splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#') or '=' not in ligne:
            continue
        cle, valeur = ligne.split('=', 1)
        valeur = valeur.strip()
        if len(valeur) >= 2 and valeur[0] == valeur[-1] and valeur[0] in '"\'':
            valeur = valeur[1:-1]
        os.environ.setdefault(cle.strip(), valeur)


def charger():
    lire_env()
    config = copy.deepcopy(DEFAUT)
    fichier = RACINE / 'config.json'
    if fichier.exists():
        perso = json.loads(fichier.read_text(encoding='utf-8'))
        for cle, valeur in perso.items():
            if isinstance(valeur, dict) and isinstance(config.get(cle), dict):
                config[cle].update(valeur)
            else:
                config[cle] = valeur
    if isinstance(config['couleur'], str):
        config['couleur'] = int(config['couleur'].lstrip('#'), 16)
    config['rangs'] = [r for r in config['rangs'] if isinstance(r, dict) and r.get('nom')][:25]
    if not config['rangs']:
        raise SystemExit('config.json : la liste « rangs » est vide.')
    config['token'] = os.environ.get('DISCORD_TOKEN', '').strip()
    config['guild_id'] = os.environ.get('GUILD_ID', '').strip()
    config['dossier'] = Path(os.environ.get('DATA_DIR') or RACINE / 'data')
    return config
