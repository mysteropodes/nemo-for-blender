"""Les leçons des parcours guidés, suite : une caméra entre des calques en profondeur, et un bras plié avec Shapper"""
import bpy
from . import layers, panes, parcours_lieux as at, rig, rig_volet
from .comp import PX, comp_camera
from .parcours_gestes import LOC, Course, S, Step, every, head, hold, pick, playing, pose, show, take, yes
from .parcours_lieux import obj, shape
from .reperes import T

SKYLINE, SUN = "Colline", "Soleil"


# ================================================================ Caméra et profondeur
def two_planes(s):
    shape(SKYLINE, "ELLIPSE", 2400, (640, 760), at.LEAF, .5)
    shape(SUN, "ELLIPSE", 360, (480, 330), at.SUN)
    T().pick(bpy.context, [])


def eye():
    c = comp_camera(S())
    return c if c is not None and c.data.type == "PERSP" else None


def deep():
    return bool(obj(SUN)) and bool(obj(SUN).get("ak_3d"))


def filmed(three=False):
    """La caméra en place ; three : le soleil en 3D"""
    done = take("SELECT")
    if eye() is None:
        bpy.ops.nemo_kit.camera()
        done = True
    if three and not deep():
        layers.set_3d(S(), [obj(SUN)], True, True)
        done = True
    return done


def far():
    p = pose(SUN)
    return p[2] if len(p) > 2 else 0


def seen():
    """D'où regarde la caméra"""
    return tuple(round(v, 2) for q in eye().matrix_world for v in q) if eye() else ()


filming = Course("camera", "Une caméra et de la profondeur", two_planes, [
    Step("Ajoute une caméra", "Clic droit dans un endroit vide de la compo : Nouveau, puis Caméra.",
         lambda: at.canvas(), lambda: eye() is not None, yes, lambda: every(take("SELECT"), pick())),
    Step("Passe le soleil en 3D", "Clique sur le cube de la ligne Soleil : il pourra s'éloigner, et tourner dans tous les sens.",
         lambda: at.column(SUN, "cube", 20), deep, yes, lambda: every(filmed(), pick())),
    Step("Éloigne-le", "Le troisième nombre de Position est la profondeur. Tire-le vers la droite : le soleil recule.",
         lambda: at.value(SUN, LOC), far, None, lambda: every(filmed(True), show(SUN, LOC))),
    Step("Prends la caméra en main", "Clique sur cet outil. Sa touche : ‹C›, la souris sur la compo.",
         lambda: at.tool("CAMERA"), hold, lambda was, now: now in ("ORBIT", "PAN", "DOLLY") and now != was, lambda: filmed(True)),
    Step("Tourne autour", "Tire dans la compo : la caméra tourne. Le soleil, plus loin, se décale par rapport à la colline.",
         lambda: at.framed(), seen, None, lambda: every(filmed(True), take("ORBIT"))),
], end="La position de la caméra s'anime comme celle d'un calque. ‹C› passe d'un mouvement à l'autre.", tip="Placer des calques en profondeur et tourner autour")


# ================================================================ Plier un bras avec Shapper
ARM, PANEL = "Bras", rig_volet.AK_PT_rig.bl_category
PLACES = (400, 640, 880)                                # l'épaule, le coude, la main


def one_arm(s):
    shape(ARM, "ROUND", 1240, (640, 360), at.SUN, .2)


def pins():
    return len(rig.pins(obj(ARM))) if obj(ARM) else 0


def mode(k):
    wm = bpy.context.window_manager
    if wm.ak_rig_mode != k:
        wm.ak_rig_mode = k
    return False


def ready(k="PIN"):
    """L'outil en main, dans ce mode, le bras choisi"""
    done = pick(ARM)
    take("SHAPPER")
    panes.show(bpy.context, PANEL)
    mode(k)
    return done


def jointed(k="IK"):
    """Les trois pins posés"""
    done, o = ready(k), obj(ARM)
    if o and pins() < 3:
        rig.remove(o, rig.pins(o))
        for x in PLACES:
            rig.add_pin(bpy.context, o, (x - 640) / PX, 0)
        ready(k)
        done = True
    return done


def hand():
    """Où est la main"""
    L = rig.pins(obj(ARM)) if obj(ARM) else ()
    return tuple(round(v, 2) for v in L[-1].matrix_world.translation) if L else ()


def waving():
    """Une deuxième pose, une seconde plus loin"""
    done = jointed()
    L = rig.pins(obj(ARM))
    if L and len({tuple(round(c.evaluate(f), 2) for c in T().curves_for(L[-1], LOC, None)) for f in (0, 25)}) < 2:
        x, y, z = L[-1].location
        L[-1].location = x - 1.2, y + 1.6, z
        for p in L:
            p.keyframe_insert(LOC, frame=25)
        done = True
    return every(done, head(0))


joints = lambda: at.patch(PLACES[0] - 40, 290, PLACES[-1] + 40, 430)

bending = Course("shapper", "Plier un bras", one_arm, [
    Step("Prends Shapper", "Dans le volet Shapper, clique sur Prendre l'outil Shapper.",
         lambda: at.pane(PANEL, "AK_PT_rig"), lambda: hold() == "SHAPPER", yes, lambda: every(pick(ARM), take("SELECT"), panes.show(bpy.context, PANEL) and False)),
    Step("Pose trois pins", "Clique à gauche du bras, au milieu, puis à droite : l'épaule, le coude, la main.",
         joints, pins, lambda was, now: now >= 3 and now > was, lambda: every(ready(), head(0))),
    Step("Passe en mode Bras", "Dans le volet, clique sur Bras.",
         lambda: at.pane(PANEL, "AK_PT_rig"), lambda: bpy.context.window_manager.ak_rig_mode, lambda was, now: now == "IK" != was, lambda: jointed("PIN")),
    Step("Avance d'une seconde", "Clique dans la règle, vers 1 seconde. Les pins ont déjà une clé au début.",
         lambda: at.ruler(25), lambda: S().frame_current, lambda was, now: now != was and now >= 15, lambda: every(jointed(), head(0))),
    Step("Lève la main", "Tire le pin de droite vers le haut : l'épaule reste en place, le coude se plie.",
         lambda: at.framed(), hand, None, lambda: every(jointed(), S().frame_current < 15 and head(25))),
    Step("Regarde", "Lance la lecture : le bras passe d'une pose à l'autre.",
         lambda: at.play(), playing, yes, waving),
], end="Bouger tire un seul pin, Peindre règle ce qu'il entraîne. Une image ou un dessin se plient aussi.", tip="Poser des articulations sur une forme et tirer la main")
