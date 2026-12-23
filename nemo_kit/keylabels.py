"""Étiquettes de couleur sur les images clés, comme dans Nemo.
La couleur se range dans la clé elle-même (réglage « back », qui ne sert qu'aux courbes à rebond, décalé d'un dix-millième) :
elle suit donc la clé quand on la déplace, la duplique, annule ou enregistre."""
import random
import bpy
from bpy.props import EnumProperty, IntProperty
from . import fichiers
from .units import T

REST, STEP = 1.70158, 1e-4
COLORS = (("Ambre", "e8b64c"), ("Bleu", "4ea9ff"), ("Vert", "59d38a"), ("Rose", "ff6b8b"), ("Violet", "b98cff"), ("Blanc", "ffffff"))
FILE, numbers = "cles.json", False                       # numéros affichés à la place des losanges, dans tous les projets
_icons = None


def rank(back):
    n = round((back - REST) / STEP) & 15 if back > REST else 0            # au-delà de 16 : clé flottante (voir traj.py)
    return n if n <= len(COLORS) else 0


def get(kp):
    """0 sans couleur, sinon le rang de la couleur"""
    return rank(kp.back)


def put(kp, n):
    if n or get(kp):
        kp.back = REST + ((max(0, round((kp.back - REST) / STEP)) & 16) | n) * STEP


def on_line(t, o, path, ci=None):
    """{image: couleur} d'une ligne de la timeline"""
    out = {}
    for fc in t.curves_for(o, path, ci):
        for k in fc.keyframe_points:
            n = get(k)
            if n:
                out[k.co.x] = n
    return out


def copied(context):
    """Après une copie : la couleur part avec la clé dans le presse-papiers"""
    from .drawings import mine
    t = T()
    for c, (_o, _fc, k) in zip(t.key_clipboard, [q for q in t.picked_keys_by_layer(context) if not mine(q[1])]):
        c["ak_label"], c["ak_tan"] = get(k), None if k.amplitude < 512 else (k.amplitude, k.period)


def pasted(context):
    from . import traj
    t, f0 = T(), context.scene.frame_current
    srcs, picked = {c["obj"] for c in t.key_clipboard}, t.picked_layers(context)
    for c in t.key_clipboard:
        o = context.scene.objects.get(c["obj"])
        for o in picked if len(srcs) == 1 and picked else [o] if o else []:
            for fc in t.curves_for(o, c["path"]):
                for k in fc.keyframe_points if fc.array_index == c["index"] else ():
                    if abs(k.co.x - f0 - c["dt"]) < 1e-3:
                        put(k, c.get("ak_label", 0))
                        if c["path"] == "location" and (c.get("ak_tan") or traj.KEY in o):
                            k.amplitude, k.period = c.get("ak_tan") or (traj.BASE, traj.BASE)
                            o[traj.KEY] = o.get(traj.KEY) or [0.0]


class AK_OT_key_label(bpy.types.Operator):
    "Colore les images clés sélectionnées"
    bl_idname = "nemo_kit.key_label"
    bl_label = "Couleur des clés"
    bl_options = {"REGISTER", "UNDO"}
    n: IntProperty(min=0, max=len(COLORS))

    @classmethod
    def description(cls, context, p):
        return f"Colorer les clés sélectionnées en {COLORS[p.n - 1][0].lower()}" if p.n else "Rendre leur couleur normale aux clés sélectionnées"

    def execute(self, context):
        t = T()
        keys = t.picked_keys_by_layer(context) if t else []
        if not keys:
            self.report({"INFO"}, "Sélectionner d'abord des images clés")
            return {"CANCELLED"}
        for _o, _fc, k in keys:
            put(k, self.n)
        t.redraw()
        return {"FINISHED"}


