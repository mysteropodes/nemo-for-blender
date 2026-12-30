"""Choisir dans l'image ce qu'une compo laisse régler : on survole, le calque s'entoure ; on clique, ses réglages se cochent. Un point marque les calques qui en ont déjà.
Marche dans la compo elle-même, ou sur une de ses copies : c'est toujours l'original qui retient la liste."""
import json
import bpy
from bpy.props import StringProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import expose, expose_calque as calque, machine
from .cadres import box
from .comp_layer import settle
from .comp_lien import every, links, scan, title
from .comp_lu import comp_of
from .dossier import inner
from .expose_ops import picked
from .gfx import Pen, fit, text, width
from .reperes import T, comp_view, dans_la_compo, in_comp, partout, scenes
from .style import ACCENT, ACCENT_HI, PANEL2, TEXT, rgb

GENRES = {"TXT": "FONT_DATA", "COL": "COLOR", "IMG": "IMAGE_DATA", "POL": "FILE_FONT", "NUM": "DRIVER_DISTANCE", "VEC": "DRIVER_DISTANCE", "MENU": "DOWNARROW_HLT", "CASE": "CHECKBOX_HLT"}
PASSE = {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM", "MIDDLEMOUSE", "SPACE", "TIMER"}
_e = {}                                                 # pendant le choix : region, son adresse ; copie, le nom de l'exemplaire regardé ; vise, le calque sous la souris ; stop, on arrête au prochain geste
_handles = []


def on():
    return bool(_e)


def calques(context):
    """Les calques à montrer, du dessus au dessous : ceux de la copie choisie, ou tous ceux de la compo ouverte"""
    s, k = context.scene, bpy.data.objects.get(_e.get("copie", ""))
    L = links(comp_of(k), scan(s, k)) if k is not None and comp_of(k) else every(scan(s))
    return [o for o in L if not inner(o) and o.type not in {"EMPTY", "CAMERA", "LIGHT"} and o.visible_get() and not o.ak_guide]


def coins(context, o):
    """Le cadre du calque à l'écran, ou None s'il n'y est pas"""
    B = box(o)
    x0, x1, y0, y1 = (f(v[i] for v in B) for i in (0, 1) for f in (min, max))
    z = sum(v.z for v in B) / len(B)
    P = [location_3d_to_region_2d(context.region, context.region_data, o.matrix_world @ Vector((x, y, z))) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return None if None in P else P


def dedans(P, x, y):
    """Le point est-il dans ce quadrilatère, quel que soit son sens ?"""
    S = [(b.x - a.x) * (y - a.y) - (b.y - a.y) * (x - a.x) for a, b in zip(P, P[1:] + P[:1])]
    return all(v >= 0 for v in S) or all(v <= 0 for v in S)


def sous(context, x, y):
    return next((o for o in calques(context) for P in [coins(context, o)] if P and dedans(P, x, y)), None)


def chez(o):
    """(calque d'origine, sa compo) : là où la liste est tenue"""
    x = expose.deep(o)
    return x, next(iter(scenes(x)), None)


# ---------------------------------------------------------------- le dessin
def _mot(p, x, y, t, u, fond, encre, maxi):
    """Une étiquette : ses mots dans une pastille → sa largeur"""
    t = fit(t, 12 * u, maxi)
    w = width(t, 12 * u) + 16 * u
    p.rect(x, y, x + w, y + 22 * u, fond, 5 * u)
    p.flush()
    text(x + 8 * u, y + 7 * u, t, 12 * u, encre)
    return w


def _draw():
    c = bpy.context
    if not _e or c.region is None or c.region.as_pointer() != _e["region"] or not comp_view(c):
        return
    p, u, tr, L = Pen(), c.preferences.system.ui_scale, bpy.app.translations.pgettext_iface, []
    for o in calques(c):
        P, (x, s) = coins(c, o), chez(o)
        n = calque.combien(s, x) if s else 0
        if not P:
            continue
        vise = o.name == _e.get("vise")
        if n or vise:
            p.line([tuple(q) for q in P], rgb(ACCENT_HI, 1.0 if vise else .45), (2 if vise else 1) * u, True)
        L.append((o, P, n, vise))
    p.flush()
    for o, P, n, vise in L:
        x, y = min(q.x for q in P), max(q.y for q in P)
        if n:
            p.dot(x, y, 9 * u, rgb(ACCENT), rgb(TEXT), 1.5 * u)
            p.flush()
            text(x, y - 4 * u, str(n), 11 * u, rgb(TEXT), center=True)
        if vise:
            _mot(p, x + (14 * u if n else 0), min(y + 4 * u, c.region.height - 26 * u), title(o), u, rgb(ACCENT), rgb(TEXT), 260 * u)
    t = tr("Cliquer un calque pour choisir ce que chaque copie pourra régler. Échap pour finir")
    w = width(t, 12 * u) + 16 * u
    _mot(p, max(8 * u, (c.region.width - w) / 2), 44 * u, t, u, rgb(PANEL2, .94), rgb(TEXT), c.region.width - 32 * u)


def _redessine(context):
    for a in partout(context):
        if a.type in {"VIEW_3D", "NLA_EDITOR"}:
            a.tag_redraw()


# ---------------------------------------------------------------- le geste
class AK_OT_expose_choisir(bpy.types.Operator):
    "Survoler et cliquer les calques dans l'image pour choisir ce que chaque copie pourra régler. Échap pour finir"
    bl_idname = "nemo_kit.expose_choisir"
    bl_label = "Choisir dans l'image"

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def invoke(self, context, event):
        if _e:                                          # un second clic sur le bouton arrête
            _e["stop"] = True
            _redessine(context)
            return {"FINISHED"}
        if not comp_view(context):
            return dans_la_compo(context, "expose_choisir") if not (context.area and context.area.type == "VIEW_3D") else {"CANCELLED"}
        settle(context.scene)
        K = picked(context)
        _e.update(region=context.region.as_pointer(), copie=K[0].name if K else "", vise="", scene=context.scene.name)
        context.window_manager.modal_handler_add(self)
        _redessine(context)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        r = context.region
        if _e.get("stop") or r is None or context.scene.name != _e.get("scene") or context.mode != "OBJECT" or event.type in {"ESC", "RET", "NUMPAD_ENTER"} and event.value == "PRESS":
            return self.fin(context)
        x, y = event.mouse_x - r.x, event.mouse_y - r.y
        ici = 0 <= x < r.width and 0 <= y < r.height and not any(q.type != "WINDOW" and q.width > 1 and q.height > 1 and q.x <= event.mouse_x < q.x + q.width and q.y <= event.mouse_y < q.y + q.height for q in context.area.regions)
        o = sous(context, x, y) if ici and event.type in {"MOUSEMOVE", "LEFTMOUSE"} else None
        if event.type in {"MOUSEMOVE", "LEFTMOUSE"} and (o.name if o else "") != _e["vise"]:
            _e["vise"] = o.name if o else ""
            context.window.cursor_set("HAND_POINT" if o else "DEFAULT")
            context.area.tag_redraw()
        if not ici or event.type in PASSE or event.type == "MOUSEMOVE":
            return {"PASS_THROUGH"}
        if event.type == "LEFTMOUSE" and event.value == "PRESS" and o is not None:
            bpy.ops.nemo_kit.expose_calque("INVOKE_DEFAULT", layer=o.name)
        elif event.type == "Z" and (event.oskey if machine.APPLE else event.ctrl):
            return {"PASS_THROUGH"}
        return {"RUNNING_MODAL"}

    def fin(self, context):
        _e.clear()
        if context.window:
            context.window.cursor_set("DEFAULT")
        _redessine(context)
        return {"FINISHED"}

    def cancel(self, context):
        self.fin(context)


class AK_OT_expose_calque(bpy.types.Operator):
    "Les réglages de ce calque : cocher ceux que chaque copie pourra changer"
    bl_idname = "nemo_kit.expose_calque"
    bl_label = "Que laisser régler ?"
    layer: StringProperty(options={"HIDDEN"})

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=310)

    def execute(self, context):
        return {"FINISHED"}

    def draw(self, context):
        l, o = self.layout, context.scene.objects.get(self.layer)
        x, s = chez(o) if o else (None, None)
        if s is None:
            return
        l.label(text=title(o), icon="RESTRICT_SELECT_OFF", translate=False)
        c = l.column(align=True)
        for q in calque.principaux(s, x):
            coche(c, s, *q)
        c.separator()
        for q in calque.place(x):
            coche(c, s, *q)
        for nom, L in calque.effets(x):
            c.separator()
            c.label(text=nom)
            for q in L[:14]:
                coche(c, s, *q)


def coche(c, s, genre, nom, L):
    """Une ligne : une case, le réglage, et son nom à changer une fois coché"""
    o, p, _i = L[0]
    e, why, n = calque.pris(s, L), expose.why_not(o, p), len({q[0] for q in L})
    r = c.row(align=True)
    r.enabled = not why
    if e:
        b = r.operator("nemo_kit.expose_drop", text="", icon="CHECKBOX_HLT", depress=True)
        b.comp, b.num = s.name, e.num
        r.prop(e, "nom", text="", icon=GENRES[genre])
        return
    nom_dit = bpy.app.translations.pgettext_iface(nom)
    q = r.row(align=True)
    q.alignment = "LEFT"
    if n > 1:
        nom_dit = bpy.app.translations.pgettext_iface("{0}, sur {1} calques").format(nom_dit, n)
    for icon, t in (("CHECKBOX_DEHLT", ""), (GENRES[genre], nom_dit)):
        b = q.operator("nemo_kit.expose", text=t, icon=icon, emboss=False, translate=False)
        b.many = json.dumps([s.name, nom if n > 1 else "", [[o.name, p, -1 if i is None else i] for o, p, i in L]], ensure_ascii=False)


FIND = [("Choisir dans l'image les réglages à exposer", "modèle, gabarit, template, réglages exposés, graphiques essentiels", "nemo_kit.expose_choisir", {}, 0)]
classes = (AK_OT_expose_choisir, AK_OT_expose_calque)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL"))


def unregister():
    _e.clear()
    while _handles:
        bpy.types.SpaceView3D.draw_handler_remove(_handles.pop(), "WINDOW")
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
