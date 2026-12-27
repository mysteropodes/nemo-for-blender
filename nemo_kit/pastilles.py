"""Les deux carrés de couleur de la barre d'outils, Fond et Contour, l'un sur l'autre comme dans After : clic pour choisir la couleur, double flèche pour les échanger, pastille barrée pour « aucune », et la pipette.
Blender ne sait pas superposer deux boutons : la mise en page pose des boutons sans habit, et les carrés se dessinent par-dessus, à la même place."""
import bpy
from bpy.props import EnumProperty
from . import couleurs_dessin, gfx, peinture, toolbar
from .couleurs import srgb
from .peinture import FILL, LINE
from .style import DIM, FAINT, PANEL, TEXT, rgb
from .units import in_comp

SIDE, BIG = 38, 23                                      # le bloc et un carré, en points, dans la barre verticale
SCALE = 1.55                                            # l'agrandissement des boutons de la barre
_draws, _last = [], [None]
WATCHED = ("depsgraph_update_post", "frame_change_post", "undo_post", "redo_post")


def shown(context):
    return in_comp(context.scene) and (not context.scene.ak_2d or couleurs_dessin.ici(context)) and not context.window_manager.ak_native


def _button(l, do):
    if do in peinture.PROP and couleurs_dessin.ici(bpy.context):      # le sélecteur de Blender se ferme dès que la souris s'en va : le nôtre attend un clic, et ce clic mangerait le premier trait
        l.prop(bpy.context.window_manager, peinture.PROP[do], text="")
        return
    l.operator("nemo_kit.color", text="", emboss=False).do = do


def block(lay, context):
    """Sous les outils, dans la barre verticale : trois rangées de boutons nus qui suivent le dessin des carrés"""
    if not shown(context):
        return
    c, front, a, b = lay.column(align=True), context.window_manager.ak_pastille, SIDE - BIG, 2 * BIG - SIDE
    for h, parts in ((a, (FILL, FILL, "SWAP")), (b, (FILL, front, LINE)), (a, ("NONE", LINE, LINE))):
        r = c.row(align=True)
        r.scale_y = h / 20 + .001                       # Blender coupe au pixel du dessous
        for w, do in zip((a, b, a), parts):
            k = r.row(align=True)
            k.ui_units_x = w / 20
            k.active = k.enabled = do != "NONE" or not couleurs_dessin.ici(context)
            _button(k, do)
    lay.separator(factor=.6)
    r = lay.column()
    r.scale_x = r.scale_y = SCALE
    r.operator("nemo_kit.pipette", text="", icon="EYEDROPPER")


def head(l, context):
    """Le nom de la compo dans l'en-tête ; sa case a une largeur connue, sinon on ne saurait pas où tombent les carrés"""
    t = f"Composition : {context.scene.name}"
    r = l.row()
    r.ui_units_x = _wide(context, t)
    r.label(text=t, translate=False)


def _unit(context):
    """La case de Blender, en pixels : un bouton carré"""
    s = context.preferences.system
    return int(18 * s.ui_scale + .5) + 2 * s.pixel_size


def _wide(context, t):
    return min(12.0, gfx.width(t, 11 * context.preferences.system.ui_scale) / _unit(context) + .5)


def strip(l, context):
    """Dans l'en-tête, quand la barre est en haut"""
    if not shown(context):
        return
    r = l.row(align=True)
    for do in (FILL, LINE):
        k = r.row(align=True)
        k.ui_units_x = .7
        _button(k, do)
    r = l.row(align=True)
    r.operator("nemo_kit.color", text="", icon="ARROW_LEFTRIGHT").do = "SWAP"
    if not couleurs_dessin.ici(context):                # un trait a toujours une couleur
        r.operator("nemo_kit.color", text="", icon="PANEL_CLOSE").do = "NONE"
    r.operator("nemo_kit.pipette", text="", icon="EYEDROPPER")


# ---------------------------------------------------------------- le dessin
def _ink(c):
    return (*(srgb(v) for v in c), 1.0)


def _none(p, x0, y0, x1, y1, u):
    """Un carré blanc barré : aucune couleur"""
    p.rect(x0, y0, x1, y1, rgb("F4F3F1"), 1.5 * u)
    p.line([(x0 + 2 * u, y0 + 2 * u), (x1 - 2 * u, y1 - 2 * u)], rgb("E5484D"), 1.8 * u)


def square(p, x0, y0, n, u, what, q):
    """Un carré de côté n : plein pour le fond, en anneau pour le contour"""
    x1, y1, e = x0 + n, y0 + n, max(1, u)
    p.rect(x0 - e, y0 - e, x1 + e, y1 + e, rgb(PANEL), 3 * u)
    if q.color is None:
        _none(p, x0, y0, x1, y1, u)
    else:
        p.rect(x0, y0, x1, y1, _ink(q.color), 2 * u, rgb(FAINT), e)
    if what == LINE:
        k = n * .3
        p.rect(x0 + k, y0 + k, x1 - k, y1 - k, rgb(PANEL), 1 * u, rgb(FAINT), e)


