"""La souris et le clavier sur la feuille d'exposition : choisir, déplacer, tenir, défiler, et taper un numéro de dessin"""
import bpy
from bpy.props import StringProperty
from . import anim2d, cases, cells, feuille, feuille_dessin as D, tl_appui, touches_base
from .reperes import in_comp, partout


def accord(context):
    """Tout se redessine, et la compo montre l'image refaite"""
    s = context.scene
    s.frame_set(s.frame_current)
    for o in anim2d.targets(context):
        from .tween import soon
        soon(o)
    for a in partout(context):
        a.tag_redraw()


def dessine(context):
    return in_comp(context.scene) and context.scene.ak_2d


# ---------------------------------------------------------------- la souris
class AK_OT_feuille_clic(cells.Geste, bpy.types.Operator):
    "Cliquer une case : aller à cette image. Glisser : en choisir plusieurs. Glisser les cases choisies : les déplacer, Alt pour une copie. Tirer le bas d'un trait : tenir le dessin plus ou moins longtemps"
    bl_idname = "nemo_kit.feuille_clic"
    bl_label = "Cases de la feuille"
    bl_options = {"REGISTER", "UNDO"}

    @tl_appui.starts
    def invoke(self, context, event):
        h = D.sous(context, event)
        if h is None or h[0] == "COIN":
            return {"PASS_THROUGH"}
        if h[0] in ("HEAD", "NOTE", "TIME"):
            self.kind, self.f0, self.moved = h[0], 0, False
            if h[0] == "HEAD":
                cases.span = None
                anim2d.pick(context, h[1], event.shift or event.ctrl or event.oskey)
                accord(context)
                return {"FINISHED"}
            self.show(context, h[1])
            context.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}
        if h[0] == "CELL" and not h[1].hide_select:
            self.fige(context)
        self.alt, self.shift, self.cmd = event.alt, event.shift, event.ctrl or event.oskey
        return cells.Geste.invoke(self, context, event)

    @staticmethod
    def fige(context):
        """Ce qu'on va déplacer garde ses numéros. Seulement pour les cases déjà choisies : un simple clic n'écrit rien"""
        for o in feuille.colonnes(context):
            if cases.span and o.name in cases.span[0] and not o.hide_select:
                feuille.fige(o)

    vise = staticmethod(D.sous)

    @staticmethod
    def at(context, event):
        v = D.ici(context)
        return v.image(event.mouse_region_y) if v else 0

    def choose(self, context, event):
        v, k = D.ici(context), context.region.as_pointer()
        if v is None:
            return
        y, noms = event.mouse_region_y, [c[0].name for c in v.cols]
        if not v.y0 <= y < v.y1:                        # la souris sort par le haut ou par le bas : la feuille défile
            D.haut[k] = v.f0 + (1 if y < v.y0 else -1)
        x = event.mouse_region_x
        la = next((c[0].name for c in v.cols if x < c[2]), noms[-1])
        q = [noms.index(n) for n in (*self.first, la) if n in noms]
        f, lo, hi = self.at(context, event), v.z, v.fin
        cases.span = tuple(noms[min(q):max(q) + 1]), max(lo, min(self.f0, f)), min(hi, max(lo, self.f0, f))

    def modal(self, context, event):
        if self.kind not in ("NOTE", "TIME"):
            return cells.Geste.modal(self, context, event)
        if event.type == "MOUSEMOVE":
            self.show(context, self.at(context, event))
            context.area.tag_redraw()
        return {"FINISHED"} if event.type == "LEFTMOUSE" and event.value == "RELEASE" or event.type == "ESC" else {"RUNNING_MODAL"}


class AK_OT_feuille_survol(bpy.types.Operator):
    "Allume la fin de tenue sous la souris"
    bl_idname = "nemo_kit.feuille_survol"
    bl_label = "Survol de la feuille"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if D.ici(context) is not None:
            h = D.sous(context, event)
            now = (h[1].name, h[2]) if h and h[0] == "HOLD" else None
            if now != cells.hot:
                context.window.cursor_set("MOVE_Y" if now else "DEFAULT")
                cells.hot = now
                context.area.tag_redraw()
        return {"PASS_THROUGH"}


