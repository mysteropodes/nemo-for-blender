"""Les expressions des objets d'une scène 3D montrée dans une compo. Elles s'écrivent et se calculent dans cette compo : « thisComp » y désigne ses calques,
et le nom d'un objet de la scène y marche aussi. Le résultat est un pilote natif de l'objet, dans ses mesures à lui : des mètres, des degrés, et l'échelle en %."""
import contextlib
import bpy
from . import decor_marques, decor_objets
from .expr_notes import E, KEY, _save, rec, recs
from .reperes import backstage

CHEZ = "c"                                              # dans la fiche d'une expression : le nom de la compo où elle se calcule. Sa valeur remplace celle de l'objet, position comprise
TETE = decor_objets.TETE


def bloc(o, p):
    """(le bloc où vit cette propriété, son chemin là-bas) : l'intensité d'une lampe et la focale d'une caméra sont dans leur donnée"""
    return (o.data, p[len(TETE):]) if p in decor_objets.NOMS and p.startswith(TETE) and "ak_calque" not in o and o.data is not None else (o, p)


def pilotes(o, p):
    """Les pilotes de cette propriété, et son chemin dans leur bloc"""
    b, q = bloc(o, p)
    return [d for d in b.animation_data.drivers if d.data_path == q] if b.animation_data else []


def refus(o, p):
    """Pourquoi cet objet 3D ne prend pas d'expression ici, ou None"""
    if not decor_marques.ailleurs(o):
        return None
    if o.library or bloc(o, p)[0].library:
        return "Cet objet vient d'un autre fichier : son expression s'écrit là-bas"
    if any(d.driver.expression != "frame" or any(v.name != "frame" for v in d.driver.variables) for d in pilotes(o, p)):
        return "Un pilote de Blender commande déjà cette propriété : l'enlever d'abord, dans la scène 3D"
    return None


def refuse(op, o, p):
    non = refus(o, p)
    if non:
        op.report({"INFO"}, non)
    return bool(non)


def fiche(o, s):
    """Ce qu'une nouvelle expression doit retenir de plus sur un objet 3D"""
    return {CHEZ: s.name} if decor_marques.ailleurs(o) else {}


# ---------------------------------------------------------------- dans quelle compo
def _montre(c, o):
    """Cette compo montre-t-elle la scène de l'objet ?"""
    s = c and decor_objets.scene3d(c)
    return s is not None and s in o.users_scene


def compos(s):
    """Les compos où calculer les expressions de cette scène 3D, quand c'est elle qui est ouverte"""
    return [c for c in bpy.data.scenes if decor_objets.scene3d(c) == s and not backstage(c)] if any(o is not None and KEY in o for o in s.objects) else []


def porteurs(c):
    """[(objet, propriété)] à calculer dans cette compo. Une expression dont la compo a disparu, ou ne montre plus l'objet, revient à celle-ci"""
    s = decor_objets.scene3d(c)
    if s is None:
        return []
    out = []
    for o in [o for o in s.objects if o is not None and KEY in o]:
        R = recs(o)
        seules = [r for r in R.values() if CHEZ in r and r[CHEZ] != c.name and not _montre(bpy.data.scenes.get(r[CHEZ]), o)]
        for r in seules:
            r[CHEZ] = c.name
        if seules:
            _save(o, R)
        out += [(o, p) for p, r in R.items() if r["on"] and r.get(CHEZ) == c.name]
    if out:
        decor_objets.lignes(c)                          # dit lesquels sont des objets 3D
    return out


def suit(o, p):
    """Une expression lue depuis une autre compo que la sienne se calcule chez elle. Faux si elle est déjà chez elle"""
    r = rec(o, p)
    c = bpy.data.scenes.get(r[CHEZ]) if r and CHEZ in r else None
    if c is None or c == bpy.context.scene or not _montre(c, o):
        return False
    with E().expr_reflet.chez(c), garde(c):
        decor_objets.lignes(c)
        E().ensure(o, p)
    return True


@contextlib.contextmanager
def garde(c):
    """Le temps de calculer une autre compo : la liste des objets 3D de la compo ouverte est rendue ensuite"""
    if c == bpy.context.window.scene if bpy.context.window else False:
        yield
        return
    avant = set(decor_marques._loin)
    try:
        yield
    finally:
        decor_marques._loin.clear()
        decor_marques._loin.update(avant)


def trouve(c, nom):
    """L'objet de ce nom dans la scène 3D que montre cette compo"""
    s = decor_objets.scene3d(c)
    o = s.objects.get(nom) if s is not None else None
    if o is not None and not decor_marques.ailleurs(o):
        decor_objets.lignes(c)
    return o


def attr(o, n, s, fps):
    """Ce qu'un objet 3D répond autrement qu'un calque, ou None"""
    if not decor_marques.ailleurs(o):
        return None
    d = decor_objets.lue.duree(o) or (s.frame_start, s.frame_end)
    return {"index": 0, "inPoint": (d[0] - s.frame_start) / fps, "startTime": (d[0] - s.frame_start) / fps, "outPoint": (d[1] + 1 - s.frame_start) / fps, "oeil": not decor_objets.eteint(o)}.get(n)