def _pair(x, y, n, off, u, context):
    """Les deux carrés ; (x, y) : le coin haut gauche du fond. Celui sur lequel agissent « aucune » et la pipette est devant"""
    p, front = gfx.Pen(), context.window_manager.ak_pastille
    Q = {k: peinture.read(context, k) for k in (FILL, LINE)}
    at = {FILL: (x, y - n), LINE: (x + off[0], y - n - off[1])}
    for k in sorted(at, key=lambda k: k == front):
        square(p, *at[k], n, u, k, Q[k])
    p.flush()
    for k, q in Q.items():
        if q.mixed:                                     # couleurs différentes dans la sélection
            c = rgb(TEXT) if k == LINE or q.color is None or sum(_ink(q.color)[:3]) < 1.6 else (0, 0, 0, 1)
            gx, gy = (at[k][0] + n * .5, at[k][1] + n * .5) if k == LINE else (at[k][0] + n * .32, at[k][1] + n * .62)
            gfx.text(gx, gy - 4 * u, "?", 11 * u, c, center=True)


def _corners(x, y, u, none=True):
    """La double flèche et la pastille barrée, dans les deux coins libres. none : le dessin n'a pas de pastille barrée"""
    p, a, c, w = gfx.Pen(), (SIDE - BIG) * u, rgb(DIM), 1.3 * u
    cx, cy = x + SIDE * u - a / 2 + 1 * u, y - a / 2 + 1 * u
    p.line(gfx.arc(cx - 3 * u, cy - 3 * u, 5.5 * u, 90, 0, 6), c, w)
    p.tri((cx - 6 * u, cy + 2.5 * u), (cx - 3 * u, cy + 5 * u), (cx - 3 * u, cy), c)
    p.tri((cx + 2.5 * u, cy - 6 * u), (cx, cy - 3 * u), (cx + 5 * u, cy - 3 * u), c)
    k = 5 * u
    cx, cy = x + a / 2 - 1 * u, y - SIDE * u + a / 2 - 1 * u
    if none:
        _none(p, cx - k, cy - k, cx + k, cy + k, u)
    p.flush()


def _side():
    """Dans la barre verticale : sous toutes les familles d'outils"""
    c = bpy.context
    r = c.region
    if not shown(c) or r.width < 20:
        return
    u, w, bar = c.preferences.system.ui_scale, _unit(c), toolbar.BAR_2D if c.scene.ak_2d else toolbar.BAR
    rule = int(int(6 * u * .35) * SCALE)                # les arrondis de Blender, un par un : sinon l'écart grandit avec la taille de l'interface
    y = int(8 * u) + sum(map(len, bar)) * int(w * SCALE) + (len(bar) - 1) * rule + int(5 * u)
    x, k = int((r.width - SIDE * w / 20) / 2), w / 20
    y = round(r.view2d.view_to_region(0, 0, clip=False)[1]) - y
    _pair(x, y, BIG * k, ((SIDE - BIG) * k,) * 2, k, c)
    _corners(x, y, k, not couleurs_dessin.ici(c))


def _top():
    """Dans l'en-tête : après le nom de la compo et les outils"""
    from .docking import on_top
    c = bpy.context
    r = c.region
    if not shown(c) or not on_top():
        return
    u, w, bar = c.preferences.system.ui_scale, _unit(c), toolbar.BAR_2D if c.scene.ak_2d else toolbar.BAR
    x = (8 + 8) * u + (_wide(c, f"Composition : {c.scene.name}") + sum(map(len, bar)) + .35 * .4 * (len(bar) - 1)) * w
    _pair(r.view2d.view_to_region(x, 0, clip=False)[0] + 3 * u, r.height / 2 + 9.5 * u, 13 * u, (9 * u, 6 * u), u, c)


# ---------------------------------------------------------------- choisir la couleur
class AK_PT_color(bpy.types.Panel):
    bl_label = "Couleur"
    bl_space_type, bl_region_type = "VIEW_3D", "HEADER"
    bl_ui_units_x = 11

    def draw(self, context):
        l, what = self.layout, context.window_manager.ak_pastille
        choose(l, context, what)


def choose(l, context, what):
    """Le contenu du sélecteur"""
    k, q = peinture.PROP[what], peinture.read(context, what)
    d = holder(context)
    l.label(text="Fond" if what == FILL else "Contour", translate=False)
    if not q.layers and peinture.picked(context):
        l.label(text="Ce calque n'a pas de contour")
        return
    if q.mixed:
        l.label(text="Couleurs différentes dans la sélection", icon="INFO")
    l.template_color_picker(d, k, value_slider=True)
    r = l.row(align=True)
    r.prop(d, k + "_hexa", text="")
    r.operator("nemo_kit.pipette", text="", icon="EYEDROPPER")
    if what == LINE and not couleurs_dessin.ici(context):
        l.prop(d, "ak_peint_largeur", text="Épaisseur")


