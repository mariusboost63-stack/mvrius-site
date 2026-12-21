"""Messages épinglés des salons de chaque langue (questions, clips, média, cherche-mate, forums suggestions et bugs).

/setup les poste dans la langue du salon (lue à la fin du nom de la catégorie), les épingle, puis les met à jour aux
passages suivants au lieu d'en reposter. Salon texte : un embed épinglé. Forum : une publication épinglée et verrouillée,
et les consignes de publication du forum. Il retire aussi des salons clips et média les vieux messages épinglés et les
descriptions qui parlent encore du clip de la semaine ou du hall of fame (supprimés en 3.6).
"""
import logging
import re

import discord

from .aide import commande
from .outils import emoji, rtl, salons_langue, trouver_salon

log = logging.getLogger('stormclutch')

# Émojis du serveur utilisables dans les textes : {cle}
EMOJIS = ('question', 'chercher', 'puce', 'modo', 'bug', 'idee', 'clip', 'etincelles', 'alerte', 'champion', 'equipe', 'micro',
          'acceptee', 'refusee', 'sablier', 'vote_pour', 'vote_contre', 'attention', 'eclair', 'gg', 'ecrire', 'credit')

# Clip de la semaine et hall of fame, dans les 4 langues : n'existent plus
OBSOLETE = re.compile(r'clips? (?:of the week|de la semaine|de la semana)|مقطع الأسبوع|hall[ -]?of[ -]?fame|sal[oó]n de la fama'
                      r'|panth[eé]on|قاعة (?:المشاهير|الشهرة)', re.I)
NETTOYES = ('clips', 'media')


def texte_message(m):
    """Tout le texte d'un message : contenu et embeds."""
    morceaux = [m.content or '']
    for e in m.embeds:
        morceaux += [e.title or '', e.description or '', e.footer.text or '']
        morceaux += [f'{c.name} {c.value}' for c in e.fields]
    return '\n'.join(morceaux)


def sans_obsolete(sujet):
    """La description du salon sans les phrases qui parlent du clip de la semaine ou du hall of fame."""
    phrases = re.split(r'(?<=[.!?؟\n])\s*', sujet)
    return ' '.join(p.strip() for p in phrases if p.strip() and not OBSOLETE.search(p)).strip()


