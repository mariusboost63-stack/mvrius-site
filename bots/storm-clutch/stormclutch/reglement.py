"""/rules : le règlement du serveur (Components V2, bannière en haut) et un bouton Translate qui ouvre un choix de langue."""
import time
from pathlib import Path

import discord

from .classement import signaler
from .outils import drapeau, emoji, emoji_bouton, rtl
from .traductions import entete_choix, langue_membre, rangee_langues

BANNIERE = Path(__file__).resolve().parent.parent / 'assets' / 'regles.png'

# Chaque règle : (clé de l'émoji, titre, texte)
TEXTES = {
    'en': {
        'titre': 'Server rules',
        'intro': 'Welcome to the official community of **{nom}**, the Fortnite map by **Noblaze**. Read these rules before you chat or play.',
        'regles': [
            ('coeur', 'Respect everyone', "No insults, harassment, hate speech or discrimination (origin, gender, religion, orientation…). "
                                          "Disagree politely and keep drama out of public channels."),
            ('attention', 'Keep it clean', "No NSFW, gore or shocking content, in messages, names, avatars or statuses. "
                                           "Never share someone's personal info."),
            ('alerte', 'No spam, no ads', 'No flood, walls of caps, mass pings or unsolicited DMs. '
                                          'No self-promotion or server invites without staff approval.'),
            ('eclair', 'Play fair', 'No cheats, macros, exploits or account selling. '
                                    'A fake or edited screenshot on the leaderboard means a permanent ban from it.'),
            ('cadeau', 'No scams', 'No “free V-Bucks”, fake giveaways, phishing links or trading. '
                                   'Staff will never ask for your password or a payment.'),
            ('carte', 'Right channel, right language', 'Each language has its own channels: stick to yours, and use English in shared channels. '
                                                       'Clips, mates, suggestions and bugs go in their own channels.'),
            ('micro', 'Voice chats', 'No screaming, soundboard spam or recording people without their consent. '
                                     'The owner of a voice can kick you.'),
            ('modo', 'Listen to the staff', "Follow the moderators' instructions and don't pretend to be one. "
                                            'Disagree with a sanction? DM a moderator calmly.'),
            ('regles', 'Discord & Epic Games rules', "Follow Discord's Terms of Service and Community Guidelines, and the Epic Games rules. "
                                                     "You must be old enough to use Discord in your country."),
        ],
        'sanctions': '**Sanctions:** warning → timeout → kick → ban, depending on what you did. '
                     'Hate, scams, cheats or NSFW can mean an instant ban.',
        'fin': 'By staying on the server, you accept these rules. Staff may update them at any time. Last update:',
    },
    'fr': {
        'titre': 'Règlement du serveur',
        'intro': 'Bienvenue dans la communauté officielle de **{nom}**, la map Fortnite de **Noblaze**. Lis ce règlement avant de discuter ou de jouer.',
        'regles': [
            ('coeur', 'Respecte tout le monde', "Pas d'insultes, de harcèlement, de propos haineux ni de discrimination (origine, genre, religion, "
                                                "orientation…). Exprime ton désaccord poliment et garde les embrouilles hors des salons publics."),
            ('attention', 'Reste propre', 'Pas de contenu NSFW, gore ou choquant, ni dans les messages, ni dans les pseudos, avatars ou statuts. '
                                          "Ne partage jamais les infos personnelles de quelqu'un."),
            ('alerte', 'Pas de spam, pas de pub', 'Pas de flood, de messages en majuscules, de mentions en masse ni de MP non sollicités. '
                                                  "Pas d'autopromo ni de liens d'invitation sans l'accord du staff."),
            ('eclair', 'Joue fair-play', "Pas de triche, de macros, d'exploits ni de vente de compte. "
                                         'Une capture fausse ou retouchée sur le leaderboard, et tu en es exclu pour de bon.'),
            ('cadeau', "Pas d'arnaques", "Pas de « V-Bucks gratuits », de faux giveaways, de liens d'hameçonnage ni d'échanges. "
                                         'Le staff ne te demandera jamais ton mot de passe ni un paiement.'),
            ('carte', 'Bon salon, bonne langue', 'Chaque langue a ses salons : reste dans les tiens, et parle anglais dans les salons communs. '
                                                 'Clips, mates, suggestions et bugs vont dans leurs salons.'),
            ('micro', 'Vocaux', "Pas de cris, de spam de soundboard ni d'enregistrement sans accord. "
                                "Le propriétaire d'un vocal peut t'expulser."),
            ('modo', 'Écoute le staff', 'Suis les consignes des modérateurs et ne te fais pas passer pour eux. '
                                        "Pas d'accord avec une sanction ? Écris calmement à un modérateur en MP."),
            ('regles', "Règles de Discord et d'Epic Games", "Respecte les Conditions d'utilisation et les Lignes directrices de Discord, "
                                                            "ainsi que les règles d'Epic Games. Tu dois avoir l'âge minimum pour Discord dans ton pays."),
        ],
        'sanctions': '**Sanctions :** avertissement → exclusion temporaire → expulsion → bannissement, selon la faute. '
                     'Haine, arnaque, triche ou NSFW peuvent valoir un bannissement immédiat.',
        'fin': 'En restant sur le serveur, tu acceptes ce règlement. Le staff peut le modifier à tout moment. Mis à jour le',
    },
    'es': {
        'titre': 'Reglas del servidor',
        'intro': 'Bienvenido a la comunidad oficial de **{nom}**, el mapa de Fortnite de **Noblaze**. Lee estas reglas antes de hablar o jugar.',
        'regles': [
            ('coeur', 'Respeta a todos', 'Nada de insultos, acoso, discursos de odio ni discriminación (origen, género, religión, orientación…). '
                                         'Si no estás de acuerdo, dilo con educación y deja los dramas fuera de los canales públicos.'),
            ('attention', 'Contenido limpio', 'Nada de contenido NSFW, gore o impactante, ni en mensajes, nombres, avatares o estados. '
                                              'Nunca compartas datos personales de nadie.'),
            ('alerte', 'Sin spam ni publicidad', 'Nada de flood, mayúsculas sin parar, menciones masivas ni MD no deseados. '
                                                 'Nada de autopromoción ni invitaciones a servidores sin permiso del staff.'),
            ('eclair', 'Juego limpio', 'Nada de trampas, macros, exploits ni venta de cuentas. '
                                       'Una captura falsa o editada en el leaderboard supone la expulsión definitiva del leaderboard.'),
            ('cadeau', 'Nada de estafas', 'Nada de «V-Bucks gratis», sorteos falsos, enlaces de phishing ni intercambios. '
                                          'El staff nunca te pedirá tu contraseña ni un pago.'),
            ('carte', 'Canal correcto, idioma correcto', 'Cada idioma tiene sus canales: quédate en los tuyos y usa el inglés en los canales compartidos. '
                                                         'Clips, compañeros, sugerencias y bugs van en sus canales.'),
            ('micro', 'Canales de voz', 'Nada de gritos, spam de soundboard ni grabar a nadie sin su permiso. '
                                        'El dueño de un canal de voz puede expulsarte.'),
            ('modo', 'Escucha al staff', 'Sigue las indicaciones de los moderadores y no te hagas pasar por uno. '
                                         '¿No estás de acuerdo con una sanción? Escribe con calma a un moderador por MD.'),
            ('regles', 'Reglas de Discord y Epic Games', 'Respeta los Términos de servicio y las Normas de la comunidad de Discord, y las reglas de '
                                                         'Epic Games. Debes tener la edad mínima para usar Discord en tu país.'),
        ],
        'sanctions': '**Sanciones:** aviso → aislamiento temporal → expulsión → baneo, según la falta. '
                     'Odio, estafas, trampas o NSFW pueden suponer un baneo inmediato.',
        'fin': 'Al quedarte en el servidor, aceptas estas reglas. El staff puede cambiarlas en cualquier momento. Actualizado el',
    },
    'ar': {
        'titre': 'قواعد السيرفر',
        'intro': 'أهلًا بك في المجتمع الرسمي لـ **{nom}**، خريطة Fortnite من **Noblaze**. اقرأ هذه القواعد قبل الدردشة أو اللعب.',
        'regles': [
            ('coeur', 'احترم الجميع', 'لا شتائم ولا تحرش ولا خطاب كراهية ولا تمييز (الأصل، الجنس، الدين، التوجه…). '
                                      'عبّر عن رأيك بأدب وأبعد المشاكل عن القنوات العامة.'),
            ('attention', 'محتوى نظيف', 'لا محتوى إباحي أو دموي أو صادم، لا في الرسائل ولا في الأسماء أو الصور الرمزية أو الحالات. '
                                        'لا تنشر أبدًا المعلومات الشخصية لأي شخص.'),
            ('alerte', 'لا سبام ولا إعلانات', 'لا إغراق للقنوات ولا كتابة بالأحرف الكبيرة ولا منشن جماعي ولا رسائل خاصة غير مرغوبة. '
                                              'لا ترويج لنفسك ولا روابط دعوة لسيرفرات أخرى دون موافقة الإدارة.'),
            ('eclair', 'العب بنزاهة', 'لا غش ولا ماكرو ولا استغلال للثغرات ولا بيع للحسابات. '
                                      'أي لقطة شاشة مزيفة أو معدّلة في الـ leaderboard تعني حظرك منه نهائيًا.'),
            ('cadeau', 'لا احتيال', 'لا «V-Bucks مجانية» ولا سحوبات وهمية ولا روابط تصيّد ولا مبادلات. '
                                    'الإدارة لن تطلب منك أبدًا كلمة المرور أو أي دفع.'),
            ('carte', 'القناة الصحيحة واللغة الصحيحة', 'لكل لغة قنواتها: التزم بقنوات لغتك واستخدم الإنجليزية في القنوات المشتركة. '
                                                       'المقاطع والبحث عن فريق والاقتراحات والأخطاء لها قنواتها الخاصة.'),
            ('micro', 'القنوات الصوتية', 'لا صراخ ولا إزعاج بالـ soundboard ولا تسجيل لأي شخص دون موافقته. '
                                         'مالك القناة الصوتية يستطيع طردك منها.'),
            ('modo', 'استمع للإدارة', 'اتبع تعليمات المشرفين ولا تنتحل صفة أحدهم. '
                                      'لا توافق على عقوبة؟ راسل أحد المشرفين بهدوء في الخاص.'),
            ('regles', 'قواعد Discord و Epic Games', 'احترم شروط خدمة Discord وإرشادات المجتمع وقواعد Epic Games. '
                                                     'يجب أن تكون قد بلغت الحد الأدنى للعمر لاستخدام Discord في بلدك.'),
        ],
        'sanctions': '**العقوبات:** تحذير ← إسكات مؤقت ← طرد ← حظر، حسب المخالفة. '
                     'الكراهية أو الاحتيال أو الغش أو المحتوى الإباحي قد تؤدي إلى حظر فوري.',
        'fin': 'بقاؤك في السيرفر يعني موافقتك على هذه القواعد. يمكن للإدارة تعديلها في أي وقت. آخر تحديث:',
    },
}
NOMS = {'en': 'English', 'fr': 'Français', 'es': 'Español', 'ar': 'العربية'}  # drapeaux : émojis sc_flag_<langue>


