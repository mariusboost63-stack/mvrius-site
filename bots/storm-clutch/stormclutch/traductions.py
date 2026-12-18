"""Messages publics en 4 langues (EN, FR, ES, AR) et bouton Translate.

Chaque message public du bot (règles du concours, envoi du rang, code de la map, hall of fame, devenir modo, bienvenue)
a un bouton Translate : il affiche en privé le message dans la langue de la personne (sinon « Pick your language »),
avec 4 boutons drapeau pour changer de langue.
Le message posté dans le salon utilise le même texte, en anglais (en français pour devenir modo).
"""
import discord

from .outils import code_map, emoji, emoji_bouton, emoji_rang, mention_salon, trouver_salon
from .visibilite import langue_categorie

NOMS = {'en': ('🇬🇧', 'English'), 'fr': ('🇫🇷', 'Français'), 'es': ('🇪🇸', 'Español'), 'ar': ('🇦🇪', 'العربية')}
EMOJIS = ('puce', 'modo', 'alerte', 'sablier', 'etincelles', 'carte', 'clip', 'soumettre', 'acceptee', 'idee', 'fleche', 'eclair',
          'copier', 'chercher', 'regles', 'roles', 'champion', 'trophee')

TEXTES = {
    # ---------- #contest-rules ----------
    'concours': {
        'en': ('{regles} Contest rules',
               "Climb the **{nom}** leaderboard by submitting your rank. A moderator checks every submission before it counts.\n\n"
               "{puce} **Your own account only.** Submit your own rank, from your own account. No account sharing, no boosting.\n"
               "{puce} **Real, unedited screenshots.** Taken in front of the map's **Statistics** panel, uncropped, with your username clearly visible.\n"
               "{puce} **One submission at a time.** A new submission replaces your pending one. Your latest approved rank is the one shown.\n"
               "{modo} **Moderators have the final say.** They can refuse a submission or ask for a video if something looks off.\n"
               "{alerte} **Fair play.** Cheating, exploits or fake submissions = removed from the leaderboard and banned from contests.\n"
               "{sablier} **Seasons.** The leaderboard resets at the end of each season. The podium stays in {pantheon} forever."
               "{recompenses}"),
        'fr': ('{regles} Règles du concours',
               "Grimpe dans le classement de **{nom}** en envoyant ton rang. Un modérateur vérifie chaque envoi avant qu'il compte.\n\n"
               "{puce} **Ton compte uniquement.** Envoie ton propre rang, depuis ton propre compte. Pas de partage de compte, pas de boosting.\n"
               "{puce} **Des captures réelles, non retouchées.** Prises devant le panneau **Statistiques** de la map, sans recadrage, avec ton pseudo bien visible.\n"
               "{puce} **Un envoi à la fois.** Un nouvel envoi remplace celui qui attend encore. C'est ton dernier rang validé qui s'affiche.\n"
               "{modo} **Les modérateurs ont le dernier mot.** Ils peuvent refuser un envoi ou demander une vidéo si quelque chose cloche.\n"
               "{alerte} **Fair-play.** Triche, exploits ou faux envois = retrait du classement et exclusion des concours.\n"
               "{sablier} **Saisons.** Le classement repart à zéro à la fin de chaque saison. Le podium reste pour toujours dans {pantheon}."
               "{recompenses}"),
        'es': ('{regles} Reglas del concurso',
               "Sube en la clasificación de **{nom}** enviando tu rango. Un moderador revisa cada envío antes de que cuente.\n\n"
               "{puce} **Solo tu propia cuenta.** Envía tu propio rango, desde tu propia cuenta. Nada de compartir cuentas ni de boosting.\n"
               "{puce} **Capturas reales y sin editar.** Tomadas frente al panel de **Estadísticas** del mapa, sin recortar y con tu nombre de usuario bien visible.\n"
               "{puce} **Un envío a la vez.** Un envío nuevo reemplaza al que está pendiente. Se muestra tu último rango aprobado.\n"
               "{modo} **Los moderadores tienen la última palabra.** Pueden rechazar un envío o pedir un vídeo si algo no cuadra.\n"
               "{alerte} **Juego limpio.** Trampas, exploits o envíos falsos = fuera de la clasificación y sin acceso a los concursos.\n"
               "{sablier} **Temporadas.** La clasificación se reinicia al final de cada temporada. El podio se queda para siempre en {pantheon}."
               "{recompenses}"),
        'ar': ('{regles} قواعد المسابقة',
               "اصعد في ترتيب **{nom}** بإرسال رتبتك. يراجع أحد المشرفين كل مشاركة قبل احتسابها.\n\n"
               "{puce} **حسابك فقط.** أرسل رتبتك أنت ومن حسابك أنت. ممنوع مشاركة الحسابات، وممنوع أن يرفع لك شخص آخر رتبتك (boosting).\n"
               "{puce} **لقطات شاشة حقيقية وغير معدّلة.** ملتقطة أمام لوحة **الإحصائيات** في الماب، من دون قصّ، ويظهر فيها اسم المستخدم الخاص بك بوضوح.\n"
               "{puce} **مشاركة واحدة في كل مرة.** المشاركة الجديدة تحلّ محلّ المشاركة التي لا تزال قيد المراجعة. تظهر آخر رتبة تمت الموافقة عليها.\n"
               "{modo} **الكلمة الأخيرة للمشرفين.** يمكنهم رفض أي مشاركة أو طلب فيديو إذا بدا لهم شيء غير طبيعي.\n"
               "{alerte} **اللعب النظيف.** الغش أو استغلال الثغرات أو المشاركات المزيّفة = الحذف من الترتيب والمنع من المسابقات.\n"
               "{sablier} **المواسم.** يبدأ الترتيب من جديد في نهاية كل موسم، ويبقى أصحاب المراكز الثلاثة الأولى مسجّلين إلى الأبد في {pantheon}."
               "{recompenses}"),
    },
    # ---------- #submit-rank (ancien #how-to-submit inclus) ----------
    'soumettre': {
        'en': ('{soumettre} Submit your rank',
               "**1.** {carte} Play **{nom}**: search {chercher} `NBZ` or the code `{code}`.\n"
               "**2.** {clip} Take a screenshot in front of the map's **Statistics** panel, with your username visible.\n"
               "**3.** {soumettre} Click **Submit my rank** below (or type `/submit`), pick your rank, add your {score} and attach the screenshot.\n"
               "**4.** {modo} A moderator checks it. Your submission shows up here during the review, and you get a DM with the result.\n"
               "**5.** {acceptee} Once approved, you show up in {classement}{role}.\n\n"
               "{idee} Check your place anytime with **My position** or `/rank`. Read {regles_concours} first {fleche}"),
        'fr': ('{soumettre} Envoie ton rang',
               "**1.** {carte} Joue à **{nom}** : cherche {chercher} `NBZ` ou le code `{code}`.\n"
               "**2.** {clip} Prends une capture d'écran devant le panneau **Statistiques** de la map, avec ton pseudo visible.\n"
               "**3.** {soumettre} Clique sur **Submit my rank** ci-dessous (ou tape `/submit`), choisis ton rang, ajoute ton score et joins la capture.\n"
               "**4.** {modo} Un modérateur la vérifie. Ton envoi s'affiche ici pendant la vérification, et tu reçois le résultat en message privé.\n"
               "**5.** {acceptee} Une fois validé, tu apparais dans {classement}{role}.\n\n"
               "{idee} Vois ta place à tout moment avec **My position** ou `/rank`. Lis d'abord {regles_concours} {fleche}"),
        'es': ('{soumettre} Envía tu rango',
               "**1.** {carte} Juega a **{nom}**: busca {chercher} `NBZ` o el código `{code}`.\n"
               "**2.** {clip} Haz una captura de pantalla frente al panel de **Estadísticas** del mapa, con tu nombre de usuario visible.\n"
               "**3.** {soumettre} Pulsa **Submit my rank** aquí abajo (o escribe `/submit`), elige tu rango, añade tu puntuación y adjunta la captura.\n"
               "**4.** {modo} Un moderador la revisa. Tu envío aparece aquí durante la revisión y recibes el resultado por mensaje privado.\n"
               "**5.** {acceptee} Una vez aprobado, apareces en {classement}{role}.\n\n"
               "{idee} Consulta tu puesto cuando quieras con **My position** o `/rank`. Lee primero {regles_concours} {fleche}"),
        'ar': ('{soumettre} أرسل رتبتك',
               "**1.** {carte} العب **{nom}**: ابحث عن {chercher} `NBZ` أو الكود `{code}`.\n"
               "**2.** {clip} التقط صورة للشاشة أمام لوحة **الإحصائيات** في الماب، بحيث يظهر اسم المستخدم الخاص بك.\n"
               "**3.** {soumettre} اضغط على **Submit my rank** في الأسفل (أو اكتب `/submit`)، واختر رتبتك، وأضف نقاطك، ثم أرفق الصورة.\n"
               "**4.** {modo} يراجعها أحد المشرفين. تظهر مشاركتك هنا أثناء المراجعة، وتصلك النتيجة في رسالة خاصة.\n"
               "**5.** {acceptee} بعد الموافقة، يظهر اسمك في {classement}{role}.\n\n"
               "{idee} اعرف مركزك في أي وقت عبر **My position** أو `/rank`. اقرأ {regles_concours} أولاً {fleche}"),
    },
    # ---------- #map-code ----------
    'mapcode': {
        'en': ('{carte} {nom}',
               "The Fortnite map by **Noblaze**. Jump in, clutch up and climb the leaderboard!\n\n"
               "### {eclair} Map code\n## {chercher} `NBZ`\n**OR**\n## {chercher} `{code}`\n\n"
               "### {fleche} How to play\n"
               "`1` Launch **Fortnite** and open **Discover**.\n"
               "`2` Click the search icon {chercher} and type `NBZ` or paste the code.\n"
               "`3` Press **Play**, take a screenshot in front of the **Statistics** panel (your username visible) and send it in {soumissions} (`/submit`).\n"
               "-# {copier} **Copy the code** sends you the code alone, easy to copy on mobile."),
        'fr': ('{carte} {nom}',
               "La map Fortnite de **Noblaze**. Lance-toi, clutch et grimpe dans le classement !\n\n"
               "### {eclair} Code de la map\n## {chercher} `NBZ`\n**OU**\n## {chercher} `{code}`\n\n"
               "### {fleche} Comment jouer\n"
               "`1` Lance **Fortnite** et ouvre **Découvrir**.\n"
               "`2` Clique sur l'icône de recherche {chercher} et tape `NBZ` ou colle le code.\n"
               "`3` Appuie sur **Jouer**, prends une capture devant le panneau **Statistiques** (pseudo visible) et envoie-la dans {soumissions} (`/submit`).\n"
               "-# {copier} **Copy the code** t'envoie le code seul, facile à copier sur mobile."),
        'es': ('{carte} {nom}',
               "El mapa de Fortnite de **Noblaze**. ¡Entra, haz clutch y sube en la clasificación!\n\n"
               "### {eclair} Código del mapa\n## {chercher} `NBZ`\n**O**\n## {chercher} `{code}`\n\n"
               "### {fleche} Cómo jugar\n"
               "`1` Abre **Fortnite** y entra en **Descubrir**.\n"
               "`2` Pulsa el icono de búsqueda {chercher} y escribe `NBZ` o pega el código.\n"
               "`3` Pulsa **Jugar**, haz una captura frente al panel de **Estadísticas** (con tu nombre visible) y envíala en {soumissions} (`/submit`).\n"
               "-# {copier} **Copy the code** te envía solo el código, fácil de copiar en el móvil."),
        'ar': ('{carte} {nom}',
               "ماب فورتنايت من صنع **Noblaze**. ادخل، واحسم المواجهات، واصعد في الترتيب!\n\n"
               "### {eclair} كود الماب\n## {chercher} `NBZ`\n**أو**\n## {chercher} `{code}`\n\n"
               "### {fleche} طريقة اللعب\n"
               "`1` شغّل **Fortnite** وافتح قسم **اكتشف** (Discover).\n"
               "`2` اضغط على أيقونة البحث {chercher} واكتب `NBZ` أو الصق الكود.\n"
               "`3` اضغط على **العب** (Play)، والتقط صورة أمام لوحة **الإحصائيات** (مع ظهور اسمك)، وأرسلها في {soumissions} (`/submit`).\n"
               "-# {copier} زر **Copy the code** يرسل لك الكود وحده لتنسخه بسهولة على الهاتف."),
    },
    # ---------- #hall-of-fame ----------
    'pantheon': {
        'en': ('{champion} Hall of Fame',
               "Every new **#1**, every season podium, the clip of the week and the tournament champions are engraved here.\n"
               "{etincelles} Will you be next? Climb the {classement}."),
        'fr': ('{champion} Panthéon',
               "Chaque nouveau **n° 1**, chaque podium de saison, le clip de la semaine et les champions des tournois sont gravés ici.\n"
               "{etincelles} Le prochain, ce sera toi ? Grimpe dans {classement}."),
        'es': ('{champion} Salón de la Fama',
               "Cada nuevo **n.º 1**, cada podio de temporada, el clip de la semana y los campeones de los torneos quedan grabados aquí.\n"
               "{etincelles} ¿Serás el próximo? Sube en {classement}."),
        'ar': ('{champion} قاعة المشاهير',
               "كل **متصدّر** جديد، وكل منصة تتويج في نهاية الموسم، ومقطع الأسبوع، وأبطال البطولات، يُخلَّدون هنا.\n"
               "{etincelles} هل ستكون التالي؟ اصعد في {classement}."),
    },
    # ---------- #devenir-modo (posté en français) ----------
    'candidature': {
        'fr': ('{modo} Devenir modérateur',
               "Tu veux aider à faire vivre **{nom}** ? L'équipe de modération recrute.\n\n"
               "{puce} Être actif et connaître le serveur\n"
               "{puce} Rester calme, juste et respectueux avec tout le monde\n"
               "{puce} Connaître le règlement par cœur\n\n"
               "{fleche} Clique sur **Postuler** et réponds au formulaire. Tu recevras la réponse en message privé (garde-les ouverts).\n"
               "-# Une seule candidature à la fois · les réponses restent entre toi et le staff"),
        'en': ('{modo} Become a moderator',
               "Want to help **{nom}** grow? The moderation team is recruiting.\n\n"
               "{puce} Be active and know the server well\n"
               "{puce} Stay calm, fair and respectful with everyone\n"
               "{puce} Know the rules by heart\n\n"
               "{fleche} Click **Postuler** (apply) and fill in the form. You'll get the answer by DM (keep your DMs open).\n"
               "-# The form is in French, but you can answer in English. One application at a time · your answers stay between you and the staff"),
        'es': ('{modo} Hazte moderador',
               "¿Quieres ayudar a que **{nom}** crezca? El equipo de moderación está buscando gente.\n\n"
               "{puce} Ser activo y conocer bien el servidor\n"
               "{puce} Mantener la calma y ser justo y respetuoso con todos\n"
               "{puce} Conocer las reglas de memoria\n\n"
               "{fleche} Pulsa **Postuler** (postularse) y rellena el formulario. Recibirás la respuesta por mensaje privado (déjalos abiertos).\n"
               "-# El formulario está en francés, pero puedes responder en español o en inglés. Una sola solicitud a la vez · tus respuestas quedan entre tú y el staff"),
        'ar': ('{modo} كن مشرفاً',
               "تريد المساعدة في تطوير **{nom}**؟ فريق الإشراف يبحث عن أعضاء جدد.\n\n"
               "{puce} أن تكون نشيطاً وتعرف السيرفر جيداً\n"
               "{puce} أن تبقى هادئاً وعادلاً ومحترماً مع الجميع\n"
               "{puce} أن تعرف القوانين جيداً\n\n"
               "{fleche} اضغط على **Postuler** (تقديم الطلب) واملأ الاستمارة. ستصلك الإجابة في رسالة خاصة (اترك رسائلك الخاصة مفتوحة).\n"
               "-# الاستمارة باللغة الفرنسية، لكن يمكنك الإجابة بالعربية أو بالإنجليزية. طلب واحد فقط في كل مرة · تبقى إجاباتك بينك وبين فريق الإدارة"),
    },
    # ---------- #welcome (sous l'image de bienvenue) ----------
    'bienvenue': {
        'en': ('{etincelles} Welcome to {nom}!',
               "{ligne_regles}{roles} Pick your platform, region and notifications in {salon_roles}{ligne_code}"),
        'fr': ('{etincelles} Bienvenue sur {nom} !',
               "{ligne_regles}{roles} Choisis ta plateforme, ta région et tes notifications dans {salon_roles}{ligne_code}"),
        'es': ('{etincelles} ¡Te damos la bienvenida a {nom}!',
               "{ligne_regles}{roles} Elige tu plataforma, tu región y tus notificaciones en {salon_roles}{ligne_code}"),
        'ar': ('{etincelles} أهلاً بك في {nom}!',
               "{ligne_regles}{roles} اختر منصتك ومنطقتك وإشعاراتك في {salon_roles}{ligne_code}"),
    },
}

