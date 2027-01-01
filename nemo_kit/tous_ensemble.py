"""Plusieurs calques choisis : ce qu'on règle dans Propriétés et dans Texte les change tous, comme dans After.
Chaque champ a son double, qui montre la valeur du calque actif et l'écrit partout : tirée, chacun garde son écart ; tapée, tous prennent la même."""
import time
import bpy
from bpy.props import EnumProperty, FloatProperty, StringProperty
from . import anchor, bench, geste_champ, panes, peinture, police_entiere, shape_look, valeurs_choisies
from .coins import angular, corner
from .units import FIELDS, OPA

HEAD = "ak_ens_"
PATHS = {**{n: q[0] for n, q in FIELDS.items()}, "ak_opacity": OPA, **{n: anchor.PATH for n in ("ak_ax", "ak_ay", "ak_az")}}
TEXTE = {"size": "Taille", "space_line": "Interligne", "space_character": "Approche"}
PLACES = (("LEFT", "Gauche", "ALIGN_LEFT"), ("CENTER", "Centre", "ALIGN_CENTER"), ("RIGHT", "Droite", "ALIGN_RIGHT"), ("JUSTIFY", "Justifié", "ALIGN_JUSTIFY"), ("FLUSH", "Justifié partout", "ALIGN_FLUSH"))
_geste = {}                                             # le réglage en cours : champ, calques, valeurs de départ, dernière valeur écrite


def picked(context):
    """Les calques choisis qu'on peut changer ; le calque actif d'abord"""
    a = context.view_layer.objects.active
    return sorted(bench.picked(context, True), key=lambda o: o != a)


def several(context):
    """Au moins deux, dont le calque actif : Propriétés les règle ensemble"""
    L = picked(context)
    return len(L) > 1 and L[0] == context.view_layer.objects.active


def rounds(o):
    return bool(corner(o) or angular(o) or o.type == "FONT")


def texts(context):
    return [o for o in picked(context) if o.type == "FONT"]


def twin(o, name):
    """Le champ à dessiner pour ce réglage : le double si plusieurs calques sont choisis"""
    return HEAD + name if (name in PATHS or name == "ak_round") and several(bpy.context) else name


# ---------------------------------------------------------------- lire et écrire
def _mates(o, name):
    c = bpy.context
    if name in TEXTE:
        return [m for m in texts(c) if m != o]
    if name == "ak_round":
        return [m for m in picked(c) if m != o and rounds(m)]
    return valeurs_choisies.mates(c, o, PATHS[name])


def _at(o, name):
    return o.data if name in TEXTE else o


def _key_text(o, name):
    """Un réglage de texte déjà animé reçoit sa clé"""
    a = o.data.animation_data
    if a and a.action and any(fc.data_path == name for q in a.action.layers for s in q.strips for b in s.channelbags for fc in b.fcurves):
        o.data.keyframe_insert(name)


def _write(o, name, v):
    setattr(_at(o, name), name, v)
    if name in TEXTE:
        _key_text(o, name)


def _put(name):
    def put(o, v):
        if name in TEXTE and o.type != "FONT":          # un script peut écrire sur n'importe quel calque ; seul un texte a ce réglage
            return
        now, L = getattr(_at(o, name), name), _mates(o, name)
        ids = (name, o.name, *(m.name for m in L))
        if _geste.get("ids") != ids or abs(_geste["last"] - now) > 1e-3 or time.monotonic() - _geste["t"] > 1:      # un nouveau réglage ; sinon le même continue, sans perdre les écarts en route
            _geste.update(ids=ids, start=now, was=[getattr(_at(m, name), name) for m in L])
        pulled = geste_champ.tire()
        _write(o, name, v)
        for m, was in zip(L, _geste["was"]):
            _write(m, name, was + v - _geste["start"] if pulled else v)
        _geste.update(last=getattr(_at(o, name), name), t=time.monotonic())
        if not pulled:
            _geste.clear()
    return put


def _get(name):
    return lambda o: getattr(_at(o, name), name) if name not in TEXTE or o.type == "FONT" else 0.0


def _place_get(o):
    return next((i for i, q in enumerate(PLACES) if o.type == "FONT" and o.data.align_x == q[0]), 0)


def _place_put(_o, i):
    for m in texts(bpy.context):
        m.data.align_x = PLACES[i][0]


