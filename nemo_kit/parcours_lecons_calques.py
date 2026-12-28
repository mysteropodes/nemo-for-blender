"""Les leçons des parcours guidés, suite : la compo dans une compo, les points d'un tracé, forme ou masque, les modes de fusion"""
import bpy
from . import caches, comp_lu, modes_survol, outils_familles, parcours_lieux as at, pen_choix, pen_points, points_trace
from .parcours_etat import CHILD
from .parcours_gestes import OPA, Course, S, Step, bigger, every, hold, is_picked, off, pick, picked, show, take, yes
from .parcours_lecons_outils import pose_of
from .parcours_lecons_vite import keeping
from .parcours_lieux import obj, shape


# ================================================================ Une compo dans une compo
def two_layers(s):
    shape("Bleu", "RECT", 190, (740, 380), at.SKY)
    shape("Orange", "ELLIPSE", 190, (460, 380), at.SUN)


def nested():
    """Le contrôle de la compo posée. Elle est marquée au passage : si l'annulation ne l'enlève pas, le ménage la trouvera"""
    k = next(iter(comp_lu.uses(S())), None)
    s = comp_lu.comp_of(k)
    if s and CHILD not in s and obj("Orange") is None:
        s[CHILD] = True
    return k


def nest():
    """Les deux calques dans leur compo, si ce n'est pas fait"""
    if nested():
        return False
    pick("Orange", "Bleu")
    bpy.ops.nemo_kit.comp("EXEC_DEFAULT", do="NEW", name=S().name)
    return True


def place_of():
    k = nested()
    return tuple(round(v, 3) for v in k.location) if k else ()


def loose():
    """Les deux calques dans la compo d'exemple"""
    if not nested():
        return False
    bpy.ops.nemo_kit.unprecompose()
    return True


def nested_row():
    from . import dossier
    k = nested()
    if k is None:
        raise at.Away("La compo posée n'est plus là.", "Recommencer la leçon", at.again)
    return dossier.folder(k).name


def middle():
    """Le milieu de la compo : ce que montre la compo posée n'a pas de calque ici"""
    return at.patch(340, 260, 860, 500)


nesting = Course("precomp", "Une compo dans une compo", two_layers, [
    Step("Choisis deux calques", "Clique sur Orange, puis ‹Maj›+clic sur Bleu.",
         lambda: at.label("Orange") + at.label("Bleu"), picked, lambda was, now: len(now) == 2 and now != was, lambda: every(loose(), pick())),
    Step("Précompose", "Clic droit sur l'un des deux, puis Précomposer dans une compo à part. Valide avec OK.",
         lambda: at.label("Orange") + at.label("Bleu"), lambda: bool(nested()), yes, lambda: every(loose(), pick("Orange", "Bleu"))),
    Step("Bouge-la d'un bloc", "La nouvelle compo est posée ici comme un seul calque. Tire-la.",
         middle, place_of, lambda was, now: now and now != was, lambda: every(nest(), take("SELECT"))),
    Step("Défais-la", "Clic droit sur sa ligne, puis Défaire la précomposition. Ses calques reviennent, à la même place.",
         lambda: at.label(nested_row()), lambda: bool(nested()), off, nest),
], end="Double-clique sur une compo posée pour l'ouvrir. Une même compo peut servir plusieurs fois.", tip="Précomposer deux calques, puis défaire la précomposition")


# ================================================================ Les points d'un tracé
def one_square(s):
    shape("Carré", "RECT", 300, (640, 360), at.SKY)


def path():
    """Les points du carré et leurs poignées"""
    o = obj("Carré")
    return pen_points.read(o.data) if o else []


def corners():
    return tuple(tuple(round(v, 3) for v in p[0][:2]) for q in path() for p in q["pts"])


def bends():
    """Combien de points ont des poignées"""
    return sum(any(pen_points.drawn(q, i, h) for h in p[1:3]) for q in path() for i, p in enumerate(q["pts"]))


def opened(free=False):
    """Le carré, ses points montrés ; free : aucun n'est choisi"""
    done = pick("Carré")
    if hold() != "TRACE" or points_trace.sel["o"] != getattr(obj("Carré"), "name", ""):
        take("SELECT")
        bpy.ops.nemo_kit.points_edit()
    if free:
        points_trace.sel["pts"] = set()
    return done


points = Course("points", "Modifier un tracé", one_square, [
    Step("Montre ses points", "Double-clique sur le carré : les points de son tracé apparaissent.",
         lambda: at.layer("Carré"), hold, lambda was, now: now == "TRACE" != was, lambda: every(pick(), take("SELECT"))),
    Step("Tire un point", "Prends un coin et tire-le. Un bord se tire aussi.",
         lambda: at.layer("Carré", 26), corners, None, lambda: opened(True)),
    Step("Arrondis un coin", "‹Alt›+clic sur un point : l'angle devient une courbe, avec deux poignées à tirer.",
         lambda: at.layer("Carré", 26), bends, bigger, lambda: opened(True)),
    Step("Prends-en plusieurs", "Tire un rectangle autour de deux points, ou fais ‹Maj›+clic. Ils bougeront ensemble.",
         lambda: at.layer("Carré", 40), lambda: len(points_trace.sel["pts"]), lambda was, now: now >= 2 and now > was, lambda: opened(True)),
    Step("Reviens au calque", "Clique à côté de la forme, ou appuie sur ‹V›.",
         lambda: at.framed(), hold, lambda was, now: now == "SELECT" != was, opened),
], end="‹Suppr› enlève les points choisis. Si le tracé est animé, une clé se pose.", tip="Double-cliquer une forme pour déplacer et arrondir ses points")


