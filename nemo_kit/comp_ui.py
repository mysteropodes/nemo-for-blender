"""Les gestes d'une compo posée dans une autre : la tirer du panneau Projet, l'ouvrir, revenir, la convertir en dossier et l'inverse. Le reste est dans comp_layer.py."""
import bpy
from bpy.props import BoolVectorProperty, EnumProperty, StringProperty
from bpy_extras.view3d_utils import region_2d_to_origin_3d, region_2d_to_vector_3d
from . import comp_layer as cl, comp_lien, floating, folders, folders_ops, precomp, units
from .units import T, in_comp

UNDO = {"REGISTER", "UNDO"}
MANY, SETS = 32, 8                                      # cases à presser du panneau Projet : Blender en range 32 par réglage


def comps():
    return [s for s in bpy.data.scenes if s.get("ak_compo") and not units.backstage(s)]


def back(scene):
    """La compo où revenir : celle d'où l'on vient, sinon la première qui contient celle-ci"""
    s = bpy.data.scenes.get(cl.came.get(scene.name, ""))
    if s is not None and s != scene and comp_lien.HERE in s:
        return s
    return next((q for q in comps() if q != scene and comp_lien.HERE in q and any(comp_lien.comp_of(k) == scene for k in comp_lien.uses(q))), None)


def use(context):
    """Le contrôle de la compo posée qui est choisie"""
    c = folders.chosen(context)
    k = precomp.ctl(c) if c else None
    return k if comp_lien.comp_of(k) else None


class AK_OT_comp(bpy.types.Operator):
    "Compo dans une compo"
    bl_idname = "nemo_kit.comp"
    bl_label = "Compo dans une compo"
    bl_options = UNDO
    do: EnumProperty(items=[
        ("PLACE", "Ajouter à la compo", "Pose cette compo comme un calque. La même peut servir plusieurs fois, chacune à son moment et à sa vitesse"),
        ("OPEN", "Ouvrir la compo", "Dans son onglet, à l'image qu'elle montre ici"),
        ("BACK", "Revenir à la compo parente", "Rouvre la compo où celle-ci est posée"),
        ("NEW", "Précomposer dans une compo à part", "Range les calques choisis dans une vraie compo, posée à leur place"),
        ("MAKE", "Convertir en compo", "Le dossier devient une compo à part, qui peut resservir ailleurs"),
        ("PLAIN", "Convertir en dossier", "Ce calque devient un dossier ordinaire, sans lien. La compo d'origine reste dans le projet")])
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def invoke(self, context, event):
        if self.do == "NEW" and not self.name:
            n = 1
            while f"Compo {n}" in bpy.data.scenes:
                n += 1
            self.name = f"Compo {n}"
            return context.window_manager.invoke_props_dialog(self, width=280, title="Précomposer")
        return self.execute(context)

    def draw(self, context):
        if self.do == "NEW":
            self.layout.activate_init = True
            self.layout.prop(self, "name", text="Nom")

    def execute(self, context):
        t, scene, k = T(), context.scene, use(context)
        if self.do == "PLACE":
            s = bpy.data.scenes.get(self.name)
            if s is None or not s.get("ak_compo"):
                self.report({"WARNING"}, "Seule une compo se pose dans une autre")
                return {"CANCELLED"}
            if cl.place(context, s) is None:
                self.report({"WARNING"}, loop(s))
                return {"CANCELLED"}
            warn(self, s)
        elif self.do == "BACK":
            s = back(scene)
            if s is None:
                self.report({"INFO"}, "Cette compo n'est posée dans aucune autre")
                return {"CANCELLED"}
            go(context, s)
        elif self.do in {"NEW", "MAKE"}:
            c = folders.chosen(context)
            if self.do == "NEW":
                L = precomp.items([o for o in t.layers(context) if o.select_get()], scene)
                if not L:
                    self.report({"INFO"}, "Choisir d'abord des calques")
                    return {"CANCELLED"}
                c = folders.new(context, L, self.name)
            elif c is None or k is not None:
                self.report({"INFO"}, "Choisir d'abord un dossier")
                return {"CANCELLED"}
            s, out = cl.convert(context, c, self.name)
            c.ak_ouvert = False
            folders.focus(context, c)
            if out:
                self.report({"WARNING"}, f"« {s.name} » créée. Liens coupés, car ils menaient à des calques restés dehors : {out}")
        elif k is None:
            self.report({"INFO"}, "Choisir d'abord une compo posée")
            return {"CANCELLED"}
        elif self.do == "OPEN":
            cl.open_up(context, k)
        else:
            c = cl.free(scene, k)
            folders.focus(context, c)
        t.refresh_visibility(context.scene)
        t.redraw()
        cl.paid()
        return {"FINISHED"}


