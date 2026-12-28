"""Tirer un effet au-dessus ou au-dessous des autres, par le titre de sa carte, dans Options d'effet.
Blender ne dit pas où il a posé chaque carte : chacune porte une poignée d'une teinte à elle, qu'on retrouve dans l'image du volet. Sans elle, le titre reste un simple bouton."""
import time
import bpy
from bpy.props import IntProperty
from . import decor_objets, fx, fx_cartes, fx_clip, fx_ordre, fx_pile, fx_poignee, peek, reperes
from .gfx import Pen, text, width
from .style import ACCENT, PANEL, TEXT, rgb

VOLET = "AK_PT_controls"
HAUT, GAUCHE, BORD = 14, 52, 26                         # en points : du milieu d'un titre au bord de sa carte ; la flèche et l'œil, à gauche ; près d'un bord, le volet défile
_dessin, _keys = None, []
_vu = {"region": 0, "neuf": False, "passage": 0.0, "cartes": {}}      # les poignées lues dans la dernière image du volet
_tire = {"region": 0, "avant": None, "y": 0, "nom": "", "souris": (0, 0)}      # avant : None tant qu'aucun endroit n'est visé


# ---------------------------------------------------------------- l'image du volet
def _dessine():
    c = bpy.context
    r, u = c.region, c.preferences.system.ui_scale
    k = r.as_pointer()
    tire = _tire["region"] == k
    if _vu["region"] != k:
        return
    if not tire and time.monotonic() - _vu["passage"] > 2:      # la souris n'y est plus : on ne relit pas, et ce qu'on savait ne vaut plus
        _vu["neuf"] = False
        return
    q = peek.panel(r, VOLET)
    _vu.update(neuf=True, cartes=fx_poignee.lire(r, q, u) if q and not q[6] else {})
    if tire and q:
        _montre(q, u)


def _montre(q, u):
    """Pendant le geste : les titres qu'on tient, le trait où ils iront, et leur nom sous la souris"""
    p, x0, x1 = Pen(), q[1] + 8 * u, q[3] - 8 * u
    for i in fx_poignee.tenus:
        if i in _vu["cartes"]:
            y = _vu["cartes"][i][1]
            p.rect(x0, y - 11 * u, x1, y + 11 * u, rgb(ACCENT, .22), 4 * u, rgb(ACCENT, .7), 1 * u)
    if _tire["avant"] is not None:
        p.rect(x0, _tire["y"] - 1.25 * u, x1, _tire["y"] + 1.25 * u, rgb(ACCENT), 1 * u)
        p.dot(x0, _tire["y"], 3.5 * u, rgb(ACCENT))
    (x, y), n, s = _tire["souris"], _tire["nom"], 10.5 * u
    p.rect(x + 12 * u, y - 24 * u, x + 26 * u + width(n, s), y - 6 * u, rgb(PANEL, .95), 4 * u, rgb(ACCENT), 1 * u)
    p.flush()
    text(x + 19 * u, y - 18.5 * u, n, s, rgb(TEXT))


def _visibles(o):
    """Les effets du calque, de haut en bas, tels que le volet les montre"""
    return [i for i, _k, _on in fx_pile.stack(o) if i in _vu["cartes"]]


def titre(o, r, x, y, u):
    """L'effet dont le titre est là, 0 s'il n'y en a pas"""
    q = peek.panel(r, VOLET)
    if not q or q[6] or x < q[1] + GAUCHE * u:
        return 0
    return next((i for i in _visibles(o) if abs(_vu["cartes"][i][1] - y) <= 10 * u and x <= _vu["cartes"][i][0] + 9 * u), 0)


# ---------------------------------------------------------------- les commandes
class AK_OT_fx_place(bpy.types.Operator):
    "Ranger cet effet au-dessus ou au-dessous d'un autre"
    bl_idname = "nemo_kit.fx_place"
    bl_label = "Déplacer l'effet"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(options={"HIDDEN"})
    avant: IntProperty(options={"HIDDEN"})              # l'effet qui le suivra ; 0 : tout en bas

    def execute(self, context):
        o = decor_objets.vise(context)
        st = fx_pile.stack(o) if o else []
        neuf = fx_ordre.place(st, _ensemble(o, self.i), self.avant) if st else st
        if neuf == st:
            return {"CANCELLED"}
        fx.save(o, neuf)
        reperes.T().redraw()
        return {"FINISHED"}


def _ensemble(o, i):
    """Les effets emportés : ceux qu'on a choisis avec Maj, si celui-ci en est"""
    L = [q[2] for q in fx_clip.picked if q[0] == "FX" and q[1] == o.name]
    return L if i in L else [i]


class AK_OT_fx_hover(bpy.types.Operator):
    "Prépare le geste quand la souris arrive sur le titre d'un effet"
    bl_idname = "nemo_kit.fx_hover"
    bl_label = "Survol des effets"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        r, o = context.region, decor_objets.vise(context)
        if r is None or r.type != "UI" or o is None or AK_OT_fx_tire.ici or len(fx_cartes.montres(o)) < 2 or peek.panel(r, VOLET) is None:
            return {"PASS_THROUGH"}
        k, _vu["passage"] = r.as_pointer(), time.monotonic()
        if _vu["region"] != k or not _vu["neuf"]:
            _vu.update(region=k, neuf=False)
            r.tag_redraw()
        elif i := titre(o, r, event.mouse_region_x, event.mouse_region_y, context.preferences.system.ui_scale):
            bpy.ops.nemo_kit.fx_tire("INVOKE_DEFAULT", i=i)
        return {"PASS_THROUGH"}