# ================================================================ Forme ou masque
def big_sun(s):
    shape("Soleil", "ELLIPSE", 420, (640, 360), at.SUN)


def shape_tool():
    return take("RECT") if hold() not in outils_familles.SHAPES else False


def draws():
    """Forme ou Masque : ce que donnera le prochain geste"""
    return pen_choix.fait(bpy.context)


def ready(what):
    """Le soleil choisi, un outil de forme en main, et ce choix"""
    done = pick("Soleil")
    shape_tool()
    if draws() != what:
        pen_choix.pose(bpy.context, what)
    return done


def cuts():
    o = obj("Soleil")
    return len(caches.drawn(o)) if o else 0


masking = Course("masque", "Forme ou masque", big_sun, [
    Step("Choisis le calque", "Clique sur le soleil : c'est lui qu'on va découper.",
         lambda: at.layer("Soleil"), is_picked("Soleil"), yes, lambda: every(pick(), take("SELECT"))),
    Step("Prends une forme", "Clique sur l'outil Forme. La plume marche aussi.",
         lambda: at.tool("SHAPE"), lambda: hold() in outils_familles.SHAPES, yes, lambda: every(pick("Soleil"), take("SELECT"))),
    Step("Choisis Masque", "Un calque est choisi : ces deux boutons disent ce que tu dessines. Clique sur Masque.",
         lambda: at.choice(), draws, lambda was, now: now == pen_choix.MASQUE != was, lambda: ready(pen_choix.FORME)),
    Step("Dessine le masque", "Tire un cadre sur le soleil : il ne reste que ce qui est dedans.",
         lambda: at.framed(), cuts, bigger, lambda: ready(pen_choix.MASQUE)),
    Step("Reviens à Forme", "Clique sur Forme : la prochaine aura son propre calque.",
         lambda: at.choice(), draws, lambda was, now: now == pen_choix.FORME != was, lambda: ready(pen_choix.MASQUE)),
], end="Le masque suit son calque partout. Ses réglages sont sous le calque, dans la timeline.", tip="Découper un calque, ou dessiner à côté")


# ================================================================ Modes de fusion
def sky_and_sun(s):
    shape("Ciel", "RECT", 640, (550, 360), at.SKY)
    shape("Soleil", "ELLIPSE", 560, (720, 360), at.SUN)


def mode():
    o = obj("Soleil")
    return o.active_material.ak_mode if o and o.active_material else ""


def veil():
    """L'opacité du soleil, à la tête de lecture"""
    o = obj("Soleil")
    v = pose_of(o, OPA) if o else 100
    return v[0] if isinstance(v, tuple) else v


def blend(k):
    o = obj("Soleil")
    if not o or mode() == k:
        return False
    o.active_material.ak_mode = k
    return True


def try_modes():
    """En Blender 5.2, la compo ne montre pas les modes : le rendu, si"""
    if modes_survol.LIVE:
        return "Ouvre cette liste et passe sur les modes : la compo montre chacun. Clique sur celui qui te plaît."
    return "Ouvre cette liste et choisis un mode. Avec ce Blender, il se voit au rendu."


blending = Course("fusion", "Modes de fusion", sky_and_sun, [
    Step("Choisis le calque du dessus", "Clique sur Soleil. Son mode dit comment il se mélange à ce qui est dessous.",
         lambda: at.label("Soleil"), is_picked("Soleil"), yes, lambda: pick()),
    Step("Essaie les modes", try_modes,
         lambda: at.column("Soleil", "mode", 60) + at.both("Soleil", "Ciel"), mode, lambda was, now: now != was and now != "NORMAL", lambda: every(pick("Soleil"), blend("NORMAL"))),
    Step("Dose le mélange", "Baisse l'opacité du calque : le mode s'atténue.",
         lambda: at.value("Soleil", OPA) + at.both("Soleil", "Ciel"), veil, lambda was, now: now < was, lambda: every(blend("MULTIPLY") if mode() == "NORMAL" else False, show("Soleil", OPA))),
    keeping,
    Step("Reviens à Normal", "Rouvre la liste et choisis Normal, tout en haut.",
         lambda: at.column("Soleil", "mode", 60) + at.both("Soleil", "Ciel"), mode, lambda was, now: now == "NORMAL" != was, lambda: every(pick("Soleil"), blend("MULTIPLY") if mode() == "NORMAL" else False)),
], end="Tant que tu n'as pas cliqué, rien n'est écrit : ‹Échap› referme la liste.", tip="Voir chaque mode dans la compo avant de choisir")