def loop(s):
    return f"« {s.name} » ne se pose pas ici : elle se retrouverait dans elle-même"


def warn(op, s):
    """Dit tout de suite ce que la compo posée ne montrera pas"""
    cam, lamps = cl.left_out(s)
    if cam and lamps:
        op.report({"WARNING"}, f"« {s.name} » est posée sans sa caméra ni ses lumières : celles d'ici comptent")
    elif cam:
        op.report({"WARNING"}, f"« {s.name} » est posée sans sa caméra : celle d'ici compte")
    elif lamps:
        op.report({"WARNING"}, f"« {s.name} » est posée sans ses lumières : celles d'ici comptent")


def go(context, s):
    cl.settle(context.scene)
    cl.settle(s)
    context.window.scene = s
    T().redraw()


# ---------------------------------------------------------------- tirer une compo du panneau Projet
_taken = [""]                                           # la compo que la souris tient


def under(context, x, y):
    """(fenêtre, zone, région, x, y dans la région) sous la souris, même dans une autre fenêtre que celle d'où l'on tire"""
    w, x, y = floating.sous(context.window, x, y)
    for a in w.screen.areas if w else ():
        if a.x <= x < a.x + a.width and a.y <= y < a.y + a.height:
            R = [r for r in a.regions if r.width > 1 and r.x <= x < r.x + r.width and r.y <= y < r.y + r.height]
            r = next((r for r in R if r.type != "WINDOW"), R[0] if R else None)
            return (w, a, r, x - r.x, y - r.y) if r else None
    return None


class AK_OT_comp_drag(bpy.types.Operator):
    "Clic : ouvrir la compo. Glisser dans la timeline ou dans la vue : la poser comme un calque"
    bl_idname = "nemo_kit.comp_drag"
    bl_label = "Poser une compo"
    bl_options = {"INTERNAL"}
    name: StringProperty()

    def invoke(self, context, event):
        self.x, self.y, self.moved = event.mouse_x, event.mouse_y, False
        _taken[0] = self.name
        context.window_manager.modal_handler_add(self)
        if context.area:
            context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def aim(self, context, event):
        """Où tomberait la compo → {réglages de comp_layer.place}, None si ce n'est pas un endroit pour elle"""
        s, scene = bpy.data.scenes.get(self.name), context.scene
        folders_ops.drop = None
        if s is None or not s.get("ak_compo") or not in_comp(scene) or context.mode != "OBJECT":
            return None
        ici = under(context, event.mouse_x, event.mouse_y)
        if ici is None:
            return None
        w, a, r, x, y = ici
        if a.type == "DOPESHEET_EDITOR" and r.type in {"WINDOW", "CHANNELS"} and scene.ak_timeline and not scene.ak_2d:
            with context.temp_override(window=w, screen=w.screen, area=a, region=r):
                q = folders_ops.target(bpy.context, y, [])
                if q is None and folders_ops.blocks(bpy.context):
                    return None
            f = round(r.view2d.region_to_view(x, 0)[0]) if r.type == "WINDOW" else None
            if q is None:
                return {} if not comp_lien.loops(scene, s) else None
            if comp_lien.loops(comp_lien.host(scene, q[0]), s):
                return None
            folders_ops.drop = q[3:]
            return {"dest": q[0], "anchor": q[1], "after": q[2], "frame": f}
        if a.type == "VIEW_3D" and r.type == "WINDOW" and not comp_lien.loops(scene, s):
            v = a.spaces.active.region_3d
            p, d = region_2d_to_origin_3d(r, v, (x, y)), region_2d_to_vector_3d(r, v, (x, y))
            if abs(d.z) < 1e-6:
                return {}
            h = p - d * (p.z / d.z)
            near = abs(h.x) < .15 and abs(h.y) < .15    # tout près du centre : au centre
            return {"at": (0, 0) if near else (h.x, h.y)}
        return None

    def modal(self, context, event):
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            self.moved = self.moved or max(abs(event.mouse_x - self.x), abs(event.mouse_y - self.y)) > T().px(5)
            if self.moved:
                q, s = self.aim(context, event), bpy.data.scenes.get(self.name)
                bad = s is not None and in_comp(context.scene) and comp_lien.loops(context.scene, s)
                context.window.cursor_modal_set("CROSSHAIR" if q is not None else "STOP")
                context.workspace.status_text_set(loop(s) if bad else f"Poser « {self.name} » : lâcher dans la timeline ou dans la vue")
                T().redraw()
            return {"RUNNING_MODAL"}
        done = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not done and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        q = self.aim(context, event) if done and self.moved else None
        folders_ops.drop, _taken[0] = None, ""
        for a in units.partout(context):                # le panneau Projet aussi : sa ligne redevient une case
            a.tag_redraw()
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        if done and not self.moved:
            bpy.ops.nemo_kit.open_comp(name=self.name)
        elif q is not None:
            cl.place(context, bpy.data.scenes[self.name], **q)
            T().refresh_visibility(context.scene)
            cl.paid()
            bpy.ops.ed.undo_push(message="Poser une compo")
            warn(self, bpy.data.scenes[self.name])
        T().redraw()
        return {"FINISHED"} if self.moved else {"FINISHED", "PASS_THROUGH"}     # un simple clic : le panneau attend aussi le relâchement

    def cancel(self, context):
        folders_ops.drop, _taken[0] = None, ""


