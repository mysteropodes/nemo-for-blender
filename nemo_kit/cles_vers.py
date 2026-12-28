"""Sur quels calques vont les clés collées.
Copiées d'un seul calque, elles vont sur tous les calques choisis. Copiées de plusieurs, elles suivent l'ordre de la liste : le premier calque copié va
sur le premier choisi, le deuxième sur le deuxième… et l'on recommence au premier s'il y a plus de calques choisis que de calques copiés.
Elles reviennent sur leurs calques quand aucun autre n'est choisi, ou quand le choix n'a pas bougé depuis la copie."""
from . import decor_objets, dossier, dossiers_lus
from .caches import face, forms, owner

_copie = {"noms": {}, "calques": [], "choix": set()}    # nom : (rang de son calque, None ou la place du masque, plusieurs masques du même calque ?)


def _liste(context):
    """Tout ce qui a une ligne, de haut en bas : un dossier passe avant ce qu'il contient"""
    out = []

    def suit(noeuds):
        for n in noeuds:
            if n[0] == "OBJ":
                out.append(n[1])
            else:
                out.append(dossier.ctl(n[1]))
                suit(n[2])
    suit(dossiers_lus.tree(context.scene))
    return out + [x for x, _p, _d in decor_objets.lignes(context.scene)]


def _ranges(context, objs):
    """Ces calques, sans double, de haut en bas"""
    rang = {o: i for i, o in reversed(list(enumerate(_liste(context)))) if o is not None}
    return sorted(dict.fromkeys(owner(o) for o in objs), key=lambda o: rang.get(o, len(rang)))


def note(context, objs):
    """À la copie. objs : ce dont on vient de copier des clés, calques et formes de masques"""
    objs = list(dict.fromkeys(objs))
    L, masques = _ranges(context, objs), {}
    for o in objs:
        if owner(o) != o:
            masques.setdefault(owner(o), []).append(o)
    _copie["noms"] = {o.name: (L.index(owner(o)), forms(owner(o)).index(o) if owner(o) != o else None, len(masques.get(owner(o), ())) > 1) for o in objs}
    _copie["calques"] = [o.name for o in L]
    _copie["choix"] = {owner(o).name for o in decor_objets.choisis(context)}


def _choisis(context):
    """Les calques choisis où coller ; vide : chaque clé revient sur son calque"""
    L = decor_objets.choisis(context)
    if len(_copie["calques"]) < 2:
        return L
    noms = {owner(o).name for o in L}
    return [] if noms <= set(_copie["calques"]) or noms == _copie["choix"] else _ranges(context, L)


def _masque(o, nom, place, plusieurs):
    """La forme de masque de ce calque qui reçoit les clés d'une autre"""
    F = forms(o)
    if len(_copie["noms"]) > 1:
        chez_lui = next((q for q in F if q.name == nom), None)
        if chez_lui is not None:
            return chez_lui
    if plusieurs:                                       # chacun le sien : deux masques ne se mélangent pas sur un seul
        return F[place] if place < len(F) else None
    return face(o)


def cibles(context):
    """{nom copié: [ce qui reçoit ses clés]}"""
    L, n, out = _choisis(context), len(_copie["calques"]), {}
    for nom, (rang, place, plusieurs) in _copie["noms"].items():
        if not L:
            o = decor_objets.trouve(context.scene, nom)
            out[nom] = [o] if o else []
            continue
        ici = L[rang::n]
        out[nom] = ici if place is None else [q for o in ici for q in (_masque(o, nom, place, plusieurs),) if q]
    return out


def sans_place(context):
    """Combien de calques copiés n'ont pas trouvé de calque choisi"""
    L = _choisis(context)
    return max(0, len(_copie["calques"]) - len(L)) if L else 0
