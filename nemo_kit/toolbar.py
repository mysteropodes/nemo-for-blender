"""La barre d'outils rangée par familles, comme dans After : un bouton par famille, qui garde le dernier outil pris. Clic : cet outil. Clic long ou clic droit : toute la famille.
Le raccourci d'une famille passe d'un outil au suivant."""
import bpy
from . import tools
from .tools import CAMERA, DRAWN, PAINT, SHAPES, SOLIDS, TOOLS, VIEWS

#          titre, outils, touche
FAMILY = {"VIEW": ("Vue", VIEWS, "H"), "CAMERA": ("Caméra", CAMERA, "C"), "SHAPE": ("Formes", SHAPES, "Q"), "SOLID": ("Objets 3D", SOLIDS, ""), "PEN": ("Plume", ("PEN", "POINTS"), "G"),
          "PAINT": ("Peinture", (*PAINT, "ROTO"), "B"), "PUPPET": ("Marionnette", ("PUPPET", "SHAPPER"), "P"),
          "LINES": ("Traits dessinés", ("STROKES", "POINTS"), ""), "DRAWN": ("Formes dessinées", DRAWN, "Q")}
BAR = (("SELECT", "VIEW", "ZOOM"), ("CAMERA", "ROTATE", "ANCHOR"), ("SHAPE", "SOLID", "PEN", "TEXT"), ("PAINT", "PUPPET"))
# image par image, on passe sans cesse du pinceau au pot et à la gomme : ils gardent chacun leur bouton
BAR_2D = (("SELECT", "LINES", "VIEW", "ZOOM"), ("BRUSH", "BUCKET", "ERASER"), ("DRAWN", "PUPPET"), ("ROTATE", "ANCHOR"))
_last = {}                                              # famille : le dernier outil pris


def last(k):
    return _last.get(k, FAMILY[k][1][0])


def took(tool):
    """L'outil pris devient celui de ses familles"""
    for k, (_t, L, _c) in FAMILY.items():
        if tool in L:
            _last[k] = tool


def image(k):
    return tools.icon(tools.PICTURE.get(k, k.lower()))


def rows(l, context, key):
    now = tools.current(context)
    for k in FAMILY[key][1]:
        l.operator("nemo_kit.tool", text=TOOLS[k][0], icon_value=image(k), depress=k == now).tool = k


def _menu(key):
    return type("AK_MT_tools_" + key.lower(), (bpy.types.Menu,), {"bl_label": FAMILY[key][0], "draw": lambda self, context: rows(self.layout, context, key)})


def bar(lay, context):
    """La barre, dessinée dans la colonne de gauche de la compo, ou dans son en-tête"""
    now = tools.current(context)
    for n, part in enumerate(BAR_2D if context.scene.ak_2d else BAR):
        if n:
            lay.separator(factor=.35)
        for k in part:
            L = FAMILY[k][1] if k in FAMILY else ()
            if len(L) > 1:
                t = now if now in L else last(k)
                lay.operator_menu_hold("nemo_kit.tool", text="", icon_value=image(t), depress=now in L, menu="AK_MT_tools_" + k.lower()).tool = t
            else:
                k = L[0] if L else k
                lay.operator("nemo_kit.tool", text="", icon_value=image(k), depress=now == k).tool = k


def _right(self, context):
    """Clic droit sur un bouton d'outil : sa famille, au-dessus du menu de Blender"""
    o = getattr(context, "button_operator", None)
    if o is None or o.bl_rna.identifier != "NEMO_KIT_OT_tool":
        return
    here = {k for part in (BAR_2D if context.scene.ak_2d else BAR) for k in part}
    key = next((k for k, v in FAMILY.items() if k in here and o.tool in v[1] and len(v[1]) > 1), None)
    if key:
        self.layout.label(text=FAMILY[key][0])
        rows(self.layout, context, key)
        self.layout.separator()


classes = tuple(_menu(k) for k in FAMILY)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for f in FAMILY.values():                           # chargées tout de suite : sinon un menu montre une horloge à leur place la première fois
        for t in f[1]:
            tools.load(tools.PICTURE.get(t, t.lower()))
    if hasattr(bpy.types, "UI_MT_button_context_menu"):
        bpy.types.UI_MT_button_context_menu.prepend(_right)


def unregister():
    if hasattr(bpy.types, "UI_MT_button_context_menu"):
        bpy.types.UI_MT_button_context_menu.remove(_right)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