# ---------------------------------------------------------------- la police
class AK_OT_text_font(bpy.types.Operator):
    "Donner cette police à tous les textes choisis"
    bl_idname, bl_label, bl_options = "nemo_kit.text_font", "Police", {"UNDO"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    name: StringProperty(options={"SKIP_SAVE", "HIDDEN"})
    filter_glob: StringProperty(default="*.ttf;*.otf;*.ttc;*.woff;*.woff2;*.pfb", options={"HIDDEN"})

    def invoke(self, context, _event):
        if self.name:
            return self.execute(context)
        self.filepath = self.filepath or context.preferences.filepaths.font_directory
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        try:
            f = bpy.data.fonts.get(self.name) if self.name else police_entiere.charge(self.filepath)
        except RuntimeError as e:
            self.report({"WARNING"}, str(e).strip())
            return {"CANCELLED"}
        if f is None:
            return {"CANCELLED"}
        o = context.object
        for o in texts(context) or ([o] if o is not None and o.type == "FONT" else []):
            o.data.font = f
        return {"FINISHED"}


class AK_MT_text_font(bpy.types.Menu):
    bl_label = "Police"

    def draw(self, context):
        l = self.layout
        now = {o.data.font for o in texts(context)}
        for f in bpy.data.fonts:
            l.operator("nemo_kit.text_font", text=f.name, icon="CHECKMARK" if f in now else "BLANK1", translate=False).name = f.name
        l.separator()
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.text_font", text="Ouvrir une police…", icon="FILE_FOLDER")
        l.operator("nemo_kit.google_font", text="Google Fonts…", icon="WORLD")


# ---------------------------------------------------------------- dans les volets
def who(l, text):
    """À la place du nom : combien on en règle à la fois"""
    l.label(text=text, icon="RENDERLAYERS", translate=False)


def head(l, context):
    who(l, f"{len(picked(context))} calques choisis")


def draw_paint(l, context):
    """Fond, contour et coins de tous les calques choisis"""
    if peinture.picked(context):
        shape_look.draw_text(l, context)
    if rounds(context.object):
        panes.line(l, "Coins").prop(context.object, HEAD + "ak_round", text="")


def draw_text(l, context):
    """Police, taille, interligne, approche et alignement de tous les textes choisis"""
    o, F = context.object, {q.data.font for q in texts(context)}
    who(l, f"{len(texts(context))} textes choisis")
    l.menu("AK_MT_text_font", text=o.data.font.name if len(F) == 1 and o.data.font else "Plusieurs polices", icon="FONT_DATA")
    c = l.column(align=True)
    for q, n in TEXTE.items():
        panes.line(c, n).prop(o, HEAD + q, text="")
    shape_look.draw_text(c, context)
    l.row(align=True).prop(o, "ak_ens_align", expand=True, icon_only=True)


classes = AK_OT_text_font, AK_MT_text_font
SAME = "type", "name", "description", "default", "hard_min", "hard_max", "soft_min", "soft_max", "step", "precision", "subtype"


def _double(cls, name, label=""):
    """Un champ qui ressemble en tout au premier"""
    q = cls.bl_rna.properties[name]
    return FloatProperty(name=label or q.name, description=q.description, min=q.hard_min, max=q.hard_max, soft_min=q.soft_min, soft_max=q.soft_max, step=max(1, round(q.step)), precision=q.precision,
                         subtype="PERCENTAGE" if q.subtype == "PERCENTAGE" else "NONE", get=_get(name), set=_put(name), options={"SKIP_SAVE"})


def register():
    for c in classes:
        bpy.utils.register_class(c)
    O = bpy.types.Object
    for n in (*PATHS, "ak_round"):
        setattr(O, HEAD + n, _double(O, n))
    for n, label in TEXTE.items():
        setattr(O, HEAD + n, _double(bpy.types.TextCurve, n, label))
    O.ak_ens_align = EnumProperty(name="Alignement", items=[(k, n, "", i, j) for j, (k, n, i) in enumerate(PLACES)], get=_place_get, set=_place_put, options={"SKIP_SAVE"})


def unregister():
    _geste.clear()
    O = bpy.types.Object
    del O.ak_ens_align
    for n in (*PATHS, "ak_round", *TEXTE):
        delattr(O, HEAD + n)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