class AK_OT_feuille_roule(bpy.types.Operator):
    "Faire défiler la feuille. Maj : d'un calque à l'autre. Alt : lignes plus ou moins hautes"
    bl_idname = "nemo_kit.feuille_roule"
    bl_label = "Défiler dans la feuille"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        v, k = D.ici(context), context.region.as_pointer()
        if v is None or D.sous(context, event) is None:
            return {"PASS_THROUGH"}
        d = {"WHEELUPMOUSE": -1.0, "WHEELDOWNMOUSE": 1.0}.get(event.type)
        tac = d is None
        d = (event.mouse_y - event.mouse_prev_y) / v.h if tac else d
        if event.alt:                                   # avec Ctrl, Blender change d'onglet avant qu'on le sache
            PAS, f = D.PAS, v.image(event.mouse_region_y)
            PAS[0] = max(PAS[1], min(PAS[2], PAS[0] - d * (1 if tac else 2)))
            D.haut[k] = max(v.z, f - int((v.y1 - event.mouse_region_y) / (PAS[0] * v.u)))
        elif event.shift:
            D.decale[k] = D.decale.get(k, 0) + (1 if d > 0 else -1 if d < 0 else 0)
        elif tac:
            self.reste[0] += d
            n = int(self.reste[0])
            self.reste[0] -= n
            D.haut[k] = v.f0 + n
        else:
            D.haut[k] = v.f0 + int(d) * 3
        context.area.tag_redraw()
        return {"FINISHED"}

    reste = [0.0]


# ---------------------------------------------------------------- le clavier
def visees(context):
    """(calques, première image, dernière image) où écrire : les cases choisies, sinon celle du calque choisi à l'image courante"""
    a, b = cases.range_of(context)
    os = [o for o in anim2d.targets(context) if o in feuille.colonnes(context)]
    if b > a or cases.span and cases.span[1] == a:
        os = [o for o in feuille.colonnes(context) if o.name in cases.span[0] and not o.hide_select] or os
    return os, a, b


def ecrit(op, context, t, avance=False):
    """Écrit ce numéro dans les cases visées, « » pour les vider. avance : la sélection descend d'autant, prête pour le suivant"""
    os, a, b = visees(context)
    if not os:
        op.report({"INFO"}, "Choisir un calque de dessin")
        return False
    said = [feuille.pose(o, a, b, t) for o in os] if t is not None else []
    if "ATTEND" in said:
        op.report({"INFO"}, f"Le dessin {t} n'existe pas encore : sa case l'attend")
    if avance:
        z, n = context.scene.frame_end, b - a + 1
        if b < z:
            cases.span = tuple(o.name for o in os), a + n, min(z, b + n)
            context.scene.frame_set(a + n)
    accord(context)
    return any(q != "PAREIL" for q in said)


class AK_OT_feuille_saisie(bpy.types.Operator):
    "Taper le numéro du dessin à montrer ici. Entrée : l'écrire et passer aux cases suivantes. X ou 0 : rien à montrer. Un numéro nouveau attend son dessin"
    bl_idname = "nemo_kit.feuille_saisie"
    bl_label = "Numéro de dessin"
    bl_options = {"REGISTER", "UNDO"}
    FIN = {"RET", "NUMPAD_ENTER", "DOWN_ARROW", "TAB"}

    @classmethod
    def poll(cls, context):
        return dessine(context)

    def invoke(self, context, event):
        if D.sous(context, event) is None:
            return {"PASS_THROUGH"}
        os, a, _b = visees(context)
        if not os:
            return {"PASS_THROUGH"}
        c = event.unicode or event.type[-1]
        if event.type == "X" or c == "0":
            return {"FINISHED"} if ecrit(self, context, "", True) else {"CANCELLED"}
        D.saisie.update(o=os[0].name, f=a, t=c)
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        context.area.tag_redraw()
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE", "TIMER"} or event.value != "PRESS":
            return {"RUNNING_MODAL"}
        t = D.saisie["t"]
        if event.type == "ESC":
            D.saisie["t"] = None
            return {"CANCELLED"}
        if event.type == "BACK_SPACE":
            D.saisie["t"] = t[:-1]
        elif event.type in self.FIN or event.type.endswith("MOUSE"):
            D.saisie["t"] = None
            fait = ecrit(self, context, t.strip() or None, event.type in self.FIN)
            return {"FINISHED" if fait else "CANCELLED", *(() if event.type in self.FIN else ("PASS_THROUGH",))}
        elif event.unicode and event.unicode.isprintable() and len(t) < 8 and not (event.ctrl or event.oskey):
            D.saisie["t"] = t + event.unicode
        return {"RUNNING_MODAL"}

    def cancel(self, _context):
        D.saisie["t"] = None


SEULES = {"COPY", "ONION", "PREV", "NEXT", "BACK", "FORWARD", "PLAY"}     # ne changent rien aux dessins
FLECHES = {"HAUT": (0, -1), "BAS": (0, 1), "GAUCHE": (-1, 0), "DROITE": (1, 0)}


