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
        'soumissions': 'submit-rank',
        'verification': 'mods',  # salon staff où arrivent les fiches à vérifier (Approve / Reject)
        'classement': 'leaderboard',
        'pantheon': 'hall-of-fame',
        'logs': 'logs',
        'bienvenue': 'welcome',
        'reglement': 'rules',
        'roles': 'roles',
        'activite': 'activity',
        'mods': 'mods',
        'candidatures': 'devenir-modo',
        'mapcode': 'map-code',
        'boosts': 'boosters',  # remerciements des boosts (sinon le salon système du serveur)
    },
    # Salons qui existent dans chaque langue : la langue est lue à la fin du nom de leur catégorie (« Storm Clutch · FR »)
    'langues': {'fr': '🇫🇷 Français', 'en': '🇬🇧 English', 'es': '🇪🇸 Español', 'ar': '🇦🇪 العربية'},
    'salonsLangue': {
        'annonces': ['annonces', 'announcements', 'anuncios', 'الإعلانات'],
        'patch': ['patch-notes', 'notas-de-parche', 'ملاحظات-التحديث'],
        'avenir': ['à-venir', 'coming-soon', 'próximamente', 'قريبا'],
        'socials': ['socials', 'redes', 'التواصل-الاجتماعي'],
        'clips': ['clips', 'مقاطع'],
        'suggestions': ['suggestions', 'sugerencias', 'اقتراحات'],
        'bugs': ['bugs', 'errores', 'أخطاء'],
        'mates': ['cherche-mate', 'find-mates', 'buscar-compañeros', 'البحث-عن-فريق'],
        'questions': ['questions', 'preguntas', 'أسئلة'],
        'media': ['média', 'media', 'medios', 'وسائط'],
    },
    # Rôles de notification proposés par /announce, /giveaway et les vidéos YouTube
    'pings': {'maj': 'Map Update', 'social': 'Social Media', 'giveaway': 'Giveaways'},
    # Rôles de plateforme (avec leur émoji du serveur) et de région, pour /lfg et /top
    'plateformes': {'PC': 'sc_pc', 'PlayStation 5': 'sc_ps', 'PlayStation 4': 'sc_ps', 'Xbox Series S/X': 'sc_xbox',
                    'Xbox One': 'sc_xbox', 'Switch': 'sc_switch', 'Mobile': 'sc_mobile'},
    'regions': ['EUROPE', 'NA-EAST', 'NA-CENTRAL', 'NA-WEST', 'MIDDLE EAST', 'ASIA', 'OCEANIA'],
    # Bilan de la semaine (stats, clip de la semaine, récap du leaderboard) : jour (0 = lundi) et heure UTC
    'bilan': {'jour': 0, 'heure': 9},
    'youtube': [],  # chaînes YouTube suivies au départ (on peut aussi en ajouter avec /youtube add)
    # Niveaux d'activité : [niveau, nom du rôle, couleur]. /setup crée les rôles qui manquent ; un membre garde le plus haut atteint.
    'niveaux': {
        'roles': [
            [5, '⚡ Spark · Lvl 5', '#FFD166'],
            [10, '🌩️ Thunder · Lvl 10', '#38BDF8'],
            [20, '🌪️ Tornado · Lvl 20', '#8B5CF6'],
            [35, '🌀 Cyclone · Lvl 35', '#E879F9'],
            [50, '👑 Storm Legend · Lvl 50', '#F59E0B'],
        ],
        'annonce': True,  # message « GG, level 5 » là où le membre a écrit
    },
    'roleModo': 'Moderator',
    'codeMap': '3462-0061-0008',  # code de la map Storm Clutch (remplacé par /mapcode-set)
    # Du plus bas au plus haut. « role » : rôle donné quand une soumission de ce rang est acceptée.
    # « emojiServeur » : émoji à utiliser (sinon « emoji »). Les sc_rank_* (vraies icônes Fortnite) sont livrés avec le bot.
    'rangs': [
        *({'nom': f'{palier} {chiffre}', 'emoji': emoji, 'emojiServeur': f'sc_rank_{palier.lower()}_{n}'}
          for palier, emoji in (('Bronze', '🟫'), ('Silver', '⬜'), ('Gold', '🟨'), ('Platinum', '💠'), ('Diamond', '🔷'))
          for n, chiffre in ((1, 'I'), (2, 'II'), (3, 'III'))),
        {'nom': 'Elite', 'emoji': '🔥', 'emojiServeur': 'sc_rank_elite'},
        {'nom': 'Champion', 'emoji': '🏆', 'emojiServeur': 'sc_rank_champion'},
        {'nom': 'Unreal', 'emoji': '💎', 'emojiServeur': 'sc_rank_unreal', 'role': 'Unreal'},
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

# Rangs des anciennes versions (sans divisions) : un config.json qui les liste encore passe aux nouveaux rangs.
ANCIENS_RANGS = ['Bronze', 'Silver', 'Gold', 'Platinum', 'Diamond', 'Elite', 'Champion', 'Unreal', 'Prestige']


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
    config['salonsLangue'] = {**DEFAUT['salonsLangue'], **config.get('salonsLangue', {})}
    if isinstance(config['couleur'], str):
        config['couleur'] = int(config['couleur'].lstrip('#'), 16)
    config['rangs'] = [r for r in config['rangs'] if isinstance(r, dict) and r.get('nom')][:25]
    if [r['nom'] for r in config['rangs']] == ANCIENS_RANGS:
        # Ancienne liste sans divisions (copiée de config.exemple.json) : remplacée par les rangs actuels de Fortnite
        roles = {r['nom']: r['role'] for r in config['rangs'] if r.get('role')}
        config['rangs'] = [{**r, **({'role': roles[r['nom']]} if r['nom'] in roles else {})} for r in copy.deepcopy(DEFAUT['rangs'])]
    if not config['rangs']:
        raise SystemExit('config.json : la liste « rangs » est vide.')
    config['token'] = os.environ.get('DISCORD_TOKEN', '').strip()
    config['guild_id'] = os.environ.get('GUILD_ID', '').strip()
    config['dossier'] = Path(os.environ.get('DATA_DIR') or RACINE / 'data')
    return config