RECOMPENSES = {
    'en': ("\n\n{etincelles} **Rewards:** an approved {rangs} rank gives you the matching role and access to its private voice.", ' or '),
    'fr': ("\n\n{etincelles} **Récompenses :** un rang {rangs} validé te donne le rôle correspondant et l'accès à son vocal privé.", ' ou '),
    'es': ("\n\n{etincelles} **Recompensas:** un rango {rangs} aprobado te da el rol correspondiente y acceso a su canal de voz privado.", ' o '),
    'ar': ("\n\n{etincelles} **المكافآت:** الحصول على رتبة {rangs} مقبولة يمنحك الدور المطابق لها والوصول إلى قناتها الصوتية الخاصة.", ' أو '),
}
ROLE_RANG = {'en': ' and get your rank role', 'fr': ' et tu reçois le rôle de ton rang', 'es': ' y recibes el rol de tu rango', 'ar': ' وتحصل على دور رتبتك'}
LIGNE_REGLES = {'en': 'Read the rules in', 'fr': 'Lis le règlement dans', 'es': 'Lee las reglas en', 'ar': 'اقرأ القوانين في'}
LIGNE_CODE = {'en': 'Copy the map code in', 'fr': 'Copie le code de la map dans', 'es': 'Copia el código del mapa en', 'ar': 'انسخ كود الماب من'}
DEFAUT = {'candidature': 'fr'}  # langue du message posté (anglais sinon)

