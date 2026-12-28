"""Les polices dont le projet se sert : qui les emploie, celles dont le fichier manque sur cette machine, et l'échange d'une police contre une autre partout."""
import os
import re
import bpy
from . import reperes, sysfonts

MAISON = {"", "<builtin>"}                              # la police de Blender, toujours là


def absente(f):
    """Son fichier n'est pas sur cette machine : Blender écrit ces textes avec sa propre police"""
    return bool(f) and not f.packed_file and f.filepath not in MAISON and not os.path.isfile(bpy.path.abspath(f.filepath, library=f.library))


def _emploie(d, f):
    """Ce texte écrit-il vraiment avec f ? Chaque texte de Blender garde aussi une police grasse et une italique, le plus souvent sans s'en servir"""
    if not isinstance(d, bpy.types.TextCurve) or d.font == f or any(d.get(k) == f for k in d.keys()):
        return True
    autres = {(True, False): d.font_bold, (False, True): d.font_italic, (True, True): d.font_bold_italic}
    return any(autres.get((x.use_bold, x.use_italic)) == f for x in d.body_format)


def _textes(f, qui):
    """Les calques qui écrivent avec cette police, même quelques lettres seulement"""
    vus, reste = {f}, [f]
    while reste:
        for u in qui.get(reste.pop(), ()):
            if u not in vus and not isinstance(u, (bpy.types.Scene, bpy.types.Collection)):
                vus.add(u)
                if not _emploie(u, f):
                    continue
                if not isinstance(u, bpy.types.Object):
                    reste.append(u)
    return sorted((o for o in vus if isinstance(o, bpy.types.Object) and "ak_cp_de" not in o and any(not reperes.backstage(s) for s in reperes.scenes(o))), key=lambda o: o.name)


def toutes():
    """[(police, calques qui s'en servent, absente ?)], les absentes d'abord"""
    qui = bpy.data.user_map()
    L = [(f, _textes(f, qui), absente(f)) for f in bpy.data.fonts]
    return sorted((q for q in L if q[1]), key=lambda q: (not q[2], q[0].name.casefold()))


def manquantes():
    return [f for f in bpy.data.fonts if f.users and absente(f)]


def _nu(s):
    """Un nom de police sans ses espaces, ni le mot qui dit seulement « normale »"""
    return re.sub(r"(regular|normal|roman|book)$", "", sysfonts.key(s))


def pareille(f):
    """Le fichier de la même police, installée ailleurs sur cette machine, ou None. Une autre graisse n'est pas la même police"""
    veut, base = _nu(f.name.split(".0")[0]), re.split(r"[/\\]", f.filepath)[-1].casefold()
    for famille, L in sysfonts.index().items():
        for style, chemin, _cadre in L:
            if os.path.basename(chemin).casefold() == base or veut and veut in (_nu(famille + style), _nu(famille)) and (_nu(famille) != veut or not _nu(style)):
                return chemin
    return None


def remplace(vieille, neuve):
    """Une police contre une autre dans tous les textes du projet, lettres à part comprises → combien de calques ont changé"""
    if vieille == neuve or vieille.library is not None:
        return 0
    L = _textes(vieille, bpy.data.user_map())
    vieille.user_remap(neuve)
    for o in L:
        if o.data:
            o.data.update_tag()
        o.update_tag()
    if not vieille.users:
        bpy.data.fonts.remove(vieille)
    return len(L)


def retrouve():
    """Rend leur fichier aux polices absentes que cette machine a ailleurs → (retrouvées, encore absentes)"""
    n, L = 0, [f for f in manquantes() if f.library is None]
    for f in L:
        p, nom = pareille(f), f.name
        neuve = bpy.data.fonts.load(p, check_existing=True) if p else None
        if neuve and remplace(f, neuve):
            n += 1
            if neuve.name.startswith(nom):              # la place est libre : elle garde le nom qu'elle avait
                neuve.name = nom
    return n, len(L) - n
