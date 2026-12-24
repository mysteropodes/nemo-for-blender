"""Le maillage dans la vue : ses points, ses lignes, les points choisis, et sa ligne dans les options d'effet"""
import bpy
import numpy as np
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import fx, fx_maille
from .comp import PX
from .fx_cadre import frame
from .fx_pile import path, stack
from .reperes import T
from .style import rgb

SOFT = 1.1                                              # avec Alt, jusqu'où les voisins suivent, en cases de la grille
picks = {}                                              # {(calque, numéro de l'effet): {rangs des points choisis}}


def chosen(o, i):
    c, r = fx_maille.sides(o, i)
    return {k for k in picks.get((o.name, i), ()) if k < c * r}


def pick(o, i, k, more):
    """Cliquer un point le choisit seul ; avec Maj, il s'ajoute ou s'enlève"""
    S = chosen(o, i)
    picks[o.name, i] = S ^ {k} if more else S if k in S else {k}


def rest(o, i):
    """Les points au repos, dans le calque : tableau (rangées, colonnes, 2)"""
    (x0, y0, x1, y1), (c, r) = frame(o), fx_maille.sides(o, i)
    return np.stack(np.meshgrid(np.linspace(x0, x1, c), np.linspace(y1, y0, r)), -1)


def placed(o, i):
    return rest(o, i) + fx_maille.pose(o, i) * (1 / PX, -1 / PX)


def points(o, i):
    """Comme les autres points d'effet : (effet, réglage, rang, place, sorte)"""
    return [(i, "points", k, Vector((x, y, 0)), "maille") for k, (x, y) in enumerate(placed(o, i).reshape(-1, 2))]


def write(o, i, v):
    """Pose ces écarts, et une clé si la pose est animée"""
    q = next(q for q in fx.FX["maille"][3] if q[0] == "points")
    fx.set_param(o, i, q, tuple(float(x) for x in np.asarray(v).ravel()))
    T().key_if_animated(bpy.context, o, path(i, "points"), None)


def move(o, i, was, x, y, soft):
    """Déplace les points choisis de tant de pixels ; soft : ceux d'à côté suivent, de moins en moins"""
    c, r = fx_maille.sides(o, i)
    P = np.stack(np.meshgrid(np.arange(c), np.arange(r)), -1).reshape(-1, 2).astype(float)
    S = sorted(chosen(o, i))
    d = np.linalg.norm(P[:, None] - P[S][None], axis=-1).min(1)
    w = np.exp(-(d / SOFT) ** 2) if soft else (d < .5).astype(float)
    write(o, i, was + w.reshape(r, c, 1) * (x, y))


def draw(context, p, o, i, u, dark, blue):
    """Les lignes de la grille, telles que la matière les suit"""
    G, (c, r) = placed(o, i), fx_maille.sides(o, i)
    A = fx_maille.weights(np.linspace(0, 1, (c - 1) * 8 + 1), c)
    B = fx_maille.weights(np.linspace(0, 1, (r - 1) * 8 + 1), r)
    for L in [*np.einsum("ak,rkj->raj", A, G), *np.einsum("ak,kcj->caj", B, G)]:
        S = [location_3d_to_region_2d(context.region, context.region_data, o.matrix_world @ Vector((x, y, 0))) for x, y in L]
        if all(S):
            p.line(S, dark[:3] + (.35,), u(2.4))
            p.line(S, blue[:3] + (.9,), u(1))


def dot(p, s, u, on, dark):
    p.dot(s.x, s.y, u(4.5), rgb("3D6BFF") if on else dark[:3] + (.6,), rgb("FFFFFF"), u(1.3))


class AK_OT_mesh_flat(bpy.types.Operator):
    "Remettre à leur place les points choisis, ou tous si aucun n'est choisi"
    bl_idname = "nemo_kit.mesh_flat"
    bl_label = "Remettre à plat"
    bl_options = {"REGISTER", "UNDO"}
    i: bpy.props.IntProperty()

    @classmethod
    def poll(cls, context):
        return context.object is not None and any(k == "maille" for _i, k, _on in stack(context.object))

    def execute(self, context):
        o = context.object
        v, S = fx_maille.pose(o, self.i), chosen(o, self.i)
        v.reshape(-1, 2)[sorted(S) or slice(None)] = 0
        write(o, self.i, v)
        T().redraw()
        return {"FINISHED"}


def ui(c, o, i, q, t):
    """Sa ligne dans les options d'effet"""
    p, r = path(i, q[0]), c.row(align=True)
    keyed = bool(t and t.curves_for(o, p))
    r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=keyed, depress=keyed).path = p
    s = r.split(factor=.44, align=True)
    s.label(text=q[1], translate=False)
    s.operator("nemo_kit.mesh_flat").i = i
    h = c.column(align=True)
    h.active = False
    for x in ("Tirer les points dans la vue.", "Maj+clic : en choisir plusieurs.", "Alt : les voisins suivent."):
        h.label(text=x)


def register():
    bpy.utils.register_class(AK_OT_mesh_flat)


def unregister():
    bpy.utils.unregister_class(AK_OT_mesh_flat)