assert all(set(t) == set(NOMS) for t in TEXTES.values())


def salon_reglement(bot, guild):
    """Le salon où /rules a été posté, sinon celui qui s'appelle exactement « rules »."""
    place = bot.stock.d['messages'].get('reglement')
    salon = guild.get_channel(place['salon']) if place else None
    return salon or trouver_salon(guild, bot.config['salons']['reglement'], exact=True)


def rendu(bot, guild, cle, langue):
    """(titre, texte) d'un message dans une langue."""
    c = bot.config
    s = c['salons']
    v = {k: emoji(guild, k) for k in EMOJIS}
    v.update(nom=c['nom'], code=code_map(bot) or '????-????-????', pantheon=mention_salon(guild, s['pantheon']),
             classement=mention_salon(guild, s['classement']), soumissions=mention_salon(guild, s['soumissions']),
             regles_concours=mention_salon(guild, s['regles']), score=c['score']['nom'].lower() if langue == 'en' else '',
             recompenses='', role='', ligne_regles='', ligne_code='')
    if cle == 'concours':
        rangs = [r for r in c['rangs'] if r.get('role')]
        if rangs:
            modele, joint = RECOMPENSES[langue]
            v['recompenses'] = modele.format(etincelles=v['etincelles'], rangs=joint.join(f"{emoji_rang(guild, r)} **{r['nom']}**" for r in rangs))
    if cle == 'soumettre' and any(r.get('role') for r in c['rangs']):
        v['role'] = ROLE_RANG[langue]
    if cle == 'bienvenue':
        regles = salon_reglement(bot, guild)
        if regles:
            v['ligne_regles'] = f"{v['regles']} {LIGNE_REGLES[langue]} {regles.mention}\n"
        roles = trouver_salon(guild, s['roles'], exact=True)
        v['salon_roles'] = roles.mention if roles else '<id:customize>'
        code = trouver_salon(guild, s.get('mapcode'), exact=True)
        if code:
            v['ligne_code'] = f"\n{v['carte']} {LIGNE_CODE[langue]} {code.mention}"
    titre, texte = TEXTES[cle][langue]
    return titre.format(**v), texte.format(**v)


