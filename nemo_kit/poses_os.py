"""Des poses qui suivent un os : le coude plie, et le dessin se corrige avec lui. Le curseur de poses se tire tout seul, d'après l'angle.
Deux pilotes simples de Blender : l'un lit l'angle (jeu_os.py), l'autre place le curseur. Le fichier se rend sans le kit, scripts interdits."""
import json
import bpy
from bpy.props import EnumProperty
from . import bench, jeu, jeu_os
from .poses_faites import HAND, KEY, KIND, SIDE, build, chosen, ties
from .reperes import T

ANGLE, DE, A = "ak_poses_angle", "ak_poses_de", "ak_poses_a"
CRANS = "ak_poses_crans"                                # où tombe chaque pose entre « De » et « À », de 0 à 1
CHEMIN = f'["{ANGLE}"]'
MOINS = 2.0                                             # un os qui tourne moins, en degrés, ne dit rien de la plage
_choix = []


# ---------------------------------------------------------------- ce qu'un curseur peut suivre
def suiveurs(scene, h):
    return {o for o in scene.objects if any(o.get(HAND + t) == h for t in ties(o))} if h else set()


def cibles(scene, h, L=()):
    """Les os et les rotations, sauf ce que le curseur fait bouger lui-même : ni ses calques, ni ceux qu'il va prendre, ni ce qui leur est attaché"""
    mus = suiveurs(scene, h) | set(L)
    def pris(x):
        while x is not None:
            if x in mus:
                return True
            x = x.parent
        return False
    return [(k, nom, x) for k, nom, x in jeu_os.cibles(scene, h) if KIND not in x and not (k.startswith("ROT") and pris(bpy.data.objects[k.split("\n")[1]]))]