def contenu(guild, config, langue, date):
    """Les blocs de texte du règlement dans une langue (titre, règles, sanctions)."""
    t = TEXTES[langue]
    tete = f"# {emoji(guild, 'regles')} {t['titre']}\n{t['intro'].format(nom=config['nom'])}"
    regles = '\n\n'.join(f"{emoji(guild, cle)} **{k + 1}. {titre}**\n{texte}" for k, (cle, titre, texte) in enumerate(t['regles']))
    fin = f"{t['sanctions']}\n-# {t['fin']} <t:{date}:D>"
    return rtl(tete, langue), rtl(regles, langue), rtl(fin, langue)


def bloc(guild, config, langue, date, banniere=False):
    tete, regles, fin = contenu(guild, config, langue, date)
    elements = []
    if banniere:
        elements.append(discord.ui.MediaGallery(discord.MediaGalleryItem('attachment://rules.png')))
    elements += [discord.ui.TextDisplay(tete), discord.ui.Separator(spacing=discord.SeparatorSpacing.large), discord.ui.TextDisplay(regles),
                 discord.ui.Separator(spacing=discord.SeparatorSpacing.large), discord.ui.TextDisplay(fin)]
    return discord.ui.Container(*elements, accent_colour=config['couleur'])


class BoutonTraduire(discord.ui.Button):
    def __init__(self, guild=None):
        super().__init__(label='Translate', style=discord.ButtonStyle.secondary, emoji=emoji_bouton(guild, 'traduire'), custom_id='regle:traduire')

    async def callback(self, interaction):
        try:
            await interaction.client.reglement.choisir(interaction)
        except Exception as erreur:  # noqa: BLE001
            await signaler(interaction, erreur)