class AK_OT_key_pick(bpy.types.Operator):
    "Sélectionne des images clés"
    bl_idname = "nemo_kit.key_pick"
    bl_label = "Sélectionner des clés"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(name="Garder", items=[("LABEL", "Toutes les clés de cette couleur", "Sur les calques sélectionnés"), ("NTH", "Une clé sur…", "Ne garde qu'une clé sur N, propriété par propriété"),
                                           ("RANDOM", "Une partie au hasard…", "Ne garde qu'une part de la sélection, tirée au hasard")])
    n: IntProperty(name="Une sur", default=3, min=2, max=50)
    part: IntProperty(name="Part gardée", default=50, min=1, max=99, subtype="PERCENTAGE")
    seed: IntProperty(name="Tirage", default=1)

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def invoke(self, context, event):
        return self.execute(context) if self.do == "LABEL" else context.window_manager.invoke_props_dialog(self, width=240)

    def draw(self, context):
        if self.do == "NTH":
            self.layout.prop(self, "n")
        elif self.do == "RANDOM":
            self.layout.prop(self, "part")
            self.layout.prop(self, "seed")

    def execute(self, context):
        t = T()
        keys = t.picked_keys_by_layer(context) if t else []
        if not keys:
            self.report({"INFO"}, "Sélectionner d'abord des images clés")
            return {"CANCELLED"}
        if self.do == "LABEL":
            want = {get(k) for _o, _fc, k in keys}
            for fc in t.all_curves(t.picked_layers(context)):
                for k in fc.keyframe_points:
                    k.select_control_point = k.select_control_point or get(k) in want
        else:                                           # par instant, pour garder X et Y ensemble
            rows, dice = {}, random.Random(self.seed)
            for o, fc, k in keys:
                rows.setdefault((o.name, fc.data_path), {}).setdefault(k.co.x, []).append(k)
            for r in rows.values():
                for i, f in enumerate(sorted(r)):
                    if i % self.n if self.do == "NTH" else dice.random() * 100 >= self.part:
                        for k in r[f]:
                            k.select_control_point = False
        t.redraw()
        return {"FINISHED"}


class AK_OT_key_numbers(bpy.types.Operator):
    "Montre le numéro de chaque image clé à la place de son losange : celui de key(n) dans une expression. Vaut pour tous les projets"
    bl_idname = "nemo_kit.key_numbers"
    bl_label = "Afficher les numéros des clés"

    def execute(self, context):
        global numbers
        numbers = not numbers
        try:
            fichiers.keep(FILE, {"numeros": numbers})
        except OSError:                                 # dossier en lecture seule : le choix vaut jusqu'à la fermeture
            pass
        T().redraw()
        return {"FINISHED"}


def rank_of(o, path):
    """{image: numéro} : celui que key(n) lit, toutes composantes confondues"""
    return {f: n for n, f in enumerate(sorted({round(k.co.x, 3) for fc in T().curves_for(o, path) for k in fc.keyframe_points}), 1)}


def button(l):
    l.operator("nemo_kit.key_numbers", icon="CHECKMARK" if numbers else "BLANK1")


def icon(n):
    return _icons[str(n)].icon_id if _icons and n else 0


class AK_MT_key_label(bpy.types.Menu):
    bl_idname = "AK_MT_key_label"
    bl_label = "Couleur des clés"

    def draw(self, context):
        l = self.layout
        for n, (name, _c) in enumerate(COLORS, 1):
            l.operator("nemo_kit.key_label", text=name, icon_value=icon(n)).n = n
        l.separator()
        l.operator("nemo_kit.key_label", text="Retirer la couleur").n = 0
        l.separator()
        l.operator("nemo_kit.key_pick", text="Sélectionner la même couleur").do = "LABEL"


def _in_keys(self, context):
    self.layout.separator()
    self.layout.menu("AK_MT_key_label")
    button(self.layout)


def _pictures():
    global _icons
    import bpy.utils.previews
    _icons = bpy.utils.previews.new()
    for n, (_name, c) in enumerate(COLORS, 1):
        rgb = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        p = _icons.new(str(n))
        p.image_size = 32, 32
        p.image_pixels_float = [v for y in range(32) for x in range(32) for v in (*rgb, max(0.0, min(1.0, 13.5 - abs(x - 15.5) - abs(y - 15.5))))]


classes = (AK_OT_key_numbers, AK_OT_key_label, AK_OT_key_pick, AK_MT_key_label)


def register():
    global numbers
    for c in classes:
        bpy.utils.register_class(c)
    d = fichiers.store(FILE, None)[1]
    numbers = isinstance(d, dict) and d.get("numeros") is True
    _pictures()
    m = getattr(bpy.types, "AK_MT_keys_kind", None)
    if m:
        m.append(_in_keys)


def unregister():
    global _icons
    m = getattr(bpy.types, "AK_MT_keys_kind", None)
    if m:
        m.remove(_in_keys)
    if _icons:
        bpy.utils.previews.remove(_icons)
        _icons = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