GUIDES = {
    # ---------- ❓ questions ----------
    'questions': {
        'icone': 'question',
        'fr': ("Une question ? Pose-la ici !",
               "{chercher} **Avant de demander**, jette un œil à {mapcode} (code de la map et comment jouer) et aux salons d'annonces : la réponse y est peut-être déjà.\n"
               "{puce} {help} montre tout ce que le bot peut faire, {mapcode_cmd} te donne le code de la map.\n"
               "{ecrire} **Sois précis** : ta plateforme, ce que tu as essayé, une capture si besoin.\n"
               "{modo} La communauté et le staff répondent dès que possible. Pas besoin de mentionner le staff ni d'envoyer des MP.\n"
               "{bug} Un bug ? Poste-le plutôt dans {bugs}.\n"
               "{idee} Une idée ? Direction {suggestions}.\n"
               "{alerte} Un problème avec un membre ? Utilise {report} : seuls les modérateurs le verront."),
        'en': ("Got a question? Ask it here!",
               "{chercher} **Before asking**, take a look at {mapcode} (map code and how to play) and the announcement channels: the answer may already be there.\n"
               "{puce} {help} shows everything the bot can do, {mapcode_cmd} gives you the map code.\n"
               "{ecrire} **Be specific**: your platform, what you tried, a screenshot if needed.\n"
               "{modo} The community and the staff answer as soon as they can. No need to ping the staff or send DMs.\n"
               "{bug} A bug? Post it in {bugs} instead.\n"
               "{idee} An idea? Head to {suggestions}.\n"
               "{alerte} A problem with a member? Use {report}: only the moderators will see it."),
        'es': ("¿Tienes una pregunta? ¡Hazla aquí!",
               "{chercher} **Antes de preguntar**, echa un vistazo a {mapcode} (código del mapa y cómo jugar) y a los canales de anuncios: puede que la respuesta ya esté ahí.\n"
               "{puce} {help} muestra todo lo que puede hacer el bot y {mapcode_cmd} te da el código del mapa.\n"
               "{ecrire} **Sé preciso**: tu plataforma, lo que intentaste y una captura si hace falta.\n"
               "{modo} La comunidad y el staff responden en cuanto pueden. No hace falta mencionar al staff ni enviar MD.\n"
               "{bug} ¿Un error? Publícalo mejor en {bugs}.\n"
               "{idee} ¿Una idea? Ve a {suggestions}.\n"
               "{alerte} ¿Un problema con un miembro? Usa {report}: solo lo verán los moderadores."),
        'ar': ("عندك سؤال؟ اطرحه هنا!",
               "{chercher} **قبل أن تسأل**، ألقِ نظرة على {mapcode} (كود الماب وطريقة اللعب) وعلى قنوات الإعلانات: قد تجد الجواب هناك.\n"
               "{puce} الأمر {help} يعرض كل ما يستطيع البوت فعله، والأمر {mapcode_cmd} يعطيك كود الماب.\n"
               "{ecrire} **كن دقيقاً**: اذكر منصتك، وما الذي جربته، وأرفق صورة إذا لزم الأمر.\n"
               "{modo} يجيب أعضاء المجتمع وفريق الإدارة في أقرب وقت ممكن. لا داعي لعمل منشن للفريق أو إرسال رسائل خاصة.\n"
               "{bug} وجدت خطأً؟ انشره في {bugs}.\n"
               "{idee} عندك فكرة؟ توجّه إلى {suggestions}.\n"
               "{alerte} مشكلة مع أحد الأعضاء؟ استخدم {report}: لن يراه إلا المشرفون."),
    },
    # ---------- 🎬 clips ----------
    'clips': {
        'icone': 'clip',
        'fr': ("Partage tes meilleurs moments !",
               "{etincelles} Clutchs, actions de fou, fails drôles sur **{nom}** : tout est bienvenu.\n"
               "{clip} Envoie ta vidéo directement ou un lien (YouTube, TikTok, Twitch, Medal…).\n"
               "{ecrire} Ajoute une petite description : ce qui se passe, ton pseudo en jeu.\n"
               "{credit} Le clip de quelqu'un d'autre ? Crédite son auteur.\n"
               "{alerte} Pas de contenu choquant, pas de triche.\n\n"
               "{champion} Réagis aux clips que tu aimes !"),
        'en': ("Share your best moments!",
               "{etincelles} Clutches, crazy plays, funny fails on **{nom}**: everything is welcome.\n"
               "{clip} Upload your video or share a link (YouTube, TikTok, Twitch, Medal…).\n"
               "{ecrire} Add a short description: what happens, your in-game name.\n"
               "{credit} Someone else's clip? Credit its creator.\n"
               "{alerte} No shocking content, no cheating.\n\n"
               "{champion} React to the clips you like!"),
        'es': ("¡Comparte tus mejores momentos!",
               "{etincelles} Clutchs, jugadas locas, fails graciosos en **{nom}**: todo es bienvenido.\n"
               "{clip} Sube tu vídeo o comparte un enlace (YouTube, TikTok, Twitch, Medal…).\n"
               "{ecrire} Añade una breve descripción: qué pasa y tu nombre en el juego.\n"
               "{credit} ¿Es el clip de otra persona? Menciona a su autor.\n"
               "{alerte} Nada de contenido impactante ni de trampas.\n\n"
               "{champion} ¡Reacciona a los clips que te gusten!"),
        'ar': ("شارك أفضل لحظاتك!",
               "{etincelles} لقطات كلاتش، حركات مجنونة، أخطاء مضحكة في **{nom}**: كل شيء مرحّب به.\n"
               "{clip} ارفع الفيديو مباشرة أو شارك رابطاً (YouTube، TikTok، Twitch، Medal…).\n"
               "{ecrire} أضف وصفاً قصيراً: ماذا يحدث، واسمك في اللعبة.\n"
               "{credit} المقطع لشخص آخر؟ اذكر صاحبه.\n"
               "{alerte} ممنوع المحتوى الصادم وممنوع الغش.\n\n"
               "{champion} تفاعل مع المقاطع التي تعجبك!"),
    },
    # ---------- 📸 média ----------
    'media': {
        'icone': 'etincelles',
        'fr': ("Images, vidéos et créations",
               "{acceptee} Screenshots, fan-arts, montages, memes autour de **{nom}**.\n"
               "{credit} Ce n'est pas ta création ? Crédite son auteur.\n"
               "{clip} Tes clips de gameplay vont plutôt dans {clips}.\n"
               "{alerte} Rien de NSFW, de choquant ou de violent."),
        'en': ("Pictures, videos and creations",
               "{acceptee} Screenshots, fan art, edits, memes about **{nom}**.\n"
               "{credit} Not your own creation? Credit its creator.\n"
               "{clip} Gameplay clips go in {clips}.\n"
               "{alerte} Nothing NSFW, shocking or violent."),
        'es': ("Imágenes, vídeos y creaciones",
               "{acceptee} Capturas, fan art, edits y memes sobre **{nom}**.\n"
               "{credit} ¿No es tu creación? Menciona a su autor.\n"
               "{clip} Los clips de gameplay van en {clips}.\n"
               "{alerte} Nada NSFW, impactante ni violento."),
        'ar': ("صور وفيديوهات وإبداعات",
               "{acceptee} لقطات شاشة، رسومات المعجبين، مونتاجات، وميمز عن **{nom}**.\n"
               "{credit} ليست من إبداعك؟ اذكر صاحبها.\n"
               "{clip} مقاطع اللعب تُنشر في قناة {clips}\n"
               "{alerte} ممنوع أي محتوى غير لائق أو صادم أو عنيف."),
    },
    # ---------- 🤝 cherche-mate (seul /lfg y est accepté) ----------
    'mates': {
        'icone': 'equipe',
        'fr': ("Trouve tes mates ici !",
               "Ce salon marche uniquement avec {lfg} : les autres messages sont supprimés automatiquement.\n\n"
               "**1.** {micro} Rejoins un vocal (par exemple dans **{vocaux}**) si tu veux que tes mates te rejoignent directement.\n"
               "**2.** {eclair} Tape {lfg} : `players` = le nombre de mates qu'il te faut (1 à 9), `note` = mode, niveau, micro, dispo… (facultatif).\n"
               "**3.** {acceptee} Le bot poste ta carte avec ta plateforme et ta région (choisies dans {roles}), ton rang et ton vocal. "
               "Les joueurs cliquent sur **Join** pour rejoindre ton équipe.\n"
               "**4.** {gg} Quand l'équipe est complète, tout le monde est mentionné. Ta recherche se ferme toute seule au bout d'1 heure, ou avec **Close**.\n\n"
               "{puce} Une seule recherche à la fois : une nouvelle remplace l'ancienne.\n"
               "{attention} Ne partage jamais ton mot de passe ni tes infos perso. Pas de vente ni d'échange de comptes."),
        'en': ("Find your mates here!",
               "This channel only works with {lfg}: other messages are deleted automatically.\n\n"
               "**1.** {micro} Join a voice channel (for example in **{vocaux}**) if you want your mates to hop in with you right away.\n"
               "**2.** {eclair} Type {lfg}: `players` = how many mates you need (1 to 9), `note` = mode, level, mic, availability… (optional).\n"
               "**3.** {acceptee} The bot posts your card with your platform and region (picked in {roles}), your rank and your voice channel. "
               "Players click **Join** to join your team.\n"
               "**4.** {gg} When the team is full, everyone gets pinged. Your search closes by itself after 1 hour, or with **Close**.\n\n"
               "{puce} One search at a time: a new one replaces the old one.\n"
               "{attention} Never share your password or personal info. No account selling or trading."),
        'es': ("¡Encuentra a tus compañeros aquí!",
               "Este canal solo funciona con {lfg}: los demás mensajes se borran automáticamente.\n\n"
               "**1.** {micro} Entra en un canal de voz (por ejemplo en **{vocaux}**) si quieres que tus compañeros se unan contigo directamente.\n"
               "**2.** {eclair} Escribe {lfg}: `players` = cuántos compañeros necesitas (de 1 a 9), `note` = modo, nivel, micro, disponibilidad… (opcional).\n"
               "**3.** {acceptee} El bot publica tu tarjeta con tu plataforma y tu región (elegidas en {roles}), tu rango y tu canal de voz. "
               "Los jugadores pulsan **Join** para unirse a tu equipo.\n"
               "**4.** {gg} Cuando el equipo está completo, se menciona a todos. Tu búsqueda se cierra sola al cabo de 1 hora, o con **Close**.\n\n"
               "{puce} Una búsqueda a la vez: una nueva reemplaza a la anterior.\n"
               "{attention} Nunca compartas tu contraseña ni tus datos personales. Nada de venta ni intercambio de cuentas."),
        'ar': ("ابحث عن زملائك هنا!",
               "هذه القناة تعمل فقط مع الأمر {lfg}: تُحذف الرسائل الأخرى تلقائياً.\n\n"
               "**1.** {micro} ادخل إلى قناة صوتية (مثلاً في **{vocaux}**) إذا أردت أن ينضم إليك زملاؤك مباشرة.\n"
               "**2.** {eclair} اكتب {lfg}: الخيار `players` = عدد الزملاء الذين تحتاجهم (من 1 إلى 9)، والخيار `note` = الطور، المستوى، المايك، أوقات التواجد… (اختياري).\n"
               "**3.** {acceptee} ينشر البوت بطاقتك مع منصتك ومنطقتك (اخترهما في {roles})، ورتبتك، وقناتك الصوتية. "
               "يضغط اللاعبون على **Join** للانضمام إلى فريقك.\n"
               "**4.** {gg} عندما يكتمل الفريق، يتم عمل منشن للجميع. يُغلق بحثك تلقائياً بعد ساعة واحدة، أو بالضغط على **Close**.\n\n"
               "{puce} بحث واحد فقط في كل مرة: البحث الجديد يحلّ محلّ القديم.\n"
               "{attention} لا تشارك كلمة المرور أو معلوماتك الشخصية أبداً. ممنوع بيع الحسابات أو تبادلها."),
    },
    # ---------- 💡 forum suggestions ----------
    'suggestions': {
        'icone': 'idee',
        'fr': ("Comment proposer une idée",
               "**{idee} Une idée pour {nom} ? Propose-la ici !**\n\n"
               "**Avant de poster**\n"
               "{chercher} Regarde si l'idée existe déjà : si oui, vote {vote_pour} dessus au lieu de la reposter.\n"
               "{puce} Une seule idée par publication.\n\n"
               "**Comment faire**\n"
               "**1.** Crée une nouvelle publication (bouton en haut du forum).\n"
               "**2.** Mets un titre court et clair (ex. : *Ajouter un mode 1v1*).\n"
               "**3.** Remplis ce modèle :\n"
               "> **L'idée :**\n> **Pourquoi :**\n> **Détails (facultatif) :** image, exemple, schéma…\n\n"
               "{vote_pour} {vote_contre} Vote sur le premier message de chaque publication : les idées les plus soutenues sont étudiées en premier.\n"
               "{modo} Les modérateurs mettent le statut à jour : {sablier} **Planned** (prévue) · {acceptee} **Done** (faite) · "
               "{refusee} **Refused** (refusée). Tu es prévenu dans ta publication.",
               "Une idée par publication, avec un titre clair. Cherche d'abord si elle existe déjà et vote pour celles que tu aimes. "
               "Les modérateurs mettent à jour le statut : Planned (prévue), Done (faite), Refused (refusée)."),
        'en': ("How to suggest an idea",
               "**{idee} Got an idea for {nom}? Share it here!**\n\n"
               "**Before posting**\n"
               "{chercher} Check if someone already suggested it: if so, vote {vote_pour} on it instead of posting it again.\n"
               "{puce} One idea per post.\n\n"
               "**How to post**\n"
               "**1.** Click **New Post** at the top of the forum.\n"
               "**2.** Use a short, clear title (e.g. *Add a 1v1 mode*).\n"
               "**3.** Fill in this template:\n"
               "> **The idea:**\n> **Why:**\n> **Details (optional):** image, example, sketch…\n\n"
               "{vote_pour} {vote_contre} Vote on the first message of each post: the most supported ideas are looked at first.\n"
               "{modo} Moderators update the status: {sablier} **Planned** · {acceptee} **Done** · {refusee} **Refused**. "
               "You get notified in your post.",
               "One idea per post, with a clear title. Check first if it already exists and vote for the ones you like. "
               "Moderators update the status: Planned, Done, Refused."),
        'es': ("Cómo proponer una idea",
               "**{idee} ¿Tienes una idea para {nom}? ¡Compártela aquí!**\n\n"
               "**Antes de publicar**\n"
               "{chercher} Mira si alguien ya la propuso: si es así, vota {vote_pour} en ella en lugar de publicarla otra vez.\n"
               "{puce} Una sola idea por publicación.\n\n"
               "**Cómo publicar**\n"
               "**1.** Crea una nueva publicación (botón en la parte superior del foro).\n"
               "**2.** Pon un título corto y claro (ej.: *Añadir un modo 1v1*).\n"
               "**3.** Rellena esta plantilla:\n"
               "> **La idea:**\n> **Por qué:**\n> **Detalles (opcional):** imagen, ejemplo, esquema…\n\n"
               "{vote_pour} {vote_contre} Vota en el primer mensaje de cada publicación: las ideas con más apoyo se estudian primero.\n"
               "{modo} Los moderadores actualizan el estado: {sablier} **Planned** (prevista) · {acceptee} **Done** (hecha) · "
               "{refusee} **Refused** (rechazada). Recibes un aviso en tu publicación.",
               "Una idea por publicación, con un título claro. Mira primero si ya existe y vota las que te gusten. "
               "Los moderadores actualizan el estado: Planned (prevista), Done (hecha), Refused (rechazada)."),
        'ar': ("كيف تقترح فكرة",
               "**{idee} عندك فكرة؟ شاركها هنا!**\n\n"
               "**قبل النشر**\n"
               "{chercher} تأكد أن أحداً لم يقترحها من قبل: إذا وجدتها، صوّت لها بـ {vote_pour} بدلاً من نشرها مرة أخرى.\n"
               "{puce} فكرة واحدة فقط في كل منشور.\n\n"
               "**طريقة النشر**\n"
               "**1.** أنشئ منشوراً جديداً (الزر في أعلى المنتدى).\n"
               "**2.** اكتب عنواناً قصيراً وواضحاً (مثال: *إضافة طور 1v1*).\n"
               "**3.** املأ هذا النموذج:\n"
               "> **الفكرة:**\n> **السبب:**\n> **تفاصيل (اختياري):** صورة، مثال، رسم…\n\n"
               "{vote_pour} {vote_contre} صوّت على الرسالة الأولى في كل منشور: الأفكار الأكثر دعماً تُدرس أولاً.\n"
               "{modo} يحدّث المشرفون الحالة: {sablier} **Planned** (مخطط لها) · {acceptee} **Done** (تم تنفيذها) · "
               "{refusee} **Refused** (مرفوضة). يصلك إشعار في منشورك.",
               "فكرة واحدة في كل منشور، بعنوان واضح. تأكد أولاً أنها غير موجودة، وصوّت للأفكار التي تعجبك. "
               "يحدّث المشرفون الحالة: Planned (مخطط لها)، Done (تم تنفيذها)، Refused (مرفوضة)."),
    },
    # ---------- 🐛 forum bugs ----------
    'bugs': {
        'icone': 'bug',
        'fr': ("Comment signaler un bug",
               "**{bug} Tu as trouvé un bug sur {nom} ? Aide-nous à le corriger !**\n\n"
               "**Avant de poster**\n"
               "{chercher} Regarde si le bug a déjà été signalé : si oui, réponds dans sa publication (ça nous montre qu'il touche plusieurs joueurs).\n"
               "{puce} Un seul bug par publication.\n\n"
               "**Modèle à copier**\n"
               "> **Ce qui se passe :**\n> **Ce qui devrait se passer :**\n> **Comment le reproduire :** 1. … 2. … 3. …\n"
               "> **Plateforme :** PC / PS5 / PS4 / Xbox / Switch / Mobile\n> **Région :**\n> **Date et heure :**\n"
               "> **Capture ou clip :** (le plus utile !)\n\n"
               "{alerte} Un bug qui permet de tricher (glitch, exploit) ? Ne le poste pas en public : signale-le en privé à un modérateur.\n"
               "{modo} Les modérateurs mettent le statut à jour : {bug} **Confirmed** (confirmé) · {acceptee} **Fixed** (corrigé) · "
               "{refusee} **Not a bug** (pas un bug). Tu es prévenu dans ta publication.",
               "Un bug par publication. Dis ce qui se passe, comment le reproduire et ta plateforme, et ajoute une capture ou un clip. "
               "Un bug qui permet de tricher se signale en privé à un modérateur."),
        'en': ("How to report a bug",
               "**{bug} Found a bug on {nom}? Help us fix it!**\n\n"
               "**Before posting**\n"
               "{chercher} Check if the bug was already reported: if so, reply in that post (it shows us it affects several players).\n"
               "{puce} One bug per post.\n\n"
               "**Template to copy**\n"
               "> **What happens:**\n> **What should happen:**\n> **How to reproduce it:** 1. … 2. … 3. …\n"
               "> **Platform:** PC / PS5 / PS4 / Xbox / Switch / Mobile\n> **Region:**\n> **Date and time:**\n"
               "> **Screenshot or clip:** (the most helpful part!)\n\n"
               "{alerte} A bug that lets people cheat (glitch, exploit)? Don't post it publicly: report it privately to a moderator.\n"
               "{modo} Moderators update the status: {bug} **Confirmed** · {acceptee} **Fixed** · {refusee} **Not a bug**. "
               "You get notified in your post.",
               "One bug per post. Say what happens, how to reproduce it and your platform, and add a screenshot or a clip. "
               "Report bugs that allow cheating privately to a moderator."),
        'es': ("Cómo reportar un error",
               "**{bug} ¿Encontraste un error en {nom}? ¡Ayúdanos a corregirlo!**\n\n"
               "**Antes de publicar**\n"
               "{chercher} Mira si el error ya fue reportado: si es así, responde en esa publicación (así vemos que afecta a varios jugadores).\n"
               "{puce} Un solo error por publicación.\n\n"
               "**Plantilla para copiar**\n"
               "> **Qué pasa:**\n> **Qué debería pasar:**\n> **Cómo reproducirlo:** 1. … 2. … 3. …\n"
               "> **Plataforma:** PC / PS5 / PS4 / Xbox / Switch / Móvil\n> **Región:**\n> **Fecha y hora:**\n"
               "> **Captura o clip:** (¡lo más útil!)\n\n"
               "{alerte} ¿Un error que permite hacer trampa (glitch, exploit)? No lo publiques: repórtalo en privado a un moderador.\n"
               "{modo} Los moderadores actualizan el estado: {bug} **Confirmed** (confirmado) · {acceptee} **Fixed** (corregido) · "
               "{refusee} **Not a bug** (no es un error). Recibes un aviso en tu publicación.",
               "Un error por publicación. Di qué pasa, cómo reproducirlo y tu plataforma, y añade una captura o un clip. "
               "Los errores que permiten hacer trampa se reportan en privado a un moderador."),
        'ar': ("كيف تبلّغ عن خطأ",
               "**{bug} وجدت خطأ؟ ساعدنا على إصلاحه!**\n\n"
               "**قبل النشر**\n"
               "{chercher} تأكد أن الخطأ لم يُبلَّغ عنه من قبل: إذا وجدته، ردّ في منشوره (هذا يبيّن لنا أنه يؤثر على عدة لاعبين).\n"
               "{puce} خطأ واحد فقط في كل منشور.\n\n"
               "**نموذج للنسخ**\n"
               "> **ما الذي يحدث:**\n> **ما الذي يجب أن يحدث:**\n> **كيف تعيد حدوثه:** 1. … 2. … 3. …\n"
               "> **المنصة:** PC / PS5 / PS4 / Xbox / Switch / Mobile\n> **المنطقة:**\n> **التاريخ والوقت:**\n"
               "> **صورة أو مقطع:** (الأكثر فائدة!)\n\n"
               "{alerte} خطأ يسمح بالغش (glitch أو ثغرة)؟ لا تنشره علناً: أبلغ عنه أحد المشرفين في رسالة خاصة.\n"
               "{modo} يحدّث المشرفون الحالة: {bug} **Confirmed** (مؤكد) · {acceptee} **Fixed** (تم الإصلاح) · "
               "{refusee} **Not a bug** (ليس خطأ). يصلك إشعار في منشورك.",
               "خطأ واحد في كل منشور. اذكر ما يحدث، وكيف تعيد حدوثه، ومنصتك، وأضف صورة أو مقطعاً. "
               "الأخطاء التي تسمح بالغش يُبلَّغ عنها أحد المشرفين في رسالة خاصة."),
    },
}
LANGUES = ('fr', 'en', 'es', 'ar')
assert all(all(l in g for l in LANGUES) for g in GUIDES.values())