def langue_defaut(cle):
    return DEFAUT.get(cle, 'en')


# ---------- Bouton Translate et choix de la langue ----------
def langue_membre(interaction, config):
    """La langue de la personne : la seule catégorie de langue qu'elle voit (sans compter celles ouvertes à tous),
    sinon la langue de son application Discord (Discord n'a pas l'arabe). None si on ne sait pas."""
    guild, membre = interaction.guild, interaction.user
    vues = set()
    if guild is not None and isinstance(membre, discord.Member):
        for cat in guild.categories:
            code = langue_categorie(cat, config)
            salons = cat.channels or [cat]
            if code and not any(x.permissions_for(guild.default_role).view_channel for x in salons) \
                    and any(x.permissions_for(membre).view_channel for x in salons):
                vues.add(code)
    if len(vues) == 1:
        return vues.pop()
    code = str(getattr(interaction, 'locale', '') or '').split('-')[0].lower()
    return code if code in NOMS and (not vues or code in vues) else None


def rangee_langues(fabrique, actuelle):
    """Une rangée de 4 boutons drapeau (la langue affichée en bleu)."""
    return discord.ui.ActionRow(*(fabrique(code, code == actuelle) for code in NOMS))


def entete_choix(guild):
    return discord.ui.TextDisplay(f"### {emoji(guild, 'traduire')} Pick your language")


