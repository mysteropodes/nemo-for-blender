"""Les leçons des parcours guidés, suite : un calque qui ne se voit que dans un autre, et un effet sur tout ce qui est dessous"""
import bpy
from . import caches, fx, fx_calques, parcours_lieux as at
from .parcours_gestes import LOC, OPA, Course, S, Step, bigger, every, head, off, pick, pose, show, spans, take, yes
from .parcours_lecons_outils import effects, find_effect, pose_of
from .parcours_lieux import obj, shape, words
from .reperes import T

FILL, WORD = "Couleur", "Bonjour"


# ================================================================ Un calque dans un autre
def word_on_color(s):
    shape(FILL, "RECT", 1600, (640, 360), at.SUN, .5)
    words(WORD, 190, (640, 370))


def matte():
    """Le cache de la couleur, ou None"""
    return next((q for _i, q in caches.plain(obj(FILL))), None) if obj(FILL) else None


def cut(inside=True):
    """La couleur dans le mot, ou partout sauf dedans"""
    done = every(pick(FILL), take("SELECT"))
    if matte() is None:
        bpy.ops.nemo_kit.track_matte(do="SET", layer=obj(FILL).name, name=obj(WORD).name)
        done = True
    if matte() is not None and matte().invert == inside:
        bpy.ops.nemo_kit.track_matte(do="INVERT", layer=obj(FILL).name)
        done = True
    return done


def bare():
    done = every(pick(), take("SELECT"))
    if matte() is None:
        return done
    bpy.ops.nemo_kit.track_matte(do="CLEAR", layer=obj(FILL).name)
    return True


column = lambda: at.column(FILL, "matte", 100) + at.layer(FILL)
inverted = lambda: matte() is not None and matte().invert

matting = Course("cache", "Un calque dans un autre", word_on_color, [
    Step("Choisis son cache", "Sur la ligne Couleur, ouvre la liste Pas de cache et choisis Bonjour. La couleur ne se voit plus que dans les lettres.",
         column, lambda: matte() is not None, yes, bare),
    Step("Bouge le mot", "Tire la Position de Bonjour. Son œil est fermé, mais c'est lui qui découpe.",
         lambda: at.value(WORD, LOC) + at.layer(FILL), lambda: pose(WORD), None, lambda: every(cut(), show(WORD, LOC))),
    Step("Inverse-le", "Rouvre la même liste, puis Inverser le cache : la couleur est partout, sauf dans les lettres.",
         column, inverted, yes, cut),
    Step("Enlève-le", "Dans cette liste, choisis Pas de cache.",
         column, lambda: matte() is not None, off, lambda: cut(False)),
], end="Une vidéo ou un dossier peut aussi se voir dans un texte. Plusieurs caches se combinent.", tip="Une couleur ou une image visible seulement dans des lettres")


# ================================================================ Un calque d'effets
SUN, SQUARE = "Soleil", "Carré"


def sun_and_square(s):
    shape(SQUARE, "RECT", 420, (440, 370), at.SKY)
    shape(SUN, "ELLIPSE", 440, (820, 370), at.SUN)


def sheet():
    """Le calque d'effets de la leçon : son nom change avec la langue"""
    return next(iter(fx_calques.adjusts(S())), None)


def name():
    if sheet() is None:
        raise at.Away("Le calque d'effets n'est plus là.", "Recommencer la leçon", at.again)
    return sheet().name


def laid(blur=True):
    """Le calque d'effets posé et choisi, avec ou sans son flou"""
    done = take("SELECT")
    if sheet() is None:
        pick()
        bpy.ops.nemo_kit.add_layer(kind="ADJUST")
        done = True
    done = every(done, pick(name()))
    if blur and not effects(name()):
        fx.add(bpy.context, sheet(), "blur")
        done = True
    return done


def searched():
    """Le flou en vue dans la liste, et le calque d'effets choisi"""
    find_effect("Flou")
    return every(laid(False), True)


def above():
    """Le calque d'effets est-il au-dessus du soleil ?"""
    L = T().layers(bpy.context)
    return bool(sheet() and obj(SUN)) and L.index(sheet()) < L.index(obj(SUN))


def topmost():
    done = laid()
    if above():
        return done
    bpy.ops.nemo_kit.layer_order(direction="TOP")
    return True


def dose():
    v = pose_of(sheet(), OPA) if sheet() else 100
    return v[0] if isinstance(v, tuple) else v


adjusting = Course("calque_effets", "Un effet sur tout le reste", sun_and_square, [
    Step("Ajoute un calque d'effets", "Clic droit dans un endroit vide de la compo : Nouveau, puis Calque d'effets.",
         lambda: at.canvas(), lambda: sheet() is not None, yes, lambda: every(take("SELECT"), pick())),
    Step("Donne-lui un flou", "Dans la liste des effets, clique sur Flou. Tout ce qui est dessous devient flou.",
         lambda: at.pane("Propriétés", "AK_PT_presets"), lambda: len(effects(name())), bigger, searched),
    Step("Protège un calque", "Tire la ligne du calque d'effets juste sous Soleil : le soleil redevient net.",
         lambda: at.label(name()) + at.label(SUN), above, off, topmost),
    Step("Raccourcis-le", "Tire le bout droit de sa barre vers la gauche : après, l'effet s'arrête.",
         lambda: at.bar(name(), "OUT"), lambda: spans(name())[1:], lambda was, now: now < was, lambda: every(laid(), head(0))),
    Step("Dose l'effet", "Baisse son opacité : le flou s'atténue.",
         lambda: at.value(name(), OPA), dose, lambda was, now: now < was, lambda: every(laid(), show(name(), OPA))),
], end="Pratique pour une couleur ou un grain sur toute la compo : un seul calque à régler.", tip="Un flou ou une couleur sur tous les calques à la fois")