# Il commence au survol : un bouton de Blender ne répond qu'au relâcher, et garderait le geste pour lui
class AK_OT_fx_tire(bpy.types.Operator):
    "Clic : choisir l'effet. Glisser : le ranger au-dessus ou au-dessous des autres"
    bl_idname = "nemo_kit.fx_tire"
    bl_label = "Tirer un effet"
    bl_options = {"INTERNAL"}
    i: IntProperty(options={"HIDDEN"})
    ici = False                                         # un seul à la fois

    def invoke(self, context, event):
        self.zone, self.region, self.o = context.area, context.region, decor_objets.vise(context).name
        self.appui, self.tire, self.horloge = None, False, None
        AK_OT_fx_tire.ici = True
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        r, o = self._vivante(context), decor_objets.vise(context)
        if r is None or o is None or o.name != self.o or event.type == "WINDOW_DEACTIVATE":
            return self._fini(context, {"CANCELLED", "PASS_THROUGH"})
        x, y, u = event.mouse_x - r.x, event.mouse_y - r.y, context.preferences.system.ui_scale
        if self.appui is None:
            return self._survol(context, event, r, o, x, y, u)
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            return self._fini(context, {"CANCELLED"})
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return self._lache(context, r)
        if event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN"}:
            return {"PASS_THROUGH"}
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE", "TIMER"}:
            if not self.tire and max(abs(x - self.appui[0]), abs(y - self.appui[1])) > 4 * u:
                self._commence(context, r, o)
            if self.tire:
                self._suit(context, r, o, x, y, u, event.type == "TIMER")
        return {"RUNNING_MODAL"}

    def _vivante(self, context):
        """La région du geste, si elle est encore à l'écran"""
        return next((r for a in context.screen.areas if a == self.zone for r in a.regions if r == self.region), None)

    def _survol(self, context, event, r, o, x, y, u):
        """Avant l'appui : tout passe, sauf le clic sur le titre"""
        _vu["passage"] = time.monotonic()
        ici = _vu["neuf"] and _vu["region"] == r.as_pointer() and 0 <= x < r.width and 0 <= y < r.height and titre(o, r, x, y, u) == self.i
        if event.type == "LEFTMOUSE" and event.value in {"PRESS", "DOUBLE_CLICK"} and ici:
            self.appui = x, y
            return {"RUNNING_MODAL"}
        return {"PASS_THROUGH"} if ici else self._fini(context, {"FINISHED", "PASS_THROUGH"})

    def _commence(self, context, r, o):
        self.tire = True
        L = _ensemble(o, self.i)
        kind = next(k for n, k, _on in fx_pile.stack(o) if n == self.i)
        fx_poignee.tenus[:] = L
        _tire.update(region=r.as_pointer(), avant=None, nom=f"{len(L)} effets" if len(L) > 1 else fx_pile.title(o, self.i, kind))
        self.horloge = context.window_manager.event_timer_add(.04, window=context.window)
        context.window.cursor_modal_set("HAND")

    def _suit(self, context, r, o, x, y, u, bat):
        """L'endroit visé ; près du haut ou du bas, le volet défile"""
        dedans = 0 <= x < r.width and -BORD * u < y < r.height + BORD * u
        if bat and dedans and (y < BORD * u or y > r.height - BORD * u):
            with context.temp_override(area=self.zone, region=r):
                if y < BORD * u:
                    bpy.ops.view2d.scroll_down("EXEC_DEFAULT", deltay=-int(14 * u))
                else:
                    bpy.ops.view2d.scroll_up("EXEC_DEFAULT", deltay=int(14 * u))
        elif bat:
            return
        L, q, tous = _visibles(o), peek.panel(r, VOLET), fx_cartes.montres(o)
        bas = q[2] + 6 * u if q and L and L[-1] == tous[-1][0] and q[2] > -HAUT * u else None
        but = fx_ordre.vise(y, [(i, _vu["cartes"][i][1] + HAUT * u) for i in L], bas) if dedans else None
        _tire.update(avant=but[0] if but else None, y=but[1] if but else 0, souris=(x, y))
        r.tag_redraw()

    def _lache(self, context, r):
        avant, tire = _tire["avant"], self.tire
        self._fini(context, set())
        if not tire:
            with context.temp_override(area=self.zone, region=r):
                bpy.ops.nemo_kit.fx_pick("INVOKE_DEFAULT", i=self.i)
        elif avant is not None:
            bpy.ops.nemo_kit.fx_place("EXEC_DEFAULT", True, i=self.i, avant=avant)
        return {"FINISHED"}

    def _fini(self, context, rend):
        AK_OT_fx_tire.ici = False
        if self.horloge:
            context.window_manager.event_timer_remove(self.horloge)
            context.window.cursor_modal_restore()
            self.horloge = None
        fx_poignee.tenus.clear()
        _tire.update(region=0, avant=None)
        _vu["neuf"] = False
        self.zone.tag_redraw()
        return rend

    def cancel(self, context):
        self._fini(context, set())


classes = (AK_OT_fx_place, AK_OT_fx_hover, AK_OT_fx_tire)


def register():
    global _dessin
    for c in classes:
        bpy.utils.register_class(c)
    kc = None if bpy.app.background else bpy.context.window_manager.keyconfigs.addon
    if not kc:
        return
    _dessin = bpy.types.SpaceNLA.draw_handler_add(_dessine, (), "UI", "POST_PIXEL")
    km = kc.keymaps.new(name="NLA Generic", space_type="NLA_EDITOR")
    _keys.append((km, km.keymap_items.new("nemo_kit.fx_hover", "MOUSEMOVE", "ANY", any=True)))


def unregister():
    global _dessin
    if _dessin:
        bpy.types.SpaceNLA.draw_handler_remove(_dessin, "UI")
        _dessin = None
    for km, i in _keys:
        km.keymap_items.remove(i)
    _keys.clear()
    AK_OT_fx_tire.ici = False
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
