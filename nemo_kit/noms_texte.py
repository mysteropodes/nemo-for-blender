"""Un calque de texte porte le nom de son contenu, et le suit tant qu'on ne l'a pas renommé soi-même.
Les textes des projets d'avant n'ont pas la marque : ils gardent leur nom."""
import re
import bpy
from . import exprs, renommer, source_text
from .comp_lien import OF, source
from .units import gesture

KEY, LONG = "ak_nom_auto", 60                           # sur l'objet : [le dernier nom donné tout seul, celui qu'on voulait donner (sans numéro)]
_todo = set()


def tidy(body):
    """Le contenu en une ligne, coupé s'il est trop long pour un nom ; vide : « Texte »"""
    s = " ".join(body.split())
    if len(s) > LONG:
        s = s[:LONG].rsplit(" ", 1)[0] if " " in s[LONG // 2:LONG] else s[:LONG]
        s = s.rstrip(" ,;:.") + "…"
    return s or "Texte"


def base(name):
    """Sans le numéro que Blender ajoute à une copie"""
    return re.sub(r"\.\d{3,}$", "", name)


def auto(o):
    """Ce nom suit-il encore le contenu ? Non dès qu'il a été changé ailleurs qu'ici"""
    return KEY in o and base(o.name) == base(o[KEY][0])


def content(o):
    """Le texte qui donne son nom au calque. Animé par clés : celui de la première, pour que le nom ne change pas à la lecture. Par une expression : aucun"""
    if exprs.on(o, exprs.TEXT):
        return None
    K = source_text.keys(o)
    return K[0][1] if K else o.data.body


def wanted(o):
    """Le nom à lui donner, ou None s'il a déjà le bon, ou un nom à lui"""
    if o.type != "FONT" or KEY not in o or OF in o or o.library or o.mode != "OBJECT" or not auto(o):
        return None
    s = content(o)
    return None if s is None or tidy(s) == o[KEY][1] else tidy(s)


def follow(o):
    """Remet le nom d'accord avec le contenu. Rend vrai s'il a changé"""
    s = wanted(o)
    if s is None:
        return False
    renommer.rename([(o, s)])
    o[KEY] = [o.name, s]
    return True


def start(o):
    """Ce calque suit son contenu : à sa création, ou quand on vide son nom"""
    o[KEY] = [o.name, ""]
    follow(o)


def stop(o):
    """Renommé à la main : il garde ce nom"""
    if KEY in o:
        del o[KEY]


def settle():
    """Les textes qui viennent de changer"""
    L = [o for o in map(bpy.data.objects.get, list(_todo)) if o]
    _todo.clear()
    return sum(follow(o) for o in L)


def _later():
    if gesture():                                       # une saisie est en cours : son texte n'est pas fini
        return .1
    settle()


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    L = [o for o in getattr(scene, "objects", ()) if o and o.type == "FONT"]
    L = [(source(o) if OF in o else o) or o for o in L]  # retouché dans une compo posée : c'est l'origine qui porte le nom
    late = [o.name for o in L if wanted(o)]
    if late:
        _todo.update(late)
        if bpy.app.background:
            settle()
        elif not bpy.app.timers.is_registered(_later):
            bpy.app.timers.register(_later, first_interval=0)


def register():
    bpy.app.handlers.depsgraph_update_post.append(_watch)


def unregister():
    if _watch in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_watch)
