# Bot Storm Clutch

Le bot du serveur Discord Storm Clutch (Python, discord.py). Les messages qu'il poste sur Discord sont en anglais, comme le serveur, sauf les candidatures modo (en français). Chaque message fixe vu par tout le monde (contest-rules, submit-rank, map-code, devenir-modo, bienvenue, règlement) a un bouton **Translate** : il affiche le message en privé, directement dans la langue de la personne (la seule catégorie de langue qu'elle voit, sinon la langue de son Discord), avec 4 boutons drapeau (English, Français, Español, العربية) pour changer. Si le bot ne sait pas, il affiche « Pick your language » et les drapeaux. En arabe, chaque ligne est marquée de droite à gauche (caractères invisibles), pour qu'un nom latin, un code, une commande ou la ponctuation restent à leur place ; le code de la map est sur sa propre ligne. Les salons de chaque langue ont leur message épinglé dans leur langue. Il utilise les émojis `sc_` du serveur : boutons, statuts animés, médailles. Si l'un d'eux manque, il le remplace par un émoji standard. Ses propres émojis (dans `assets/emojis/`) sont des **émojis de l'application** du bot : ils ne prennent aucune place sur le serveur et le bot les ajoute lui-même au démarrage. Ce sont les vraies icônes des rangs Fortnite (`sc_rank_bronze_1` → `sc_rank_champion_3`, `sc_rank_unreal`), `sc_copy` (bouton **Copy the code**), `sc_search` (loupe du code de la map), `sc_translate` (boutons **Translate**), `sc_flag_en`, `sc_flag_fr`, `sc_flag_es`, `sc_flag_ar` (boutons de langue), `sc_write` et `sc_tag` (guides épinglés), `sc_link` (bouton **Open on fortnite.com**), `sc_bar_full` et `sc_bar_empty` (barre de niveau). Plus aucun émoji standard dans les messages du bot : il n'en reste que dans les noms de salons et de rôles, où Discord n'accepte pas les émojis personnalisés. Un émoji du serveur qui porte le même nom passe avant. Les anciens émojis `sc_rank_bronze`, `sc_rank_silver`, `sc_rank_gold`, `sc_rank_platinum` et `sc_rank_diamond` que le bot avait ajoutés au serveur sont retirés (seulement ceux qu'il a ajoutés lui-même).

## Ce qu'il fait

**Leaderboard** (catégorie Leaderboard)

| Salon | Rôle du bot |
| --- | --- |
| 📋・contest-rules | Règles du concours (posté par `/setup`), bouton **Translate**. |
| 📤・submit-rank | Mode d'emploi en 5 étapes (jouer à la map en cherchant `NBZ` ou son code, capture devant le panneau **Statistics** avec le pseudo visible, envoi, vérification, leaderboard), boutons **Submit my rank**, **My position** et **Translate**. **Submit my rank** ouvre un formulaire : pseudo Fortnite (pré-rempli la fois suivante), rang, score et capture d'écran. Chaque soumission devient une fiche avec la capture, envoyée dans le salon staff 🛡️・mods (réglage `salons.verification`, sinon 🗂️・logs) et jamais dans un salon public. Les modos ont les boutons **Approve** et **Reject** (avec une raison). |
| 🏆・leaderboard | Classement tenu à jour automatiquement : rang, puis score. Boutons **Submit my rank** et **My position**. |

- Le formulaire **Submit my rank** (et `/submit`) propose tous les rangs de Fortnite avec leurs vraies icônes : Bronze I → Champion III (chaque rang en I, II, III), Unreal, plus Prestige.
- Une soumission acceptée donne le rôle du rang : **Unreal** → rôle Unreal, **Prestige** → rôle Prestige. Le joueur reçoit le résultat en message privé, et chaque décision est notée dans 🗂️・logs.
- Une nouvelle soumission remplace celle qui attend encore. Il faut au moins 30 s entre deux envois.
- `/top` filtre le classement par plateforme (rôles PC, PlayStation…) ou par région (rôles EUROPE, NA-EAST…).

**Vocaux à créer** (catégorie Create a voice)

- Rejoindre **➕ Prestige voice**, **➕ Unreal voice** ou **➕ Create a voice** crée un vocal à son nom (« 💎 Pseudo's voice ») et y déplace la personne.
- Le vocal reprend les permissions du salon « ➕ ». Le vocal Prestige reste donc réservé au rôle Prestige.
- Un panneau est posté dans le chat du vocal : **Lock**, **Hide**, **Rename**, **Limit**, **Claim**, un menu pour laisser entrer quelqu'un et un menu pour expulser et bloquer.
- Quand le propriétaire part, le vocal passe à quelqu'un qui est encore dedans. Le vocal est supprimé dès qu'il est vide, même si ça arrive pendant que le bot est éteint.
- Une personne n'a qu'un vocal à la fois.

**Annonces en 4 langues** : `/announce` ouvre un formulaire avec un titre et un texte par langue (FR, EN, ES, AR). Le bot poste chaque texte dans le salon de sa langue (📢 annonces, 🛠️ patch-notes, ⏳ à-venir ou 📱 socials), avec une image et le ping d'un rôle (Map Update, Social Media ou Giveaways) si tu veux. Une langue laissée vide est sautée. La langue d'un salon est lue à la fin du nom de sa catégorie (« Storm Clutch · FR »).

**Stats**

- Le bot compte les messages, le temps en vocal, les arrivées et les départs (sans lire le texte des messages).
- Chaque lundi à 9 h UTC, il poste le bilan de la semaine dans 📊・activity : membres, messages, heures de vocal, comparaison avec la semaine d'avant, top bavards, top vocal et salons les plus actifs.
- `/setup` crée la catégorie **📊 Server stats** avec trois salons compteurs, mis à jour toutes les 10 minutes : 👥 Members (membres du serveur), 🏆 Ranked players (joueurs validés au leaderboard) et 🎮 In game (joueurs en ce moment sur la map, d'après l'API publique de Fortnite : pic de joueurs de la dernière minute connue ; Epic ne donne pas de chiffre sous 5 joueurs, le compteur affiche alors « < 5 »).
- `/stats` : l'activité des 7 derniers jours et la tienne (visible par toi seul).

**Messages épinglés** : `/setup` poste et épingle, dans la langue de chaque salon (FR, EN, ES, AR), un mode d'emploi dans ❓ questions, 🎬 clips, 📸 média et 🎮 cherche-mate (qui explique `/lfg`). Dans les forums 💡 suggestions et 🐛 bugs, il crée une publication épinglée et verrouillée (avec le modèle à remplir) et remplit les consignes de publication. Relancer `/setup` met ces messages à jour sans les reposter. Dans les salons 🎬 clips et 📸 média, il supprime aussi les vieux messages épinglés (même collés à la main) et les bouts de description de salon qui parlent encore du clip de la semaine ou du hall of fame.

**Visibilité des langues** : `/setup` vérifie chaque catégorie dont le nom finit par FR, EN, ES ou AR et dit quels rôles la voient. Il prévient si @everyone la voit, si personne ne la voit, ou si un même rôle voit plusieurs langues (le staff et les bots ne comptent pas).

**Forums suggestions et bugs** : chaque nouveau post reçoit les réactions sc_upvote et sc_downvote, et un panneau de statut que seuls les modos peuvent utiliser.

- Suggestions : **Planned**, **Done**, **Refused**. Bugs : **Confirmed**, **Fixed**, **Not a bug**.
- Le statut met le tag correspondant au post (créés par `/setup`) et prévient l'auteur. Done, Refused, Fixed et Not a bug verrouillent le post.

**Giveaways** : `/giveaway start prize duration` (`30m`, `2h`, `1d`, `1d12h`…), avec plusieurs gagnants et le ping du rôle Giveaways si tu veux. Un bouton **Join** (un second clic retire la participation). Le tirage se fait tout seul à la fin. `/giveaway end` termine tout de suite et `/giveaway reroll` tire un nouveau gagnant.

**Cherche-mate** : `/lfg players note` dans 🎮 cherche-mate / find-mates. La carte affiche la plateforme (émojis du serveur), la région, le rang du leaderboard et le vocal où tu es, avec un bouton pour le rejoindre. Les autres cliquent **Join**. Quand l'équipe est complète, le bot les mentionne tous. La recherche expire au bout d'une heure, et en lancer une nouvelle ferme l'ancienne. Ces salons sont réservés à `/lfg` : tout autre message d'un membre est supprimé, et le bot lui dit (dans la langue du salon) d'utiliser `/lfg`. Cet avertissement disparaît au bout d'une minute. Les modos peuvent écrire normalement.

**Bienvenue** : à chaque arrivée, une carte en image (avatar, pseudo, numéro de membre) dans 👋・welcome, avec un lien vers le règlement (le salon où `/rules` a été posté) et vers **Salons et rôles** de Discord (ou le salon « roles » s'il existe), plus le salon « map-code » s'il existe, et un bouton **Translate**.

**Règlement** : `/rules` poste le règlement du serveur dans le salon où tu tapes la commande, en Components V2 avec une bannière en haut. En dessous, un bouton **Translate** (même fonctionnement : langue détectée, 4 boutons drapeau) : chacun lit le règlement dans sa langue, en privé. Retaper `/rules` dans le même salon met le message à jour, sans le reposter.

**Niveaux** : chaque message rapporte 15 à 25 XP (une fois par minute au plus), et chaque minute en vocal à plusieurs rapporte 5 XP (pas seul, pas en sourdine, pas dans le salon AFK). Au démarrage (et à chaque `/setup`), le bot crée les rôles de niveau qui manquent : **⚡ Spark · Lvl 5**, **🌩️ Thunder · Lvl 10**, **🌪️ Tornado · Lvl 20**, **🌀 Cyclone · Lvl 35**, **👑 Storm Legend · Lvl 50**. Le bot donne le rôle le plus haut atteint, retire les plus bas, et félicite le membre dans le salon où il vient d'écrire. `/level` montre ton niveau, `/levels` les plus actifs.

**Profil** : `/profile [player]` affiche une carte avec l'avatar : place au leaderboard, niveau et rôle, Elo des duels, plateformes et région, activité des 30 derniers jours, giveaways et tournois gagnés.

**Code de la map** : un modo l'enregistre avec `/mapcode-set code [link]` (format `1234-5678-9012`). Le bot poste alors dans 🗺️・map-code un panneau avec une bannière, « 🔍 NBZ », « OR », puis « 🔍 » et le code en grand (la map se trouve aussi en cherchant NBZ), comment jouer, un bouton **Copy the code** (le code seul, facile à copier sur mobile) le lien vers la page de la map et **Translate**. Relancer `/mapcode-set` met ce panneau à jour au lieu d'en poster un autre. Sans `/mapcode-set`, le bot utilise le code `3462-0061-0008` (réglage `codeMap`), et `/setup` poste ou met à jour le panneau. Sans salon « map-code », le panneau est posté là où la commande est tapée. `/mapcode` donne le code partout, en version courte.

**Boosts** : à chaque boost, le bot poste dans 🚀・boosters (sinon dans le salon système du serveur) une carte de remerciement avec l'avatar et le pseudo, le nombre de boosts du serveur, le niveau et les boosts qui manquent pour le niveau suivant.

**Signalements** : `/report player reason [proof]`, ou clic droit sur un message → Applications → **Report message**. Le signalement arrive dans 🛡️・mods (avec l'extrait et le lien du message), avec **Handled** et **Dismiss**. La personne qui a signalé reçoit la réponse en message privé. Un signalement par minute et par personne.

**Duels** : `/duel opponent [note]` lance un défi en 1v1. L'adversaire clique **Accept**, puis chacun clique le gagnant : si les deux sont d'accord, le résultat compte ; sinon un modo tranche en cliquant le gagnant. Classement Elo (départ à 1 000) avec `/duels`. Un défi expire après 15 minutes, un duel sans résultat après 3 heures.

**Tournois** : `/tournament create name size team_size [prize] [starts]` poste une carte d'inscription dans le salon (Solo, Duos, Trios ou Squads ; 4 à 32 places). En équipe, le capitaine donne un nom et choisit ses coéquipiers dans un formulaire. `/tournament start` tire le tableau au sort (qualifiés d'office si le nombre n'est pas une puissance de 2), annonce chaque tour en mentionnant les joueurs, et les modos donnent le vainqueur de chaque match dans le menu sous le tableau. Le champion est annoncé dans le salon du tournoi. `/tournament remove` retire une équipe, `/tournament cancel` annule.

**Aide** : `/help` montre à chacun, en privé, ce qu'il peut faire avec le bot (commandes cliquables). Les modos voient aussi les commandes du staff.

**Candidatures modo** : un panneau « Devenir modérateur » dans 🛡️・devenir-modo, avec un bouton **Postuler** qui ouvre un formulaire de 5 questions. La candidature arrive dans 🛡️・mods avec **Accepter** et **Refuser** (avec une raison), et le candidat reçoit la réponse en message privé. Une seule candidature en cours par personne. Le rôle Moderator n'est pas donné automatiquement : c'est à vous de le donner.

**YouTube** : `/youtube add` suit une chaîne (lien `youtube.com/@nom`, `@nom` ou id `UC…`). Toutes les 10 minutes, chaque nouvelle vidéo est postée dans les salons 📱 socials avec le ping Social Media.

**Commandes**

| Commande | Pour qui |
| --- | --- |
| `/help` | Tout le monde : ce que fait le bot. |
| `/submit` | Tout le monde : ouvre le formulaire (ou `/submit screenshot rank username score`). |
| `/rank [player]` | Tout le monde : place dans le classement. |
| `/top [platform] [region]` | Tout le monde : classement filtré. |
| `/lfg players [note]` | Tout le monde, dans les salons cherche-mate. |
| `/stats` | Tout le monde : activité des 7 derniers jours. |
| `/profile [player]` · `/level [player]` · `/levels` | Tout le monde : profil, niveau, classement des niveaux. |
| `/mapcode` | Tout le monde : code de la map avec bouton Copy. |
| `/report player reason [proof]` · clic droit → **Report message** | Tout le monde : signaler aux modos. |
| `/duel opponent [note]` · `/duels` | Tout le monde : défi 1v1, classement Elo. |
| `/setup` | Modos : poste ou met à jour tous les messages du bot (épinglés compris), crée les tags des forums, les rôles de niveau et les compteurs, vérifie qui voit chaque langue et dit ce qui manque (salons, rôles, émojis). |
| `/rules` | Modos : poste (ou met à jour) le règlement dans ce salon. |
| `/mapcode-set code [link]` | Modos : enregistre le code de la map et poste (ou met à jour) le panneau dans #map-code. |
| `/tournament create` · `start` · `remove` · `cancel` | Modos. |
| `/lb set` · `/lb remove` | Modos : placer ou retirer un joueur à la main. |
| `/lb season-end` | Modos : podium envoyé au modo et dans 🗂️・logs (et gardé dans les données), puis classement vidé (les rôles restent). |
| `/announce type [ping] [image]` | Modos : annonce dans les 4 langues. |
| `/giveaway start` · `end` · `reroll` | Modos. |
| `/youtube add` · `remove` · `list` | Modos. |

## Mise en place (une fois)

1. **Une application à part.** Sur [discord.com/developers/applications](https://discord.com/developers/applications), clique **New Application** et nomme-la « Storm Clutch ». Ne réutilise pas l'application de l'agenda ou de l'atelier : ses clics partent vers le Worker Cloudflare.
   - **Bot** : mets `avatar.png` comme photo et `banniere.png` comme bannière, puis **Reset Token** et copie le token.
   - **Bot → Privileged Gateway Intents** : active **Server Members Intent** (pour la carte de bienvenue et les arrivées). Sans lui, le bot démarre quand même, sans ces deux fonctions. Les deux autres intents privilégiés ne servent pas.
   - **General Information** : laisse **Interactions Endpoint URL** vide. Pas besoin de remplir **Description** : le bot écrit lui-même sa bio (profil) au démarrage et à chaque `/setup`, avec les émojis du serveur (`sc_stormy`, `sc_search`, `sc_rocket`, l'icône de rang Unreal, `sc_mic`, `sc_sparkle`). Pour garder une bio écrite à la main, mets `"bio": false` dans `config.json` et colle par exemple :
     ```
     🌪️ **STORM CLUTCH** · official bot ⚡
     🔍 Search `NBZ` in Fortnite and jump in
     🚀 `/submit` your rank · climb the leaderboard 🏆
     💎 Unlock **Unreal** & **Prestige**
     🎙️ Your own voice · ⚔️ `/duel` · 🎁 giveaways
     ✨ Chat to level up · `/help`
     ```
2. **Invitation.** Ouvre cette adresse, en remplaçant `ID` par l'Application ID (General Information) :
   `https://discord.com/oauth2/authorize?client_id=ID&scope=bot%20applications.commands&permissions=8`
   Ensuite, dans Paramètres du serveur → Rôles, place le rôle du bot **au-dessus** de Prestige, Unreal et des rôles de niveau, sinon il ne peut pas les donner.
3. **Lancement** (Python 3.10 ou plus) :
   ```bash
   pip install -r requirements.txt
   ```
   Copie `.env.exemple` en `.env` et colle le token après `DISCORD_TOKEN=`. Ensuite :
   ```bash
   python bot.py
   ```
4. **Sur Discord**, un modo tape `/rules` dans le salon du règlement, puis `/setup`. Le bot poste les messages, crée les tags, les rôles de niveau et les compteurs, et dit ce qui manque. Relance `/setup` après avoir renommé ou ajouté des salons. Enregistre le code de la map avec `/mapcode-set`.

## Hébergement

Pour que les vocaux, les giveaways et les vidéos YouTube marchent, le bot doit tourner **24 h/24**. Trois possibilités : un PC toujours allumé, un petit serveur (VPS), ou un hébergeur de bots Discord qui accepte Python.

- Si ton hébergeur a une page de variables d'environnement, mets-y `DISCORD_TOKEN` au lieu d'un fichier `.env`.
- Les données (soumissions, classement, vocaux, stats, giveaways, candidatures, chaînes YouTube, niveaux, duels, tournois, signalements) sont dans `data/donnees.json`. Garde ce fichier d'un redémarrage à l'autre, et fais-en une copie de temps en temps.
- Le dossier `assets/` (cartes de bienvenue et de boost, bannières du règlement et du code de la map, émojis des rangs) doit être envoyé avec le reste.

## Réglages (facultatif)

Copie `config.exemple.json` en `config.json` et modifie ce que tu veux :

- `rangs` : liste du plus bas au plus haut (25 au maximum). Par défaut, tous les rangs de Fortnite : Bronze, Silver, Gold, Platinum, Diamond, Elite et Champion (I, II, III chacun), Unreal, puis Prestige. Chaque rang a un `emoji` standard, et facultativement un `emojiServeur` (un émoji `sc_`) et un `role` donné quand une soumission est acceptée. Un `config.json` qui liste encore les anciens rangs sans divisions (Bronze, Silver… Prestige) passe tout seul aux nouveaux, et les joueurs déjà classés passent à la division I de leur rang (Diamond → Diamond I, Elite → Elite I).
- `score` : `nom` (« Score », « Points »…), `ordre` (`desc` si le plus grand gagne, `asc` sinon) et `obligatoire`.
- `taille` : nombre de joueurs affichés dans le classement.
- `codeMap` : code de la map utilisé tant que `/mapcode-set` n'a pas été fait.
- `bio` : `false` pour que le bot ne touche plus à sa bio (profil) et garde celle du Developer Portal.
- `salons`, `roleModo`, `vocaux` : noms des salons, du rôle de modération et des salons « ➕ », si tu les renommes. Un identifiant marche aussi.
- `salonsLangue` : noms des salons qui existent dans chaque langue (annonces, patch, avenir, socials, clips, suggestions, bugs, mates, questions, media).
- `pings` : rôles proposés par `/announce`, `/giveaway` et les vidéos YouTube.
- `plateformes` (rôle → émoji du serveur) et `regions` : pour `/lfg` et `/top`.
- `bilan` : jour (`0` = lundi) et heure UTC du bilan de la semaine.
- `youtube` : chaînes suivies dès le démarrage (en plus de celles ajoutées avec `/youtube add`).
- `niveaux` : `roles` (liste de `[niveau, nom, couleur]`) et `annonce` (`false` pour ne pas féliciter à chaque niveau). Renommer un rôle ici crée un nouveau rôle au prochain `/setup`.

Les modos sont les membres qui ont le rôle « Moderator », ou la permission Gérer les rôles, Gérer le serveur ou Administrateur.