class BoutonTraduire(discord.ui.Button):
    def __init__(self, cle, guild=None):
        super().__init__(label='Translate', style=discord.ButtonStyle.secondary, emoji=emoji_bouton(guild, 'traduire'), custom_id=f'tr:{cle}')
        self.cle = cle

    async def callback(self, interaction):
        try:
            bot = interaction.client
            langue = langue_membre(interaction, bot.config)
            if langue == langue_defaut(self.cle):
                langue = None  # le message est déjà dans sa langue : on lui propose les autres
            await interaction.response.send_message(view=VueLangue(bot, interaction.guild, self.cle, langue), ephemeral=True)
        except Exception as erreur:  # noqa: BLE001
            from .classement import signaler
            await signaler(interaction, erreur)


class BoutonLangue(discord.ui.DynamicItem[discord.ui.Button], template=r'tr:(?P<cle>[a-z]+):(?P<langue>en|fr|es|ar)'):
    """Bouton drapeau sous la traduction (marche aussi après un redémarrage)."""

    def __init__(self, cle, langue, actuelle=False):
        drapeau, nom = NOMS[langue]
        super().__init__(discord.ui.Button(label=nom, emoji=drapeau, custom_id=f'tr:{cle}:{langue}',
                                           style=discord.ButtonStyle.primary if actuelle else discord.ButtonStyle.secondary))
        self.cle, self.langue = cle, langue

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match['cle'], match['langue'])

    async def callback(self, interaction):
        try:
            if self.cle not in TEXTES:
                return await interaction.response.defer()
            await interaction.response.edit_message(view=VueLangue(interaction.client, interaction.guild, self.cle, self.langue))
        except Exception as erreur:  # noqa: BLE001
            from .classement import signaler
            await signaler(interaction, erreur)


class VueLangue(discord.ui.LayoutView):
    """Réponse privée : le message dans la langue choisie (ou « Pick your language »), et les 4 drapeaux dessous."""

    def __init__(self, bot, guild, cle, langue=None):
        super().__init__(timeout=None)
        if langue:
            titre, texte = rendu(bot, guild, cle, langue)
            elements = [discord.ui.TextDisplay(f"## {titre}\n{texte}"[:3900]), discord.ui.Separator()]
        else:
            elements = [entete_choix(guild)]
        elements.append(rangee_langues(lambda code, actuelle: BoutonLangue(cle, code, actuelle), langue))
        self.add_item(discord.ui.Container(*elements, accent_colour=bot.config['couleur']))


class VueTraductions(discord.ui.View):
    """Enregistrée au démarrage : les boutons Translate marchent après un redémarrage (les drapeaux : BoutonLangue)."""

    def __init__(self):
        super().__init__(timeout=None)
        for cle in TEXTES:
            self.add_item(BoutonTraduire(cle))


def vue(guild, cle):
    """Vue avec le seul bouton Translate."""
    v = discord.ui.View(timeout=None)
    v.add_item(BoutonTraduire(cle, guild))
    return v