def angles(scene, h, X):
    """L'angle suivi, à chacun de ces instants"""
    now, out = scene.frame_current_final, []
    for x in X:
        scene.frame_set(int(x // 1), subframe=x % 1)
        out.append(h.evaluated_get(bpy.context.evaluated_depsgraph_get())[ANGLE])
    scene.frame_set(int(now // 1), subframe=now % 1)
    return out


def plage(V):
    """(de, à, crans) d'après l'angle de l'os à chaque pose. S'il ne tourne pas d'un seul côté, les poses se rangent à égale distance"""
    n = len(V)
    egaux = [k / (n - 1) for k in range(n)]
    if abs(V[-1] - V[0]) < MOINS:
        return 0.0, 90.0, egaux
    U = [(v - V[0]) / (V[-1] - V[0]) for v in V]
    return V[0], V[-1], U if all(b - a > .001 for a, b in zip(U, U[1:])) else egaux


# ---------------------------------------------------------------- suivre, lâcher
def suit(h):
    return h is not None and ANGLE in h


def suivre(scene, h, cle, X):
    """Le curseur h suit cet os. X : les instants de ses poses, où se lit l'angle qui leur va"""
    h[ANGLE] = 0.0
    if not jeu_os.branche(h, CHEMIN, cle):
        del h[ANGLE]
        return False
    a, b, U = plage(angles(scene, h, X))
    for k, v, d in ((DE, a, "Angle de l'os à la première pose"), (A, b, "Angle de l'os à la dernière pose")):
        h[k] = v
        h.id_properties_ui(k).update(min=-360.0, max=360.0, soft_min=-180.0, soft_max=180.0, precision=0, description=d)
    h[CRANS] = json.dumps(U)
    range_(h)
    return True


def range_(h):
    """Le pilote de la place du curseur : l'angle dans la plage, lu au plus près de son milieu, puis la pose qui va avec"""
    jeu.lache(h, "location")
    fc = h.driver_add("location", 0)
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    d = fc.driver
    d.type = "SCRIPTED"
    for n, q in (("x", ANGLE), ("a", DE), ("b", A)):
        v = d.variables.new()
        v.name = n
        v.targets[0].id, v.targets[0].data_path = h, f'["{q}"]'
    d.expression = "(x-360*floor((x-(a+b)/2+180)/360)-a)/(b-a or 1)"
    P, U = fc.keyframe_points, json.loads(h[CRANS])
    while len(P):
        P.remove(P[0], fast=True)
    for n, u in enumerate(U):
        P.insert(u, -SIDE + 2 * SIDE * n / (len(U) - 1), options={"FAST"}).interpolation = "LINEAR"
    fc.extrapolation = "CONSTANT"
    fc.update()
    h.update_tag()


def lacher(h):
    """Le curseur se tire de nouveau à la main, et reste où il est"""
    x = h.evaluated_get(bpy.context.evaluated_depsgraph_get()).location.x
    jeu.lache(h, CHEMIN)
    jeu.lache(h, "location")
    for k in (ANGLE, DE, A, CRANS):
        h.pop(k, None)
    h.location.x = max(-SIDE, min(SIDE, x))
    h.update_tag()


# ---------------------------------------------------------------- le bouton
def curseur(context):
    """Le curseur choisi, ou celui que suivent les calques choisis"""
    for o in bench.picked(context, True):
        h = (o if o.parent and KIND in o.parent else next((c for c in o.children if KIND in c), None)) if KIND in o else next((o.get(HAND + t) for t in ties(o)), None)
        if h is not None and h[KIND] == "SLIDER":
            return h
    return None


def _a_faire(context):
    """(curseur, calques, instants, clés) : un curseur qui a déjà ses poses, sinon les clés dont on va en faire un"""
    h = curseur(context)
    if h is not None and suiveurs(context.scene, h):
        return h, [], (), None
    return (h, *chosen(context))


def _cibles(_self, context):
    h, L, _x, _p = _a_faire(context) if context else (None, [], (), None)
    _choix[:] = [(k, f"{x.name} · {nom}", "") for k, nom, x in cibles(context.scene, h, L)] if context else []
    return _choix


class AK_OT_poses_os(bench.Op, bpy.types.Operator):
    "Les poses suivent un os : les clés choisies deviennent des poses, et l'angle de l'os passe de l'une à l'autre"
    bl_idname = "nemo_kit.poses_os"
    bl_label = "Poses qui suivent un os"
    bl_property = "cible"
    cible: EnumProperty(items=_cibles, name="À suivre")

    def invoke(self, context, _event):
        h, _l, X, _p = _a_faire(context)
        if len(X) < 2 and not (h and suiveurs(context.scene, h)):
            return self.no("Poser d'abord deux clés ou plus sur le calque à corriger : une par pose, aux images où l'os a l'angle qui va avec")
        if not _cibles(self, context):
            return self.no("Rien à suivre ici : pose un os avec Shapper, ou fais tourner un calque")
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        s = context.scene
        h, L, X, P = _a_faire(context)
        if not (h and suiveurs(s, h)):
            if len(X) < 2:
                return self.no("Un curseur demande au moins deux instants avec des clés : une pose par instant")
            if len(X) > 40:
                return self.no(f"{len(X)} instants avec des clés : 40 poses au plus")
            h, _n, lost = build(context, L, "SLIDER", X, P, h)
            if h is None:
                return self.no("Aucune clé utilisable. " + " ; ".join(lost[:3]))
        else:
            D = [json.loads(o[KEY + t]) for o in suiveurs(s, h) for t in ties(o) if o.get(HAND + t) == h]
            X = sorted({round(k[0], 2) for d in D for c in d["k"] for k in c["k"]})
        if suit(h):
            lacher(h)
        if not suivre(s, h, self.cible, X):
            return {"CANCELLED"}
        T().pick(context, [h])
        context.view_layer.update()
        bench.redraw()
        self.report({"INFO"}, f"{h.parent.name} suit {jeu_os.qui(h, CHEMIN)}, de {h[DE]:.0f}° à {h[A]:.0f}°")
        return {"FINISHED"}


class AK_OT_poses_os_libre(bench.Op, bpy.types.Operator):
    "Ne plus suivre l'os : le curseur se tire de nouveau à la main"
    bl_idname = "nemo_kit.poses_os_free"
    bl_label = "Ne plus suivre l'os"

    @classmethod
    def poll(cls, context):
        return suit(curseur(context))

    def execute(self, context):
        lacher(curseur(context))
        bench.redraw()
        return {"FINISHED"}


def volet(l, h):
    """Dans le volet du contrôleur, sous le curseur"""
    if h[KIND] != "SLIDER":
        return
    c = l.column(align=True)
    if not suit(h):
        c.operator("nemo_kit.poses_os", text="Suivre un os…", icon="BONE_DATA")
        return
    nom = jeu_os.qui(h, CHEMIN)
    r = c.row(align=True)
    r.alert = nom is None
    r.label(text=nom or "L'os suivi a disparu", icon="BONE_DATA", translate=nom is None)
    r.operator("nemo_kit.poses_os_free", text="", icon="X")
    r = c.row(align=True)
    r.use_property_split = False
    r.prop(h, f'["{DE}"]', text="De")
    r.prop(h, f'["{A}"]', text="À")


FIND = [("Poses qui suivent un os", "smart bones, os intelligent, corriger le coude, pli, articulation, driver, piloter", "nemo_kit.poses_os", {}, 0)]
classes = (AK_OT_poses_os, AK_OT_poses_os_libre)

