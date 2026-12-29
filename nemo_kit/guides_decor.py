"""Le décor en perspective dans la vue : une pièce, une rue ou un immeuble quadrillés, qu'on règle en tirant leurs coins, l'horizon et les points de fuite.
Il prolonge le guide de perspective (guides2d.py), se règle au même bouton de la barre flottante, et ne se voit jamais au rendu. Le calcul est dans perspective.py."""
import math
import bpy
import gpu
import numpy as np
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, IntVectorProperty, PointerProperty
from gpu_extras.batch import batch_for_shader
from . import perspective as calcul
from .perspective_suit import Suite, marque

VERS = ("E0702B", "13917A", "2F7FE0")                   # la couleur de chaque direction : vers la gauche, debout, vers la droite ou le fond
HORIZON, COIN, GENS = "FFC850", "3F6BF5", "8F7FA6"
SORTES = (("OFF", "Sans décor"), ("ROOM", "Pièce"), ("STREET", "Rue"), ("BUILD", "Immeuble"))
CHAMPS = ("kind", "bas", "haut", "f", "f0", "eye", "cale", "L", "taille", "pose", "pivot")
remet = []                                              # guides2d y met ce qui donne leur place de départ aux autres guides
geste = {"suite": None, "bon": None, "depart": None}
_muet = [False]                                         # le kit écrit lui-même : les réglages ne répondent pas
_vu = {}


def _choisi(d, c):
    if _muet[0]:
        return
    s = d.id_data
    f = s.ak_flot
    if d.kind == "OFF":
        return
    if not f.done:
        remet[0](f, s)
    charge(s)
    f.persp, f.force = True, 100


def _profond(d, _c):
    if _muet[0]:
        return
    s = d.id_data
    D = lit(s)
    if D is None:
        return
    D.f = d.f0
    E = calcul.bouge(D, f=d.f) if D.n == 1 else None
    if E is None:
        with muet():
            d.f = d.f0
        return
    change(s, D, E)


def _caler(d, _c):
    D = lit(d.id_data)
    if D is not None and d.cale:
        ecrit(d.id_data, D)
        with muet():
            d.L = calcul.lignes(D).ravel().tolist() + [0] * (0 if D.n > 1 else 8)


class Perso(bpy.types.PropertyGroup):
    at: FloatVectorProperty(size=2)                     # sa place sur le sol, depuis le point d'attache


class Decor2d(bpy.types.PropertyGroup):
    kind: EnumProperty(name="Décor", items=[(k, n, "") for k, n in SORTES], default="OFF", update=_choisi)
    bas: FloatVectorProperty(size=3)
    haut: FloatVectorProperty(size=3)
    f: IntProperty(name="Profondeur", default=1250, min=200, max=8000, update=_profond)
    f0: IntProperty(default=1250)
    eye: FloatProperty(name="Hauteur de l'œil", default=1.6, min=.1, max=60)
    grille: BoolProperty(name="Quadrillage", default=True)
    suit: BoolProperty(name="Le dessin suit", default=True)
    cale: BoolProperty(name="Caler sur une image", update=_caler)
    L: FloatVectorProperty(size=16)
    taille: IntVectorProperty(size=2)                   # la compo pour laquelle il est réglé : agrandie, le décor reste au milieu avec le dessin
    pose: FloatVectorProperty(size=2)                   # plongée et penché, quand il n'y a qu'une fuite ; sinon les fuites les disent
    pivot: FloatVectorProperty(size=11)                 # autour de quoi l'œil tourne (perspective_vue.pivot)
    gens: CollectionProperty(type=Perso)


class muet:
    def __enter__(self):
        self.avant, _muet[0] = _muet[0], True

    def __exit__(self, *_a):
        _muet[0] = self.avant


# ---------------------------------------------------------------- lire et écrire
def allume(s):
    return s.ak_flot.persp and s.ak_perspective.kind != "OFF"


def lit(s):
    """Le décor de cette compo, ou rien"""
    d, f = s.ak_perspective, s.ak_flot
    return calcul.Decor(d.kind, f.pmode, np.array((f.v1, f.v2, f.v3)) + marge(s), d.f, d.bas, d.haut, d.eye, s.render.resolution_x, s.render.resolution_y, d.pose) if d.kind != "OFF" else None


def marge(s):
    """Ce que la compo a gagné de chaque côté depuis que le décor est réglé, en pixels"""
    w, h = s.ak_perspective.taille
    return np.array(((s.render.resolution_x - w) / 2, (s.render.resolution_y - h) / 2)) if w else np.zeros(2)


def bouts(s):
    """Les bouts des lignes de calage"""
    return np.array(s.ak_perspective.L).reshape(8, 2) + marge(s)