class BoutonLangue(discord.ui.DynamicItem[discord.ui.Button], template=r'regle:(?P<langue>en|fr|es|ar)'):
    """Bouton drapeau sous le règlement traduit (marche aussi après un redémarrage)."""

    def __init__(self, langue, actuelle=False):
        super().__init__(discord.ui.Button(label=NOMS[langue], emoji=drapeau(None, langue, bouton=True), custom_id=f'regle:{langue}',
                                           style=discord.ButtonStyle.primary if actuelle else discord.ButtonStyle.secondary))
        self.langue = langue

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match['langue'])

    async def callback(self, interaction):
        try:
            await interaction.client.reglement.traduire(interaction, self.langue)
        except Exception as erreur:  # noqa: BLE001
            await signaler(interaction, erreur)


class VueReglement(discord.ui.LayoutView):
    """Le règlement en anglais avec la bannière, et le bouton Translate dessous."""

    def __init__(self, guild=None, config=None, date=None):
        super().__init__(timeout=None)
        if config is not None:
            self.add_item(bloc(guild, config, 'en', date, banniere=True))
        self.add_item(discord.ui.ActionRow(BoutonTraduire(guild)))


class VueTraduction(discord.ui.LayoutView):
    """Message privé (éphémère) : le choix de la langue, puis le règlement dans cette langue."""

    def __init__(self, guild=None, config=None, langue=None, date=None):
        super().__init__(timeout=None)
        if config is None:
            return
        if langue is not None:
            self.add_item(bloc(guild, config, langue, date))
        else:
            self.add_item(discord.ui.Container(entete_choix(guild), accent_colour=config['couleur']))
        self.add_item(rangee_langues(BoutonLangue, langue))