def holder(context):
    """Qui porte les réglages montrés : la compo quand on peint des calques (Cmd+Z les annule), la fenêtre pour les prochains (il n'y a rien à annuler)"""
    return context.scene if peinture.picked(context) else context.window_manager


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type in {"VIEW_3D", "NLA_EDITOR"}:
                for r in a.regions:
                    if r.type in {"TOOLS", "HEADER", "UI"}:
                        r.tag_redraw()


@bpy.app.handlers.persistent
def _watch(*_a):
    """Un autre calque choisi, une couleur animée, une annulation : les carrés suivent"""
    if not bpy.app.timers.is_registered(_later):
        bpy.app.timers.register(_later, first_interval=0)


def _later():
    c = bpy.context
    if c.scene and shown(c):
        now = [peinture.read(c, k) for k in (FILL, LINE)]
        if now != _last[0]:
            _last[0] = now
            redraw()


class AK_OT_color(bpy.types.Operator):
    "Fond et contour"
    bl_idname = "nemo_kit.color"
    bl_label = "Fond et contour"
    bl_options = {"UNDO"}
    do: EnumProperty(items=[
        (FILL, "Fond", "Couleur de fond des calques choisis. Rien de choisi : celle des prochaines formes et des prochains textes"),
        (LINE, "Contour", "Couleur du contour des calques choisis. Rien de choisi : celle des prochaines formes et des prochains textes"),
        ("SWAP", "Échanger", "Échanger le fond et le contour"),
        ("NONE", "Aucune couleur", "Enlever la couleur du carré de devant : le fond, ou le contour si c'est lui qu'on a cliqué en dernier")])

    @classmethod
    def description(cls, context, q):
        return bpy.app.translations.pgettext_tip(q.bl_rna.properties["do"].enum_items[q.do].description)

    def invoke(self, context, event):
        if self.do not in {FILL, LINE}:
            return self.execute(context)
        context.window_manager.ak_pastille = self.do
        redraw()
        bpy.ops.wm.call_panel("INVOKE_DEFAULT", name="AK_PT_color", keep_open=True)
        return {"CANCELLED"}                            # choisir laisse ses propres étapes d'annulation

    def execute(self, context):
        w, some = context.window_manager, bool(peinture.picked(context))
        if self.do == "SWAP":
            n = peinture.swap(context)
        elif self.do == "NONE":
            n = peinture.write(context, w.ak_pastille, None)
        else:
            w.ak_pastille = self.do
            return {"CANCELLED"}
        redraw()
        if some and not n:
            self.report({"INFO"}, "Un solide n'a que son fond : rien à changer")
        return {"FINISHED"} if n else {"CANCELLED"}


class AK_OT_pipette(bpy.types.Operator):
    "Prendre une couleur : cliquer n'importe où dans la compo ou l'interface. Glisser : la moyenne. Échap : abandonner. La couleur va au carré de devant ; Maj+clic : à l'autre"
    bl_idname = "nemo_kit.pipette"
    bl_label = "Pipette"

    def invoke(self, context, event):
        w = context.window_manager
        what = w.ak_pastille if not event.shift else LINE if w.ak_pastille == FILL else FILL
        some = peinture.picked(context)
        if some and not peinture.picked(context, what):
            self.report({"INFO"}, "Ce calque n'a pas de contour")
            return {"CANCELLED"}
        path = ("scene." if some else "window_manager.") + peinture.PROP[what]
        bpy.ops.ui.eyedropper_color("INVOKE_DEFAULT", prop_data_path=path)
        return {"FINISHED"}


classes = (AK_PT_color, AK_OT_color, AK_OT_pipette)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.ak_pastille = EnumProperty(name="Carré de devant", items=[(FILL, "Fond", ""), (LINE, "Contour", "")])
    if not bpy.app.background:
        _draws.extend((bpy.types.SpaceView3D.draw_handler_add(f, (), k, "POST_PIXEL"), k) for f, k in ((_side, "TOOLS"), (_top, "HEADER")))
        for h in WATCHED:
            getattr(bpy.app.handlers, h).append(_watch)


def unregister():
    for h in WATCHED:
        L = getattr(bpy.app.handlers, h)
        if _watch in L:
            L.remove(_watch)
    if bpy.app.timers.is_registered(_later):            # sinon il cherche nos réglages après leur départ
        bpy.app.timers.unregister(_later)
    while _draws:
        bpy.types.SpaceView3D.draw_handler_remove(*_draws.pop())
    del bpy.types.WindowManager.ak_pastille
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
