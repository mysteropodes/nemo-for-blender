"""Les leçons des parcours guidés, suite : les clés de deux calques, copiées sur deux autres"""
import bpy
from . import parcours_lieux as at
from .parcours_gestes import Course, SCA, Step, every, head, keys, pick, picked
from .parcours_lieux import obj, shape
from .reperes import T

DE, VERS = ("Soleil", "Lune"), ("Orange", "Bleu")


def grown(s):
    """Le soleil puis la lune grandissent, l'un après l'autre ; les deux ronds du bas ne bougent pas"""
    shape("Bleu", "ELLIPSE", 170, (800, 520), (.2, .42, .9))
    shape("Orange", "ELLIPSE", 170, (480, 520), (1, .45, .1))
    shape("Lune", "ELLIPSE", 170, (800, 230), at.SKY)
    shape("Soleil", "ELLIPSE", 170, (480, 230), at.SUN)
    for name, f in zip(DE, (0, 8)):
        o = obj(name)
        for v, x in ((.4, f), (1, f + 14)):
            o.scale = (v, v, 1)
            o.keyframe_insert(SCA, frame=x)
    T().drop_keys(bpy.context)


def held():
    """Les calques dont toutes les clés d'échelle sont choisies"""
    marks = {n: T().key_marks(obj(n), SCA, None) for n in DE if obj(n)}
    return {obj(n).name for n, K in marks.items() if K and all(on for _f, on in K)}


def both(L):
    return {obj(n).name for n in L if obj(n)}


def opened():
    """L'échelle des quatre ronds se voit"""
    done = False
    for n in DE + VERS:
        o = obj(n)
        if o and SCA not in T().shown(o):
            T().show(o, {*T().shown(o), SCA})
            done = True
    return done


def loose():
    """Aucune clé choisie, la tête de lecture hors du chemin"""
    done = bool(T().picked_keys(bpy.context))
    T().drop_keys(bpy.context)
    return every(opened(), head(40), done)


def chosen():
    """Toutes les clés des deux premiers, choisies ; le presse-papiers vide"""
    done = opened()
    T().key_clipboard.clear()
    if held() == both(DE):
        return done
    pick(*DE)
    T().drop_keys(bpy.context)
    for fc in T().all_curves([obj(n) for n in DE if obj(n)]):
        for k in fc.keyframe_points:
            k.select_control_point = True
    return True


def copied():
    return {c["obj"] for c in T().key_clipboard} == both(DE)


def ready():
    """Les clés copiées, même si l'étape a été passée"""
    if copied():
        return False
    chosen()
    bpy.ops.nemo_kit.press(do="COPY")
    return True


def pasted():
    return tuple(len(keys(n, SCA)) for n in VERS)


copying = Course("copier_cles", "Copier un mouvement", grown, [
    Step("Choisis leurs clés", "Tire un rectangle autour des clés du soleil et de la lune, dans la timeline.",
         lambda: at.key("Soleil", SCA) + at.key("Lune", SCA), lambda: held() == both(DE), lambda was, now: now and not was, loose),
    Step("Copie-les", "‹Cmd+C› copie les clés choisies.",
         lambda: at.key("Soleil", SCA) + at.key("Lune", SCA), copied, lambda was, now: now and not was, chosen),
    Step("Choisis les deux autres", "Clique sur Orange, puis ‹Maj›+clic sur Bleu.",
         lambda: at.label("Orange") + at.label("Bleu"), picked, lambda was, now: set(now) == both(VERS) and now != was, lambda: every(ready(), pick(*DE))),
    Step("Colle", "‹Cmd+V› colle à la tête de lecture : le premier copié va sur le premier choisi, l'autre sur le deuxième.",
         lambda: at.line("Orange") + at.line("Bleu"), pasted, lambda was, now: all(b > a for a, b in zip(was, now)), lambda: every(ready(), pick(*VERS), head(40))),
], end="Les clés d'un seul calque se collent sur tous les calques choisis.", tip="Coller les clés de deux calques sur deux autres")