def _held(self, n=0):
    now = bpy.context.scene
    L = [s for s in bpy.data.scenes if not units.backstage(s)][n * MANY:(n + 1) * MANY]
    return [i < len(L) and L[i] == now for i in range(MANY)]


def _press(self, v, n=0):
    """Une case s'enfonce dès l'appui, un bouton seulement au relâchement : c'est ce qui permet de tirer"""
    L = [s for s in bpy.data.scenes if not units.backstage(s)][n * MANY:]
    i = next((i for i, (a, b) in enumerate(zip(v, _held(self, n))) if a != b), None)
    if i is not None and i < len(L):
        bpy.ops.nemo_kit.comp_drag("INVOKE_DEFAULT", name=L[i].name)


def _boxes(n):
    return BoolVectorProperty(name="Compos", size=MANY, get=lambda s: _held(s, n), set=lambda s, v: _press(s, v, n), options={"SKIP_SAVE"},
                              description="Clic : ouvrir la compo. Glisser dans la timeline ou dans la vue : la poser comme un calque")


def row(l, wm, s, now):
    """La ligne d'une compo dans le panneau Projet"""
    L = [q for q in bpy.data.scenes if not units.backstage(q)]
    i, r = L.index(s), l.row(align=True)
    icon = "SEQUENCE" if s.get("ak_compo") else "VIEW3D"
    r.alignment = "LEFT"
    if s.name == _taken[0]:                             # lâchée ailleurs, une case resterait enfoncée et avalerait le clic suivant : plus de case, plus d'attente
        r.label(text=s.name, icon=icon, translate=False)
    elif i < MANY * SETS:
        r.prop(wm, f"ak_a_poser{i // MANY or ''}", index=i % MANY, text=s.name, icon=icon, toggle=True, translate=False, emboss=s == now)
    else:
        r.operator("nemo_kit.open_comp", text=s.name, icon=icon, translate=False).name = s.name
    if s.get("ak_compo") and s != now and now.get("ak_compo"):
        q = r.row(align=True)
        q.enabled = not comp_lien.loops(now, s)
        b = q.operator("nemo_kit.comp", text="", icon="ADD", emboss=False)
        b.do, b.name = "PLACE", s.name


class AK_MT_comps(bpy.types.Menu):
    bl_idname = "AK_MT_comps"
    bl_label = "Ajouter une compo"

    def draw(self, context):
        l = self.layout
        L = [s for s in comps() if not comp_lien.loops(context.scene, s)]
        for s in L:
            b = l.operator("nemo_kit.comp", text=s.name, icon="SEQUENCE", translate=False)
            b.do, b.name = "PLACE", s.name
        if not L:
            l.label(text="Aucune autre compo à ajouter")


def in_menu(l, context, c):
    """Dans le menu d'un dossier"""
    if comp_lien.shown(c):
        l.operator("nemo_kit.comp", text="Ouvrir la compo").do = "OPEN"
        l.operator("nemo_kit.comp", text="Convertir en dossier").do = "PLAIN"
    else:
        l.operator("nemo_kit.comp", text="Convertir en compo").do = "MAKE"


classes = (AK_OT_comp, AK_OT_comp_drag, AK_MT_comps)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for n in range(SETS):
        setattr(bpy.types.WindowManager, f"ak_a_poser{n or ''}", _boxes(n))


def unregister():
    for n in range(SETS):
        delattr(bpy.types.WindowManager, f"ak_a_poser{n or ''}")
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