def ecrit(s, D):
    d, f = s.ak_perspective, s.ak_flot
    with muet():
        d.L = bouts(s).ravel().tolist()
        d.taille = D.w, D.h
        d.kind, f.pmode, d.bas, d.haut, d.f = D.sorte, str(D.n), D.bas, D.haut, round(D.f)
        d.f0, d.eye, d.pose = d.f, D.oeil, D.pose
        f.v1, f.v2, f.v3 = D.V


def charge(s, n=None):
    """Le décor de départ de cette sorte. n : garder ce nombre de points de fuite"""
    d = s.ak_perspective
    w, h = s.render.resolution_x, s.render.resolution_y
    D = calcul.croquis(calcul.accorde(d.kind, n) if n else d.kind, w, h, n)
    D.oeil = d.pivot[2] * d.eye / d.haut[1] if d.pivot[3] > 0 else d.eye      # vu d'ailleurs, l'œil a bougé : reprendre sa hauteur d'avant
    d.pivot = (0,) * 11
    ecrit(s, D)
    with muet():
        d.cale = False


def remis(s):
    """Réinitialiser, ou changer le nombre de points de fuite, quand un décor est en place → vrai si c'est fait"""
    if _muet[0]:
        return True
    d = s.ak_perspective
    if d.kind == "OFF":
        return False
    charge(s, s.ak_flot.pmode)
    return True


def change(s, D, E, tout=True):
    """Le décor passe de D à E, et le dessin le suit"""
    ecrit(s, E)
    if s.ak_perspective.suit:
        if geste["depart"] is None:
            Suite(s, D).pose(lit(s), tout)
            return
        geste["suite"] = geste["suite"] or Suite(s, geste["depart"])
        geste["suite"].pose(lit(s), tout)


# ---------------------------------------------------------------- les poignées
def poignees(s):
    """[(nom, place, couleur)]"""
    D, d = lit(s), s.ak_perspective
    if s.ak_flot.lock:
        return []
    V = [(f"v{i + 1}", tuple(D.V[i]), HORIZON if D.n == 1 else VERS[(0, 2, 1)[i]]) for i in range(D.n)]
    if d.cale:
        L = bouts(s)
        return V + [(f"f{i}", tuple(L[i]), VERS[0 if i < 4 else 2]) for i in range(8 if D.n > 1 else 4)]
    o, r = calcul.horizon(D)
    x = D.w * .95
    out = V + [("horizon", (x, o[1] + (x - o[0]) * r[1] / r[0]), HORIZON)]
    C = calcul.camera(D)
    if C is None:
        return out
    for i, g in enumerate(d.gens):
        z = calcul.debout(D, C, *g.at)
        if z:
            out.append((f"g{i}", tuple(z[0]), GENS))
    return out + [(f"d{i}", tuple(p), COIN) for i, p in enumerate(calcul.lieu(C, x) for x in calcul.coins(D)) if p is not None]


def prise(s):
    """Ce qu'il faut pour revenir en arrière"""
    d = s.ak_perspective
    geste.update(suite=None, bon=None, depart=lit(s) if allume(s) else None)
    return [(k, tuple(v) if hasattr(v := getattr(d, k), "__len__") and not isinstance(v, str) else v) for k in CHAMPS], [tuple(g.at) for g in d.gens], s.ak_flot.pmode


def rend(s, avant):
    d = s.ak_perspective
    with muet():
        for k, v in avant[0]:
            setattr(d, k, v)
        s.ak_flot.pmode = avant[2]                      # un regard qui plonge ajoute le troisième point de fuite
        for g, at in zip(d.gens, avant[1]):
            g.at = at


def lache(s, avant, stop):
    """La main lâche : tout le dessin suit, ou rien n'a changé"""
    if geste["depart"] is not None and geste["suite"]:
        if stop:
            geste["suite"].rend()
        else:
            geste["suite"].pose(lit(s), True)
    if stop:
        rend(s, avant)
    geste.update(suite=None, bon=None, depart=None)


