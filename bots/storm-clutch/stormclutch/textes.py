"""Messages fixes postés par /setup (en anglais, comme le serveur)."""
import discord

from .outils import emoji, emoji_rang, mention_salon


def _recompenses(guild, config):
    rangs = [r for r in config['rangs'] if r.get('role')]
    if not rangs:
        return ''
    noms = ' or '.join(f"{emoji_rang(guild, r)} **{r['nom']}**" for r in rangs)
    return f"\n\n{emoji(guild, 'etincelles')} **Rewards:** an approved {noms} rank gives you the matching role and access to its private voice."


def regles(guild, config):
    e = lambda cle: emoji(guild, cle)  # noqa: E731
    s = config['salons']
    texte = (
        f"Climb the **{config['nom']}** leaderboard by submitting your rank. A moderator checks every submission before it counts.\n\n"
        f"{e('puce')} **Your own account only.** Submit your own rank, from your own account. No account sharing, no boosting.\n"
        f"{e('puce')} **Real, unedited screenshots.** Taken in front of the map's **Statistics** panel, uncropped, with your username clearly visible.\n"
        f"{e('puce')} **One submission at a time.** A new submission replaces your pending one. Your latest approved rank is the one shown.\n"
        f"{e('modo')} **Moderators have the final say.** They can refuse a submission or ask for a video if something looks off.\n"
        f"{e('alerte')} **Fair play.** Cheating, exploits or fake submissions = removed from the leaderboard and banned from contests.\n"
        f"{e('sablier')} **Seasons.** The leaderboard resets at the end of each season. The podium stays in {mention_salon(guild, s['pantheon'])} forever."
        + _recompenses(guild, config)
    )
    return discord.Embed(title=f"{e('regles')} Contest rules", description=texte, color=config['couleur'])


def guide(guild, config, code=''):
    e = lambda cle: emoji(guild, cle)  # noqa: E731
    s = config['salons']
    roles = any(r.get('role') for r in config['rangs'])
    jouer = f"`{code}`" if code else f"map code in {mention_salon(guild, s['mapcode'])}"
    texte = (
        f"**1.** {e('carte')} Play **{config['nom']}**: {jouer}\n"
        f"**2.** {e('clip')} Take a screenshot in front of the map's **Statistics** panel, with your username visible.\n"
        f"**3.** {e('soumettre')} Post it in {mention_salon(guild, s['soumissions'])}: click **Submit my rank** (or type `/submit`), "
        f"pick your rank, add your {config['score']['nom'].lower()} and attach the screenshot.\n"
        f"**4.** {e('modo')} A moderator checks it. You get a DM with the result.\n"
        f"**5.** {e('acceptee')} Once approved, you show up in {mention_salon(guild, s['classement'])}"
        f"{' and get your rank role' if roles else ''}.\n\n"
        f"{e('idee')} Check your place anytime with `/rank`. Read {mention_salon(guild, s['regles'])} first {e('fleche')}"
    )
    return discord.Embed(title=f"{e('clip')} How to submit", description=texte, color=config['couleur'])


def panneau_soumissions(guild, config):
    e = lambda cle: emoji(guild, cle)  # noqa: E731
    texte = (
        f"Click the button, pick your rank and attach your screenshot of the map's **Statistics** panel {e('fleche')}\n"
        f"Your submission shows up here while a moderator reviews it.\n\n"
        f"{e('regles')} Rules: {mention_salon(guild, config['salons']['regles'])}"
    )
    return discord.Embed(title=f"{e('soumettre')} Submit your rank", description=texte, color=config['couleur'])


def pantheon(guild, config):
    e = lambda cle: emoji(guild, cle)  # noqa: E731
    texte = (
        f"Every new **#1** and every season podium is engraved here.\n"
        f"{e('etincelles')} Will you be next? Climb the {mention_salon(guild, config['salons']['classement'])}."
    )
    return discord.Embed(title=f"{e('champion')} Hall of Fame", description=texte, color=0xFFD166)
