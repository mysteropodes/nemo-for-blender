"""Les leçons des parcours guidés, suite : les gestes rapides sur les calques et sur les effets"""
import bpy
from . import garde_dessous, parcours_lieux as at
from .parcours_gestes import Course, S, Step, every, is_picked, more, pick, spans, take, yes
from .parcours_lecons_outils import effects, find_effect
from .parcours_lieux import obj, shape, words
from .reperes import T


# ================================================================ Gestes rapides sur un calque
def stacked(s):
    words("Bonjour", 150, (560, 400))
    shape("Voile", "RECT", 620, (640, 360), at.SKY, 1.6)
    obj("Voile")["ak_opacite"] = 60.0


def mirrored():
    o = obj("Bonjour")
    return bool(o) and o.scale.x < 0


def upright():
    o, done = obj("Bonjour"), pick("Bonjour")
    if o and o.scale.x < 0:
        o.scale.x = -o.scale.x
        return True
    return done


def start():
    return (spans("Bonjour") or (0,))[0]


def late():
    """Le mot commence plus tard que la compo"""
    o, done = obj("Bonjour"), pick("Bonjour")
    if o and start() <= S().frame_start:
        T().move_span(o, 12, True)
        return True
    return done


def alone():
    return tuple(o.name for o in T().layers(bpy.context) if o.ak_solo)


def nobody():
    L = [o for o in T().layers(bpy.context) if o.ak_solo]
    for o in L:
        o.ak_solo = False
    return bool(L)


layers = Course("gestes", "Gestes rapides", stacked, [
    Step("Prends celui de dessous", "Clic droit dans la compo, là où ils se superposent, puis Choisir un calque ici : Bonjour.",
         lambda: at.layer("Bonjour"), is_picked("Bonjour"), yes, lambda: every(pick(), take("SELECT"))),
    Step("Retourne-le", "Clic droit sur le mot, Géométrie, puis Retourner horizontalement.",
         lambda: at.layer("Bonjour"), mirrored, yes, upright),
    Step("Glisse-le dans le temps", "La souris sur la timeline, ‹Alt+Page suiv.› avance sa barre d'une image. Avec ‹Maj› : dix.",
         lambda: at.line("Bonjour"), start, lambda was, now: now > was, lambda: pick("Bonjour")),
    Step("Ramène-le au début", "‹Alt+Début› amène le calque au début de la compo.",
         lambda: at.line("Bonjour"), start, lambda was, now: now < was and now == S().frame_start, late),
    Step("Ne montre que lui", "‹Alt›+clic sur sa case solo éteint le solo de tous les autres.",
         lambda: at.spot("Bonjour", "SOLO"), alone, lambda was, now: len(now) == 1 and now != was, nobody),
], end="Avec plusieurs calques choisis, l'œil, le solo et le cadenas agissent sur tous.", tip="Choisir dessous, retourner, glisser dans le temps")


# ================================================================ Gestes rapides sur un effet
def moon(s):
    shape("Lune", "ELLIPSE", 240, (860, 380), at.SKY)
    shape("Soleil", "ELLIPSE", 260, (420, 380), at.SUN)


def held(n=1):
    """Le soleil choisi, avec au moins n effets, et le volet Effets devant"""
    from . import fx, panes
    o, done = obj("Soleil"), pick("Soleil")
    while o and len(effects()) < n:
        fx.add(bpy.context, o, "blur")
        done = True
    panes.show(bpy.context, "Effets")
    return done


fx_fast = Course("effets_vite", "Effets : gestes rapides", moon, [
    Step("Donne un effet", "Tire Flou depuis la liste jusque sur le soleil, dans la compo.",
         lambda: at.pane("Propriétés", "AK_PT_presets") + at.layer("Soleil"), effects, more, lambda: every(find_effect("Flou"), pick())),
    Step("Double-le", "Clique sur le nom de l'effet, puis ‹Cmd+D› : seul l'effet est dupliqué.",
         lambda: at.pane("Effets", "AK_PT_controls"), effects, more, held),
    Step("Enlève la copie", "Clique sur le nom d'un effet, puis ‹Suppr› : le calque reste.",
         lambda: at.pane("Effets", "AK_PT_controls"), effects, lambda was, now: 0 < len(now) < len(was), lambda: held(2)),
    Step("Donne-le par la timeline", "Tire Flou sur la ligne Lune, dans la timeline.",
         lambda: at.pane("Propriétés", "AK_PT_presets") + at.label("Lune"), lambda: effects("Lune"), more, lambda: find_effect("Flou")),
], end="Lâché sur un calque choisi, l'effet va à tous ceux qui le sont. Les préréglages se tirent de la même façon.", tip="Tirer un effet sur un calque, le doubler, l'enlever")


# ================================================================ Le mode de fusion, un pas plus loin
def keeps():
    o = obj("Soleil")
    return bool(o and o.active_material and garde_dessous.on(o.active_material))


def free():
    done = pick("Soleil")
    if keeps():
        garde_dessous.change(obj("Soleil").active_material, False)
        return True
    return done


keeping = Step("Reste sur le dessous", "Dans Propriétés, coche Garder la transparence du dessous : le soleil ne dépasse plus du ciel.",
               lambda: at.pane("Propriétés") + at.both("Soleil", "Ciel"), keeps, yes, free)