def bouge(s, nom, dx, dy, libre=False):
    """Déplace une poignée du décor. libre : la fuite quitte l'horizon, qui penche"""
    D, d, t = lit(s), s.ak_perspective, np.array((dx, dy), float)
    if nom[0] == "g":
        return promene(s, D, int(nom[1:]), t)
    if nom[0] == "f":
        i, L = int(nom[1:]), bouts(s)
        L[i] += t
        d.L = (L - marge(s)).ravel().tolist()
        E = calcul.cale(D, L.reshape(4, 2, 2))
    elif nom[0] == "d":
        i = int(nom[1:])
        E = calcul.tire(D, i, calcul.lieu(calcul.camera(D), calcul.coins(D)[i]) + t)
    else:
        V = D.V.copy()
        if nom == "horizon":
            V[:] += (0, dy)
        else:
            i, c = int(nom[1:]) - 1, np.array((D.w, D.h)) / 2
            dehors = np.any(np.abs(V[i] - c) > c)
            t = t * (1 + np.linalg.norm(V[i] - c) / (1500 * D.u) if dehors else 1)      # hors de la vue, la poignée reste au bord : la main n'a pas la place d'aller loin
            if D.n > 1 and i < 2 and not libre:
                r = calcul.horizon(D)[1]
                t = r * float(t @ r)
            V[i if D.n > 1 else slice(None)] += t
        E = calcul.bouge(D, V)
    if E is None:                                       # impossible à voir ainsi : le décor attend là où il était encore possible
        E = geste["bon"]
        if E is None:
            return None
    geste["bon"] = E
    if nom[0] == "d":                                   # les personnages ne bougent pas avec le coin
        r = D.attache() - E.attache()
        for g in d.gens:
            g.at = g.at[0] + r[0], g.at[1] + r[2]
    change(s, D, E, geste["depart"] is None)
    return E


def promene(s, D, i, t):
    C, r, g = calcul.camera(D), D.attache(), s.ak_perspective.gens[i]
    z = calcul.debout(D, C, *g.at)
    p = calcul.touche(C, z[0] + t, 1, r[1]) if z else None
    if p is not None and np.linalg.norm(p) < 90:
        g.at = p[0] - r[0], p[2] - r[2]


def ajoute(s):
    """Un personnage de plus, sur le sol, là où il se voit"""
    D = lit(s)
    C, r, d = calcul.camera(D), D.attache(), s.ak_perspective
    n = len(d.gens)
    for x, y in ((-.13 + n * .05, .3), (.05 + n * .03, .39), (0, .46), (0, .49)):
        p = calcul.touche(C, ((.5 + (x + .5) % 1 - .5) * D.w, (.5 + y) * D.h), 1, r[1])
        if p is not None and calcul.debout(D, C, p[0] - r[0], p[2] - r[2]):
            d.gens.add().at = p[0] - r[0], p[2] - r[2]
            return True
    return False


# ---------------------------------------------------------------- les traits
def branches(s, a):
    """[(direction, couleur)] que peut suivre un trait parti de a"""
    return [(q, VERS[k]) for q, k in calcul.axes(lit(s), np.asarray(a, float))]


def tient(s, o, dr, rows, k):
    """Les traits qui viennent d'être posés, k par geste, tiennent à leur face"""
    if allume(s):
        marque(s, lit(s), o, dr, rows, k)


# ---------------------------------------------------------------- dans la vue
def _calcule(D, grille):
    """Tout ce qui se dessine, en pixels de la compo ; gardé tant que rien ne change"""
    cle = (D.sorte, D.n, D.V.tobytes(), D.f, D.bas.tobytes(), D.haut.tobytes(), D.oeil, D.w, D.h, D.pose.tobytes(), grille)
    if cle not in _vu:
        _vu.clear()
        C = calcul.camera(D)
        _vu[cle] = None if C is None else [(n, *calcul.quadrille(D, C, n, grille)) for n in calcul.faces(D)]
    return _vu[cle]


def _aplat(P, col):
    if len(P) > 2:
        gpu.state.blend_set("ALPHA")
        sh = gpu.shader.from_builtin("UNIFORM_COLOR")
        sh.uniform_float("color", col)
        batch_for_shader(sh, "TRI_FAN", {"pos": [(float(x), float(y), 0.0) for x, y in P]}).draw(sh)


def _personne(p, a, b, col):
    """Une silhouette, des pieds a à la tête b, à l'écran"""
    a, b = np.array(a), np.array(b)
    v = b - a
    h, w = float(np.linalg.norm(v)), np.array((v[1], -v[0]))
    q = lambda x, y: tuple(a + v * y + w * x)
    p.dot(*q(0, .925), h * .075, col)
    p.line([q(0, .55), q(0, .74)], col, h * .16)
    for c in (-1, 1):
        p.line([q(c * .035, .5), q(c * .045, .04)], col, h * .075)
        p.line([q(c * .085, .76), q(c * .125, .47)], col, h * .05)


