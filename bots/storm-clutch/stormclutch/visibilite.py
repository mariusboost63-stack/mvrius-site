"""/setup : vérifie que chaque catégorie de langue (« … · FR ») n'est visible que par un rôle de langue.

Pour chaque catégorie, le bot liste les rôles qui voient au moins un de ses salons (en comptant @everyone, sans le staff
ni les rôles des bots). Il prévient si @everyone la voit, si personne ne la voit, ou si un même rôle voit plusieurs langues.
"""
import re

from .outils import emoji

STAFF = ('administrator', 'manage_guild', 'manage_channels', 'manage_roles', 'manage_messages', 'moderate_members',
         'kick_members', 'ban_members')


def langue_categorie(categorie, config):
    m = re.search(r'([A-Za-z]{2})\s*$', categorie.name)
    code = m.group(1).lower() if m else None
    return code if code in config['langues'] else None


def est_staff(role, config):
    if role.is_default():
        return False
    return role.managed or role.name == config['roleModo'] or any(getattr(role.permissions, p) for p in STAFF)


def voient(categorie, roles):
    """Rôles (dans l'ordre donné) qui voient au moins un salon de la catégorie, ou la catégorie vide elle-même."""
    salons = categorie.channels or [categorie]
    return [r for r in roles if any(s.permissions_for(r).view_channel for s in salons)]


def verifier(guild, config):
    roles = [r for r in guild.roles if not est_staff(r, config)]
    categories = [(c, langue_categorie(c, config)) for c in guild.categories]
    categories = [(c, code) for c, code in categories if code]
    if not categories:
        return [f"{emoji(guild, 'attention')} Language visibility: no category ending with FR, EN, ES or AR"]
    vus = {c.id: voient(c, roles) for c, _ in categories}
    langues_du_role = {}
    for c, code in categories:
        if any(r.is_default() for r in vus[c.id]):
            continue  # ouverte à tous : signalé à part, ça ne dit rien des rôles
        for r in vus[c.id]:
            langues_du_role.setdefault(r.id, set()).add(code)
    lignes = []
    for c, code in categories:
        roles_c = vus[c.id]
        nom = f"« {c.name} »"
        if any(r.is_default() for r in roles_c):
            lignes.append(f"{emoji(guild, 'attention')} {nom}: visible to **@everyone**, so every language sees it. "
                          f"Deny *View Channel* to @everyone on this category and allow it to the {code.upper()} role.")
            continue
        if not roles_c:
            lignes.append(f"{emoji(guild, 'attention')} {nom}: no role can see it (only the staff)")
            continue
        melanges = [r for r in roles_c if len(langues_du_role.get(r.id, ())) > 1]
        if melanges:
            details = ', '.join(f"{r.mention} ({'/'.join(sorted(x.upper() for x in langues_du_role[r.id]))})" for r in melanges)
            lignes.append(f"{emoji(guild, 'attention')} {nom}: {details} can see several languages")
        else:
            lignes.append(f"{emoji(guild, 'accepter')} {nom}: only " + ', '.join(r.mention for r in roles_c))
    return lignes