class AK_OT_feuille_touche(bpy.types.Operator):
    "Les touches des cases, la souris sur la feuille : F5, F6, F7, D, les flèches…"
    bl_idname = "nemo_kit.feuille_touche"
    bl_label = "Touche de la feuille"
    bl_options = {"INTERNAL"}
    do: StringProperty()

    @classmethod
    def poll(cls, context):
        return dessine(context)

    def invoke(self, context, event):
        if D.sous(context, event) is None:
            return {"PASS_THROUGH"}
        if self.do in FLECHES:
            self.bouge(context, *FLECHES[self.do])
            return {"FINISHED"}
        if self.do not in SEULES:
            for o in anim2d.targets(context):
                feuille.fige(o)
        bpy.ops.nemo_kit.frames("EXEC_DEFAULT", True, do=self.do)
        accord(context)
        return {"FINISHED"}

    @staticmethod
    def bouge(context, dx, dy):
        s, L = context.scene, feuille.colonnes(context)
        cases.span = None
        if dx and L:
            i = L.index(context.object) if context.object in L else 0
            anim2d.pick(context, L[max(0, min(len(L) - 1, i + dx))])
        s.frame_set(max(s.frame_start, min(s.frame_end, s.frame_current + dy)))
        accord(context)


class AK_OT_feuille_menu(bpy.types.Operator):
    "Clic droit sur la feuille"
    bl_idname = "nemo_kit.feuille_menu"
    bl_label = "Menu de la feuille"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        h = D.sous(context, event)
        if h is None:
            return {"PASS_THROUGH"}
        if h[0] in ("CELL", "HOLD"):
            f = D.ici(context).image(event.mouse_region_y)
            if not (cases.span and h[1].name in cases.span[0] and cases.span[1] <= f <= cases.span[2]):
                cases.span = (h[1].name,), f, f
                anim2d.pick(context, h[1])
                context.scene.frame_set(f)
        elif h[0] == "HEAD":
            anim2d.pick(context, h[1])
        elif h[0] in ("NOTE", "TIME"):
            context.scene.frame_set(h[1])
        bpy.ops.wm.call_menu(name={"HEAD": "AK_MT_layer", "CELL": "AK_MT_feuille_case", "HOLD": "AK_MT_feuille_case"}.get(h[0], "AK_MT_feuille"))
        return {"FINISHED"}


# ---------------------------------------------------------------- inscription
def touches(kc, items, cases_):
    """Les touches de la feuille, appelées en dernier par keymap.py : elles passent avant celles des volets. cases_ : celles de la timeline de dessin"""
    add, km = touches_base.add, kc.keymaps.new(name="NLA Generic", space_type="NLA_EDITOR")
    for do, k, m in cases_:
        add(items, km, "nemo_kit.feuille_touche", k, m, {"do": do})
    for do, k in (("HAUT", "UP_ARROW"), ("BAS", "DOWN_ARROW"), ("GAUCHE", "LEFT_ARROW"), ("DROITE", "RIGHT_ARROW")):
        for q in (km, kc.keymaps.new(name="Frames", space_type="EMPTY")):       # Blender y lit les flèches avant de regarder ce volet
            add(items, q, "nemo_kit.feuille_touche", k, (), {"do": do}, repeat=True)
    for i, n in enumerate(("ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE")):
        add(items, km, "nemo_kit.feuille_saisie", n)
        add(items, km, "nemo_kit.feuille_saisie", n, ("shift",))        # clavier français : les chiffres sont en majuscule
        add(items, km, "nemo_kit.feuille_saisie", f"NUMPAD_{i}")
    add(items, km, "nemo_kit.feuille_saisie", "X")
    add(items, km, "nemo_kit.feuille_clic", "LEFTMOUSE", any=True)
    add(items, km, "nemo_kit.feuille_note", "LEFTMOUSE", value="DOUBLE_CLICK")
    add(items, km, "nemo_kit.feuille_menu", "RIGHTMOUSE")
    add(items, km, "nemo_kit.feuille_survol", "MOUSEMOVE", value="ANY", any=True)
    for name, space in (("View2D Buttons List", "EMPTY"), ("Frames", "EMPTY"), ("NLA Generic", "NLA_EDITOR")):       # le premier passe avant : c'est là que Blender fait défiler un volet
        km = kc.keymaps.new(name=name, space_type=space)
        for k, v in (("WHEELUPMOUSE", "PRESS"), ("WHEELDOWNMOUSE", "PRESS"), ("TRACKPADPAN", "ANY")):
            for m in ((), ("shift",), ("alt",)):
                add(items, km, "nemo_kit.feuille_roule", k, m, value=v)


classes = (AK_OT_feuille_clic, AK_OT_feuille_survol, AK_OT_feuille_roule, AK_OT_feuille_saisie, AK_OT_feuille_touche, AK_OT_feuille_menu)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