def dessine(p, s, at, box, u, rgb, dedans, pointille):
    """Le quadrillage, l'horizon, les personnages et les lignes de calage. dedans, pointille : les outils de guides2d"""
    D, d = lit(s), s.ak_perspective
    cadre, L = (0, 0, D.w, D.h), _calcule(D, d.grille)

    def trait(a, b, col, w, points=False, bord=None):
        q = dedans(a, b, bord) if bord else (a, b)
        q = dedans(at(q[0]), at(q[1]), box) if q else None
        if q:
            pointille(p, *q, col, w, u(6), u(5)) if points else p.line(q, col, w)
    if L is None:
        return
    for n, _t, P in L:
        _aplat([at(q) for q in calcul.rogne(list(P), *cadre)] if len(P) else (), rgb("E8B04A" if n == calcul.SOL else "8FA6D8")[:3] + (.14 if n == calcul.SOL else .07,))
    for _n, T, _p in L:
        for a, b, k, bord in T:
            trait(a, b, rgb(VERS[k])[:3] + (.95 if bord else .4,), u(1.6 if bord else 1), bord=cadre)
    o, r = calcul.horizon(D)
    trait(o - r * 2e4, o + r * 2e4, rgb(HORIZON)[:3] + (.8,), u(1.4))
    C = calcul.camera(D)
    for g in d.gens:
        z = calcul.debout(D, C, *g.at)
        if z:
            _personne(p, at(z[0]), at(z[1]), rgb(GENS))
    if d.cale:
        L = bouts(s).reshape(4, 2, 2)
        for i in range(4 if D.n > 1 else 2):
            col = rgb(VERS[0 if i < 2 else 2])
            trait(L[i, 0], D.V[0 if i < 2 else 1], col[:3] + (.7,), u(1.2), True)
            trait(L[i, 0], L[i, 1], col, u(2.6))


# ---------------------------------------------------------------- la barre flottante
def rangees(s):
    """Les réglages du décor, sous ceux de la perspective"""
    d = s.ak_perspective
    out = [[("pick", "d.kind", SORTES)]]
    if d.kind != "OFF":
        n = s.ak_flot.pmode
        out += [[("bool", "d.suit", "Le dessin suit"), ("bool", "d.grille", "Quadrillage"), ("bool", "d.cale", "Caler sur une image"), *([("step", "d.f", "Profondeur", 200, 8000, 50, "")] if n == "1" else [])],
                [("step", "d.eye", "Hauteur de l'œil", .2, 40, .1, " m"), ("do", "D_MAN", "Ajouter un personnage"), *([("do", "D_SANS", "Retirer")] if len(d.gens) else [])]]
    return out


class AK_OT_decor2d(bpy.types.Operator):
    "Un décor en perspective sur la compo, pour dessiner dedans"
    bl_idname = "nemo_kit.decor2d"
    bl_label = "Décor en perspective"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("ROOM", "Pièce", ""), ("STREET", "Rue", ""), ("BUILD", "Immeuble", ""), ("OFF", "Sans décor", ""), ("CALE", "Caler sur une image", ""),
                            ("D_MAN", "Ajouter un personnage", ""), ("D_SANS", "Retirer le dernier personnage", "")])

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get("ak_compo"))

    def execute(self, context):
        s = context.scene
        d = s.ak_perspective
        if self.do in ("ROOM", "STREET", "BUILD", "OFF"):
            d.kind = self.do
        elif d.kind == "OFF":
            self.report({"WARNING"}, "Choisir d'abord un décor : pièce, rue ou immeuble")
            return {"CANCELLED"}
        elif self.do == "CALE":
            d.cale = not d.cale
        elif self.do == "D_SANS":
            d.gens.remove(len(d.gens) - 1)
        elif not ajoute(s):
            self.report({"WARNING"}, "Le sol ne se voit pas : baisser l'horizon ou remonter le coin du décor")
            return {"CANCELLED"}
        for a in context.screen.areas if context.screen else ():
            if a.type == "VIEW_3D":
                a.tag_redraw()
        return {"FINISHED"}


FIND = [(n, e, "nemo_kit.decor2d", {"do": k}, 0) for k, n, e in (("ROOM", "Décor en perspective : pièce", "Perspective background, room, board, storyboard, layout"),
        ("STREET", "Décor en perspective : rue", "Perspective background, street, one point"), ("BUILD", "Décor en perspective : immeuble", "Perspective background, building, three points"),
        ("CALE", "Décor en perspective : caler sur une image", "Match photo, camera match"), ("D_MAN", "Décor en perspective : ajouter un personnage", "Scale figure, mannequin"),
        ("OFF", "Retirer le décor en perspective", "Remove perspective background"))]
classes = (Perso, Decor2d, AK_OT_decor2d)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_perspective = PointerProperty(type=Decor2d)


def unregister():
    del bpy.types.Scene.ak_perspective
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
