# Bot Storm Clutch

Le bot du serveur Discord Storm Clutch (Python, discord.py). Les messages qu'il poste sur Discord sont en anglais, comme le serveur. Il utilise les émojis `sc_` du serveur : boutons, rangs, statuts animés, médailles. Si l'un d'eux manque, il le remplace par un émoji standard.

## Ce qu'il fait

**Leaderboard** (catégorie Leaderboard)

| Salon | Rôle du bot |
| --- | --- |
| 📋・contest-rules | Règles du concours (posté par `/lb setup`). |
| 📝・how-to-submit | Mode d'emploi et bouton **Submit my rank**. |
| 📤・submit-rank | Bouton **Submit my rank**. Il ouvre un formulaire : rang, score et capture d'écran. Chaque soumission devient une fiche avec la capture, et les modos ont les boutons **Approve** et **Reject** (avec une raison). |
| 🏆・leaderboard | Classement tenu à jour automatiquement : rang, puis score. Boutons **Submit my rank** et **My position**. |
| 🌟・hall-of-fame | Annonce de chaque nouveau n° 1 et podium de fin de saison. |

- Une soumission acceptée donne le rôle du rang : **Unreal** → rôle Unreal, **Prestige** → rôle Prestige. Le joueur reçoit le résultat en message privé, et chaque décision est notée dans 🗂️・logs.
- Une nouvelle soumission remplace celle qui attend encore. Il faut au moins 30 s entre deux envois.

**Vocaux à créer** (catégorie Create a voice)

- Rejoindre **➕ Prestige voice**, **➕ Unreal voice** ou **➕ Create a voice** crée un vocal à son nom (« 💎 Pseudo's voice ») et y déplace la personne.
- Le vocal reprend les permissions du salon « ➕ ». Le vocal Prestige reste donc réservé au rôle Prestige.
- Un panneau est posté dans le chat du vocal : **Lock**, **Hide**, **Rename**, **Limit**, **Claim**, un menu pour laisser entrer quelqu'un et un menu pour expulser et bloquer.
- Quand le propriétaire part, le vocal passe à quelqu'un qui est encore dedans.
- Le vocal est supprimé dès qu'il est vide, même si ça arrive pendant que le bot est éteint (il fait le ménage au démarrage).
- Une personne n'a qu'un vocal à la fois.

**Commandes**

| Commande | Pour qui |
| --- | --- |
| `/submit` | Tout le monde : ouvre le formulaire (ou `/submit screenshot rank score`). |
| `/rank [player]` | Tout le monde : place dans le classement. |
| `/lb setup` | Modos : poste ou met à jour tous les messages, et vérifie les salons, les rôles et les émojis. |
| `/lb set` · `/lb remove` | Modos : placer ou retirer un joueur à la main. |
| `/lb season-end` | Modos : podium dans le hall of fame, puis classement vidé (les rôles restent). |

## Mise en place (une fois)

1. **Une application à part.** Sur [discord.com/developers/applications](https://discord.com/developers/applications), clique **New Application** et nomme-la « Storm Clutch ». Ne réutilise pas l'application de l'agenda ou de l'atelier : ses clics partent vers le Worker Cloudflare.
   - **Bot** : mets `avatar.png` comme photo et `banniere.png` comme bannière, puis **Reset Token** et copie le token. Aucun « Privileged Gateway Intent » n'est nécessaire.
   - **General Information** : laisse **Interactions Endpoint URL** vide et colle ceci dans **Description** (affiché dans le profil du bot, 400 caractères max) :
     ```
     ⚡ The official Storm Clutch bot.

     🏆 Submit your rank with /submit: a mod checks it, you climb the leaderboard and unlock Unreal or Prestige.
     🎙️ Join ➕ Create a voice to get your own channel, with a panel to lock, hide, rename or kick.
     🌟 New #1s and season podiums go to the hall of fame.

     /submit · /rank
     ```
2. **Invitation.** Ouvre cette adresse, en remplaçant `ID` par l'Application ID (General Information) :
   `https://discord.com/oauth2/authorize?client_id=ID&scope=bot%20applications.commands&permissions=8`
   Ensuite, dans Paramètres du serveur → Rôles, place le rôle du bot **au-dessus** de Prestige et Unreal, sinon il ne peut pas les donner.
3. **Lancement** (Python 3.10 ou plus) :
   ```bash
   pip install -r requirements.txt
   ```
   Copie `.env.exemple` en `.env` et colle le token après `DISCORD_TOKEN=`. Ensuite :
   ```bash
   python bot.py
   ```
4. **Sur Discord**, un modo tape `/lb setup`. Le bot poste les messages et dit ce qui manque.

## Hébergement

Pour que les vocaux marchent, le bot doit tourner **24 h/24**. Trois possibilités : un PC toujours allumé, un petit serveur (VPS), ou un hébergeur de bots Discord qui accepte Python.

- Si ton hébergeur a une page de variables d'environnement, mets-y `DISCORD_TOKEN` au lieu d'un fichier `.env`.
- Les données (soumissions, classement, vocaux en cours) sont dans `data/donnees.json`. Garde ce fichier d'un redémarrage à l'autre, et fais-en une copie de temps en temps.

## Réglages (facultatif)

Copie `config.exemple.json` en `config.json` et modifie ce que tu veux :

- `rangs` : liste du plus bas au plus haut. Chaque rang a un `emoji` standard, et facultativement un `emojiServeur` (un émoji `sc_`) et un `role` donné quand une soumission est acceptée.
- `score` : `nom` (« Score », « Points »…), `ordre` (`desc` si le plus grand gagne, `asc` sinon) et `obligatoire`.
- `taille` : nombre de joueurs affichés dans le classement.
- `salons`, `roleModo`, `vocaux` : noms des salons, du rôle de modération et des salons « ➕ », si tu les renommes. Un identifiant marche aussi.

Les modos sont les membres qui ont le rôle « Moderator », ou la permission Gérer les rôles, Gérer le serveur ou Administrateur.
