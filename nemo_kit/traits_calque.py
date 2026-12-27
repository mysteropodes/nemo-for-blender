"""Envoyer des traits sur un autre calque de dessin, ou sur un nouveau, sans qu'ils bougent à l'écran : trait d'un côté, couleur de l'autre, un bras à part…
Le calque qui reçoit garde ses dessins : s'il tenait une image plus ancienne, elle est recopiée ici d'abord, et rien ne change avant"""
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import anim2d, bucket, dossiers_lus, liens, paint, reperes
from .empile import sync_stack
from .reperes import T, in_comp
from .traits_pose import add, plane, take

NEW = "NOUVEAU"
WHAT = (("CHOSEN", "Les traits choisis", "Sans rien de choisi : tout le dessin"), ("LINES", "Tous les traits", "Le contour, sans les aplats"), ("FILLS", "Tous les aplats", "La couleur, sans le contour"))


def rows_of(dr, what):
    """Les numéros des traits à envoyer"""
    n = len(dr.strokes)
    if what == "CHOSEN":
        return [i for i in range(n) if dr.strokes[i].select] or list(range(n))
    return [i for i in range(n) if (dr.strokes[i].material_index == paint.FILL) == (what == "FILLS")]


def scale(o):
    return abs(o.matrix_world.to_2x2().determinant()) ** .5


def carry(src, a, b, scene):
    """Met ces traits aux mesures du calque b : même place, même épaisseur à l'écran"""
    go, home = plane(a, scene)[0], plane(b, scene)[1]
    for k, (kind, domain, v) in list(src["attrs"].items()):
        if k in {"position", "handle_left", "handle_right"}:
            src["attrs"][k] = kind, domain, np.c_[home(go(v)), v[:, 2]].astype(np.float32)
        elif k == "radius":
            src["attrs"][k] = kind, domain, (v * scale(a) / max(scale(b), 1e-9)).astype(np.float32)
    return src


def ready(o, f):
    """Le dessin de ce calque à l'image f même : créé vide, ou copié de celui qui s'y voyait"""
    ks = anim2d.keys(o)
    if f not in ks:
        h = anim2d.holder(ks, f)
        anim2d.copy_key(o, h, f) if h is not None else anim2d.blank(o, f)
    lay = o.data.layers.active or o.data.layers[0]
    if f not in {q.frame_number for q in lay.frames}:
        lay.frames.new(f)
    return next(q for q in lay.frames if q.frame_number == f).drawing


def send(scene, a, b, f, what="CHOSEN", copy=False):
    """Envoie les traits du dessin clé f du calque a vers le calque b → combien"""
    dr = bucket.shown(a.data.layers.active or a.data.layers[0], f)
    rows = rows_of(dr, what) if dr else []
    if not rows:
        return 0
    src = carry(take(dr, rows), a, b, scene)
    new = ready(b, f)
    end, ks = anim2d.after(anim2d.keys(a), f), anim2d.keys(b)
    if end is not None and (anim2d.after(ks, f) or end + 1) > end:         # les traits ne restent que le temps de leur dessin
        anim2d.copy_key(b, f, end)
        new = ready(b, f)
    n = add(new, src)
    if not copy:
        if liens.free(a, [f]):                          # les dessins liés à celui-ci gardent leurs traits
            dr = bucket.shown(a.data.layers.active or a.data.layers[0], f)
        dr.remove_strokes(indices=rows)
        anim2d.touch(a)
    anim2d.touch(b)
    return len(n)


def below(a, frames, what):
    """Ces traits sont-ils sous tous ceux qui restent, dans chaque dessin ?"""
    for f in frames:
        dr = bucket.shown(a.data.layers.active or a.data.layers[0], f)
        rows = set(rows_of(dr, what)) if dr else set()
        if rows and len(rows) < len(dr.strokes) and max(rows) > min(set(range(len(dr.strokes))) - rows):
            return False
    return True


def slip_under(scene, b, a):
    """Range le calque b juste sous a : ce qui était dessous dans le dessin le reste"""
    nodes = dossiers_lus.tree(scene)
    up = dossiers_lus.parents(nodes)
    if up.get(a) != up.get(b):
        return
    line = dossiers_lus.branch(nodes, up.get(a))
    mine = next(n for n in line if n[1] == b)
    line.remove(mine)
    line.insert(next(i for i, n in enumerate(line) if n[1] == a) + 1, mine)
    dossiers_lus.commit(scene, nodes)
    sync_stack(scene)


def others(context):
    return [o for o in context.scene.objects if anim2d.drawn(o) and o != context.object and "ak_couleur" not in o and not reperes.backstage(context.scene)]


class AK_OT_traits_calque(bpy.types.Operator):
    "Envoyer des traits sur un autre calque de dessin, sans qu'ils bougent à l'écran"
    bl_idname, bl_label, bl_options = "nemo_kit.traits_calque", "Envoyer sur un autre calque", {"REGISTER", "UNDO"}
    to: StringProperty(name="Calque", options={"SKIP_SAVE"})
    what: EnumProperty(name="Envoyer", items=WHAT)
    every: BoolProperty(name="Sur tous les dessins", description="Tous les dessins clés du calque, pas seulement celui qu'on voit")
    copy: BoolProperty(name="Garder l'original", description="Copier au lieu de déplacer")

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and anim2d.drawn(context.object)

    def execute(self, context):
        s, a, m = context.scene, context.object, context.mode
        ks = anim2d.keys(a)
        now = anim2d.holder(ks, s.frame_current)
        frames = list(ks) if self.every else [now] if now is not None else []
        if m != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        if self.to == NEW:
            b = paint.new_layer(context, a.name + " 2")
            b.matrix_world = a.matrix_world.copy()
            if below(a, frames, self.what):
                slip_under(s, b, a)
        else:
            b = s.objects.get(self.to)
        n = sum(send(s, a, b, f, self.what, self.copy) for f in frames) if anim2d.drawn(b) and b != a else 0
        T().pick(context, [a])
        context.view_layer.objects.active = a
        if m != "OBJECT":
            bpy.ops.object.mode_set(mode={"EDIT_GREASE_PENCIL": "EDIT", "SCULPT_GREASE_PENCIL": "SCULPT_GREASE_PENCIL"}.get(m, "PAINT_GREASE_PENCIL"))
        self.report({"INFO"} if n else {"WARNING"}, f"{n} traits envoyés sur « {b.name} »" if n else "Aucun trait à envoyer")
        T().redraw()
        return {"FINISHED"} if n else {"CANCELLED"}


class AK_MT_traits_calque(bpy.types.Menu):
    bl_idname, bl_label = "AK_MT_traits_calque", "Envoyer sur un autre calque"

    def draw(self, context):
        l = self.layout
        l.operator("nemo_kit.traits_calque", text="Nouveau calque", icon="ADD").to = NEW
        l.separator()
        for o in others(context):
            l.operator("nemo_kit.traits_calque", text=o.name, translate=False).to = o.name


FIND = [("Envoyer les traits sur un autre calque", "Move strokes to layer, distribute to layers, séparer trait et couleur", "nemo_kit.traits_calque", {"to": NEW}, 0)]


def register():
    bpy.utils.register_class(AK_OT_traits_calque)
    bpy.utils.register_class(AK_MT_traits_calque)


def unregister():
    bpy.utils.unregister_class(AK_MT_traits_calque)
    bpy.utils.unregister_class(AK_OT_traits_calque)
