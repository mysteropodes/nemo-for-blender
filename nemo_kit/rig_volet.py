"""Shapper : le volet et ses boutons"""
import json
import bpy
from bpy.props import FloatProperty, StringProperty
from mathutils import Vector
from . import maille_outil, maille_volet, rig, rig_shape
from .comp import PX
from .reperes import T, in_comp
from .rig_choix import pick, picked, verts
from .rig_prise import active, flip, key, layer, limb, state

MODES = (("PIN", "Poser", "Cliquer pour poser les pins l'un après l'autre, du haut du membre vers son bout"), ("MOVE", "Bouger", "Tirer un pin ou plusieurs. Maj pour en ajouter, tirer dans le vide pour encadrer"),
         ("IK", "Bras", "Tirer la main : l'épaule reste en place et le coude se plie. Alt+clic : plier dans l'autre sens"), ("MAGNET", "Aimant", "Pousser les points du tracé pris dans le cercle"),
         ("BONE", "Os", "Pour une image : cliquer pour poser des os à la suite, tirer un os pour le plier. Entrée : autre chaîne"),
         ("PAINT", "Peindre", "Cliquer sur un pin, puis peindre son influence. Alt : retirer. Maj : adoucir. Touches [ et ] : taille du pinceau"))


# ---------------------------------------------------------------- les boutons
def subdivide(o):
    """Un point au milieu de chaque segment, dans toutes les poses du tracé"""
    from . import pen_points, trace
    cu, H = o.data, rig.hand(o)
    P, back = pen_points.read(cu), {}

    def denser(paths):
        for q in paths:
            for a, _b in reversed(pen_points.segments(q)):
                pen_points.insert(q, a, .5)
        return paths
    n = m = 0                                           # les influences réglées à la main suivent leurs points
    for q in P:
        size, old = len(q["pts"]), n
        for i in range(size):
            back[m] = old + i
            m += 2 if i < size - 1 or q["closed"] else 1
        n += size
    ps = pen_points.poses(o)
    v = lambda x, y: Vector((x, y, 0))
    for k, sh in ps.items():
        Q = denser([{"closed": s[0], "pts": [[v(*p[1:3]), v(*p[3:5]), v(*p[5:7]), bool(p[0])] for p in s[1:]], "plume": [trace.wide(p) for p in s[1:]]} for s in sh])
        ps[k] = [[q["closed"], *([int(p[3]), *(round(c, 5) for h in p[:3] for c in h[:2]), *([w] if w else [])] for p, w in zip(q["pts"], q["plume"]))] for q in Q]
    pen_points.write(cu, denser(P))
    if ps:
        o["ak_poses"] = json.dumps(ps)
    if H:
        rig.keep_hand(o, {new: H[old] for new, old in back.items() if old in H})
    if rig.pins(o):
        rig.build(o)


class AK_OT_rig_do(bpy.types.Operator):
    "Shapper"
    bl_idname = "nemo_kit.rig_do"
    bl_label = "Shapper"
    bl_options = {"REGISTER", "UNDO"}
    do: StringProperty()
    value: FloatProperty()
    TIPS = {"CHAIN": "Le prochain pin posé commence un autre membre", "REST": "Remettre les pins choisis, ou tous, à leur place de départ, avec une clé", "DROP": "Supprimer les pins choisis",
            "CLEAR": "Enlever tous les pins et la déformation", "NULL": "Un nul suit chaque pin choisi, ou le point du tracé choisi par Cmd+clic, avec sa rotation. On y attache un autre calque",
            "NULLPOS": "Pareil, sans la rotation", "SUBDIVIDE": "Un point de plus au milieu de chaque segment du tracé, pour l'aimant et les influences", "CORNERS": "Déformer en perspective par ses quatre coins",
            "FLIP": "Plier le coude dans l'autre sens", "AUTO": "Oublier les influences peintes et réglées à la main", "KEYS": "Poser une clé sur tous les pins", "ALL": "Choisir tous les pins", "OPEN": "Ouvrir le volet Shapper"}

    @classmethod
    def description(cls, context, p):
        return cls.TIPS.get(p.do, "")

    def execute(self, context):
        k, o, wm = self.do, layer(context), context.window_manager
        if maille_outil.on(context) and k in {"CHAIN", "DROP", "REST", "KEYS"}:
            return maille_outil.typed(context, k)
        if k == "OPEN":
            from . import panes
            panes.show(context, "Shapper", "R")
            return {"FINISHED"}
        if k == "RADIUS":
            wm.ak_line_radius *= self.value
            return {"FINISHED"}
        if o is None:
            self.report({"WARNING"}, "Choisir d'abord une forme, un texte, une image ou un dessin")
            return {"CANCELLED"}
        L, sel = rig.pins(o), picked(o)
        if k == "CHAIN":
            state["new"], wm.ak_rig_mode = True, "PIN"
        elif k == "REST":
            for c in sel or L:
                c.location, c.rotation_euler = c["ak_rest"], (0, 0, 0)
            key(context, sel or L)
        elif k == "KEYS":
            for c in L:
                c.keyframe_insert("location", frame=context.scene.frame_current)
        elif k == "ALL":
            pick(context, L)
        elif k in {"DROP", "CLEAR"}:
            if k == "DROP" and not sel:
                return {"PASS_THROUGH"}
            rig.remove(o, sel if k == "DROP" else L)
            pick(context, [o])
        elif k in {"NULL", "NULLPOS"}:
            return self.nulls(context, o, sel, k == "NULL")
        elif k == "SUBDIVIDE" and o.type == "CURVE":
            subdivide(o)
        elif k == "CORNERS":
            from . import fx
            fx.add(context, o, "pin")
            fx.rebuild(o)
        elif k == "FLIP":
            A = limb(o, sel[-1]) if sel else None
            if A is None:
                self.report({"INFO"}, "Choisir le bout d'un bras de trois pins")
                return {"CANCELLED"}
            flip(context, A)
        elif k == "AUTO":
            rig.keep_hand(o, {})
            rig_shape.plain(o)
            rig.build(o)
        if T():
            T().redraw()
        return {"FINISHED"}

    def nulls(self, context, o, sel, turn):
        if not rig.pins(o):
            self.report({"INFO"}, "Poser d'abord des pins")
            return {"CANCELLED"}
        V, _A = verts(o)
        i = state["vert"][1] if state["vert"] and state["vert"][0] == o.name and state["vert"][1] < len(V) else None
        if i is not None:
            rig.add_null(context, o, *(V[i] / PX), vert=i, turn=turn, name=f"Suit le point {i + 1} – {o.name}")
        elif sel:
            for c in sel:
                rig.add_null(context, o, *c["ak_rest"][:2], turn=turn, name=f"Suit {c.name}")
        else:
            self.report({"INFO"}, "Choisir un pin, ou Cmd+clic sur un point du tracé")
            return {"CANCELLED"}
        return {"FINISHED"}