class Reglement:
    def __init__(self, bot):
        self.bot = bot
        self.config = bot.config
        self.stock = bot.stock

    def vues(self):
        return [VueReglement()]

    @property
    def emplacement(self):
        return self.stock.d['messages'].get('reglement')

    def date(self):
        return (self.emplacement or {}).get('date') or int(time.time())

    async def publier(self, i):
        """Poste le règlement dans le salon où /rules est tapé (ou met à jour celui déjà posté dans ce salon)."""
        guild = i.guild
        await i.response.defer(ephemeral=True, thinking=True)
        date = int(time.time())
        vue = VueReglement(guild, self.config, date)
        fichier = discord.File(BANNIERE, filename='rules.png')
        ancien = self.emplacement
        message = None
        if ancien and ancien['salon'] == i.channel_id:
            try:
                message = await i.channel.get_partial_message(ancien['message']).edit(view=vue, attachments=[fichier])
                quoi = 'updated'
            except discord.NotFound:
                fichier = discord.File(BANNIERE, filename='rules.png')
        if message is None:
            message = await i.channel.send(view=vue, file=fichier)
            quoi = 'posted'
        self.stock.d['messages']['reglement'] = {'salon': message.channel.id, 'message': message.id, 'date': date}
        self.stock.sauver()
        await i.followup.send(f"{emoji(guild, 'accepter')} Rules {quoi}: {message.jump_url}", ephemeral=True)

    async def rafraichir(self, guild):
        """Remet à jour le règlement déjà posté (le bouton Translate prend l'émoji du serveur)."""
        place = self.emplacement
        salon = guild.get_channel(place['salon']) if place else None
        if salon is None:
            return
        try:
            await salon.get_partial_message(place['message']).edit(view=VueReglement(guild, self.config, self.date()))
        except discord.NotFound:
            pass

    async def choisir(self, i):
        langue = langue_membre(i, self.config)
        langue = None if langue == 'en' else langue  # le règlement posté est déjà en anglais
        await i.response.send_message(view=VueTraduction(i.guild, self.config, langue, self.date()), ephemeral=True)

    async def traduire(self, i, langue):
        await i.response.edit_message(view=VueTraduction(i.guild, self.config, langue, self.date()))


assert all(len(t['regles']) == len(TEXTES['en']['regles']) for t in TEXTES.values())