class Epingles:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock

    @property
    def d(self):
        return self.stock.d['messages'].setdefault('epingles', {})

    def valeurs(self, guild, langue):
        c = self.config
        s = c['salons']
        v = {k: emoji(guild, k) for k in EMOJIS}

        def salon_global(cle):
            x = trouver_salon(guild, s[cle], exact=True) or trouver_salon(guild, s[cle])
            return x.mention if x else f'#{s[cle]}'

        def salon_langue(cle):
            x = salons_langue(guild, cle, c).get(langue)
            return x.mention if x else f"#{c['salonsLangue'][cle][0]}"

        roles = trouver_salon(guild, s['roles'], exact=True)
        cmd = lambda nom: commande(self.bot, nom)  # noqa: E731
        v.update(nom=c['nom'], mapcode=salon_global('mapcode'), bugs=salon_langue('bugs'),
                 suggestions=salon_langue('suggestions'), clips=salon_langue('clips'), roles=roles.mention if roles else '<id:customize>',
                 vocaux=c['vocaux']['categorie'], help=cmd('help'), mapcode_cmd=cmd('mapcode'), report=cmd('report'), lfg=cmd('lfg'))
        return v

    def texte(self, guild, cle, langue):
        """(titre, texte, consignes ou None) dans une langue, émojis et salons remplis."""
        titre, texte, *consignes = GUIDES[cle][langue]
        return titre, rtl(texte.format(**self.valeurs(guild, langue)), langue), (rtl(consignes[0], langue) if consignes else None)

    # ---------- /setup ----------
    async def installer(self, guild):
        lignes = []
        for cle in GUIDES:
            salons = salons_langue(guild, cle, self.config)
            if not salons:
                lignes.append(f"{emoji(guild, 'attention')} Pinned guide « {cle} »: no channel found")
                continue
            faits = []
            for langue, salon in sorted(salons.items(), key=lambda x: LANGUES.index(x[0]) if x[0] in LANGUES else 9):
                if langue not in GUIDES[cle]:
                    continue
                try:
                    if isinstance(salon, discord.ForumChannel):
                        quoi = await self.forum(guild, salon, cle, langue)
                    else:
                        quoi = await self.salon_texte(guild, salon, cle, langue)
                except discord.Forbidden:
                    quoi = 'no permission'
                except discord.HTTPException as erreur:
                    log.warning('Épinglés : %s (%s) impossible : %s', cle, langue, erreur)
                    quoi = f'error ({erreur.status})'
                faits.append(f"{salon.mention} {quoi}")
            ok = all(f.endswith(('posted', 'updated')) for f in faits)
            lignes.append(f"{emoji(guild, 'accepter' if ok else 'attention')} Pinned guide « {cle} »: " + ', '.join(faits))
        ligne = await self.nettoyer(guild)
        if ligne:
            lignes.append(ligne)
        return lignes

    async def nettoyer(self, guild):
        """Salons clips et média : supprime les messages épinglés et les bouts de description qui parlent du clip de la
        semaine ou du hall of fame (anciennes versions du guide, ou messages collés à la main)."""
        messages = sujets = 0
        erreurs = []
        for cle in NETTOYES:
            for salon in salons_langue(guild, cle, self.config).values():
                if not isinstance(salon, discord.TextChannel):
                    continue
                try:
                    if salon.topic and OBSOLETE.search(salon.topic):
                        await salon.edit(topic=sans_obsolete(salon.topic) or None, reason='Clip of the week and hall of fame removed')
                        sujets += 1
                    async for m in salon.pins(limit=None):
                        if OBSOLETE.search(texte_message(m)):
                            await m.delete()
                            messages += 1
                except discord.HTTPException as erreur:
                    log.warning('Nettoyage de %s impossible : %s', salon, erreur)
                    erreurs.append(salon.mention)
        if not (messages or sujets or erreurs):
            return None
        quoi = [f'{messages} old pinned message{"s" * (messages > 1)} deleted'] if messages else []
        quoi += [f'{sujets} channel description{"s" * (sujets > 1)} cleaned'] if sujets else []
        quoi += [f'could not check {", ".join(erreurs)}'] if erreurs else []
        return f"{emoji(guild, 'attention' if erreurs else 'accepter')} Clip of the week / hall of fame: " + ', '.join(quoi)

    async def salon_texte(self, guild, salon, cle, langue):
        titre, texte, _ = self.texte(guild, cle, langue)
        embed = discord.Embed(title=rtl(f"{emoji(guild, GUIDES[cle]['icone'])} {titre}", langue), description=texte, color=self.config['couleur'])
        k = f'{cle}:{langue}'
        place = self.d.get(k)
        if place and place.get('salon') == salon.id:
            try:
                await salon.get_partial_message(place['message']).edit(embed=embed)
                return 'updated'
            except discord.NotFound:
                pass
        message = await salon.send(embed=embed)
        self.d[k] = {'salon': salon.id, 'message': message.id}
        self.stock.sauver()
        try:
            await message.pin(reason='Pinned guide')
        except discord.HTTPException:
            return 'posted (not pinned: the bot needs Pin Messages)'
        return 'posted'

    async def fil(self, guild, ident):
        fil = guild.get_thread(ident)
        if fil is None:
            try:
                fil = await guild.fetch_channel(ident)
            except discord.HTTPException:
                return None
        return fil if isinstance(fil, discord.Thread) else None

    async def forum(self, guild, forum, cle, langue):
        titre, texte, consignes = self.texte(guild, cle, langue)
        nom = f"📌 {titre}"[:100]
        if consignes and forum.topic != consignes:
            await forum.edit(topic=consignes, reason='Forum guidelines')
        k = f'{cle}:{langue}'
        place = self.d.get(k)
        fil = await self.fil(guild, place['fil']) if place and place.get('salon') == forum.id else None
        if fil is not None:
            if fil.archived:
                await fil.edit(archived=False)
            await fil.get_partial_message(fil.id).edit(content=texte)
            if fil.name != nom or not fil.flags.pinned or not fil.locked:
                await fil.edit(name=nom, pinned=True, locked=True)
            return 'updated'
        try:
            nouveau = await forum.create_thread(name=nom, content=texte, reason='Pinned guide')
        except discord.HTTPException as erreur:
            # Forum qui exige un tag : on met le premier
            if erreur.code != 40067 or not forum.available_tags:
                raise
            nouveau = await forum.create_thread(name=nom, content=texte, applied_tags=[forum.available_tags[0]], reason='Pinned guide')
        fil = nouveau.thread
        self.d[k] = {'salon': forum.id, 'fil': fil.id}
        self.stock.sauver()
        try:
            await fil.edit(pinned=True, locked=True)
        except discord.HTTPException:
            return 'posted (not pinned: the bot needs Manage Threads)'
        return 'posted'