# ---------------------------------------------------------------- le volet
class AK_PT_rig(bpy.types.Panel):
    bl_label = "Shapper"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Shapper"

    @classmethod
    def poll(cls, context):
        from . import docking
        return docking.here(cls, context) and in_comp(context.scene)

    def draw_header_preset(self, context):
        from . import floating
        floating.button(self.layout, context, "R")

    def draw(self, context):
        lay, wm, o = self.layout, context.window_manager, layer(context)
        do = lambda l, k, t, i="NONE": setattr(l.operator("nemo_kit.rig_do", text=t, icon=i), "do", k)
        c = lay.column(align=True)
        if active(context):
            r = c.row(align=True)
            for i, (k, *_x) in enumerate(MODES):
                r = c.row(align=True) if i == 3 else r
                r.prop_enum(wm, "ak_rig_mode", k)
        else:
            c.operator("nemo_kit.tool", text="Prendre l'outil Shapper", icon="GROUP_BONE").tool = "SHAPPER"
        if maille_outil.on(context):
            maille_volet.draw(lay, context)
            return
        if o is None:
            c = lay.column()
            c.enabled = False
            c.label(text="Choisir une forme, un texte, une image")
            c.label(text="ou un dessin")
            return
        q, L, sel = o.ak_rig, rig.pins(o), picked(o)
        if wm.ak_rig_mode == "MAGNET" and active(context):
            c = lay.column(align=True)
            c.prop(wm, "ak_line_radius")
            if o.type == "CURVE":
                c.prop(wm, "ak_line_smooth")
        if wm.ak_rig_mode == "PAINT" and active(context) and L:
            c = lay.column(align=True)
            c.prop(wm, "ak_line_radius")
            c.prop(wm, "ak_rig_force", slider=True)
            c.label(text=f"Influence de {sel[-1].name.split(' – ')[0]}" if sel else "Cliquer sur un pin")
        c = lay.column(align=True)
        c.label(text=f"{o.name}   {len(L)} pin{'s' if len(L) > 1 else ''}" + (f", {len(set(rig_shape.chains(L)))} chaînes" if len(set(rig_shape.chains(L))) > 1 else ""))
        r = c.row(align=True)
        do(r, "CHAIN", "Nouvelle chaîne", "ADD")
        if L:
            do(r, "ALL", "Tout choisir")
            r = c.row(align=True)
            do(r, "REST", "Pose de repos")
            do(r, "KEYS", "Clé partout")
            if sel:
                r = c.row(align=True)
                do(r, "DROP", "Supprimer le pin" if len(sel) == 1 else f"Supprimer {len(sel)} pins")
                do(r, "FLIP", "Plier à l'envers")
                r = lay.row(align=True)
                r.prop(sel[-1], "rotation_euler", index=2, text="Torsion")
                r.prop(sel[-1], "ak_masse")
            lay.separator()
            c = lay.column(align=True)
            c.label(text="Déformation")
            c.prop(q, "listed")
            c.prop(q, "zone")
            c.prop(q, "stiff", slider=True)
            if rig_shape.cage(o):
                c.prop(q, "vol", slider=True)
            if o.type == "CURVE":
                c.prop(q, "cuts", slider=True)
            if rig.hand(o) or rig_shape.painted(o):
                do(c, "AUTO", "Influences automatiques")
        if o.type == "CURVE":
            r = c.row(align=True)
            do(r, "SUBDIVIDE", "Ajouter des points")
            do(r, "CORNERS", "Quatre coins")
        if not L:
            return
        lay.separator()
        c = lay.column(align=True)
        c.label(text="Accrocher un nul")
        r = c.row(align=True)
        do(r, "NULL", "Avec la rotation", "EMPTY_AXIS")
        do(r, "NULLPOS", "Position seule")
        lay.separator()
        c = lay.column(align=True)
        c.label(text="Ressort")
        c.prop(q, "amount", slider=True)
        c = c.column(align=True)
        c.enabled = q.amount > 0
        for n in ("freq", "damp", "inertia", "gravity"):
            c.prop(q, n, slider=True)
        c.prop(q, "follow")
        c.separator()
        c.label(text="Vent")
        c.prop(q, "wind", slider=True)
        c = c.column(align=True)
        c.enabled = q.amount > 0 and q.wind != 0
        c.prop(q, "mode", text="")
        for n in ("wfreq", "woff", "wdir"):
            c.prop(q, n, slider=True)


classes = (AK_OT_rig_do, AK_PT_rig)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
