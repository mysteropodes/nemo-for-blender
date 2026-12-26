"""Titres des colonnes de la timeline, à la souris, comme dans After : tirer un bord change la largeur, le double-clic l'ajuste au plus long contenu, tirer un titre déplace la colonne.
La liste garde sa largeur : ce qu'une colonne gagne, ses voisines le rendent, sans passer sous leur plus petite largeur. Aucune ne disparaît pendant qu'on tire"""
import bpy
from bpy.props import StringProperty
from . import caches, col_places, columns, comp_lien, liste_calque, mattes_image, precomp, tl_appui, tl_colonnes, tl_places, tl_rows, tl_survol
from .fusion_modes import NAMES as MODES
from .gfx import width
from .units import T, in_timeline
from .reperes import a_blender, partout

GRAB = 4                                                # distance où un bord se laisse prendre


def band(region, my):
    """Sur les titres ?"""
    t = T()
    return region.type == "CHANNELS" and t.marker_band(region)[0] <= my < t.work_band(region)[1]


def border(region, mx):
    """(rang de la colonne à gauche, place) du bord sous la souris, ou None"""
    L = [(abs(x - mx), n, x) for n, x in col_places.borders(tl_colonnes.slots(region))]
    best = min(L, default=None)
    return best[1:] if best and best[0] <= T().px(GRAB) else None


# ---------------------------------------------------------------- largeur du plus long contenu
def lines(context, region):
    """[(calque ou contrôle ou None, dossier ou None, retrait)] de toutes les lignes, celles qui ont défilé comprises"""
    rows, subs, *_ = T().rows(context, region)
    return [(o, None, tl_rows.depth.get(o.name, 0)) for _i, o, _a, _b in rows] + [(precomp.ctl(c), c, d or 0) for c, p, _a, _b, d in subs if p == T().ROW_FOLDER]


def words(k, o, c, sc):
    """Ce qu'écrit une ligne dans la colonne k, et la place prise autour, en points"""
    if k == "PARENT" and o:
        return (T().parent_name(o) if precomp.up(o) else "Aucun"), 34
    if k == "MATTE" and o and (precomp.is_ctl(o) or mattes_image.can(o)):
        P = caches.plain(o)
        n, z = len(P), mattes_image.target(P[0][1]) if P else None
        return ("Pas de cache" if not n else z.name if n == 1 and z else f"{n} caches"), 68 if n == 1 else 36
    if k == "MODE":
        m = c if c else o.active_material if o.get("ak_calque") else None
        return (MODES.get(m.ak_mode, "Normal"), 30) if m else ("", 0)
    if k in col_places.TIMES:
        r = columns.span(sc, o, c)
        return (columns.value(sc, k, o, r), 11) if r else ("", 0)
    return "", 0


def want(context, region, k):
    """La largeur que demande le plus long contenu d'une colonne, son titre compris"""
    u, sc = T().px, context.scene
    if k == "NAME":
        out = [u(tl_places.NAME + 40)]
        for o, c, d in lines(context, region):
            x, n = c or o, tl_places.NAME + liste_calque.INDENT * min(d, 6)
            marks = 14 * ((o in {mattes_image.target(q) for z in T().layers(context) for _i, q in caches.plain(z)}) + bool(x.ak_guide) + bool(x.ak_shy and "SHY" in columns.hidden))
            out.append(u(n + marks + (34 if c else 8)) + width(comp_lien.title(x), u(12 if c else 11)))
        return round(max(out))
    title = {"MODE": "Mode", "MATTE": "Cache", "PARENT": "Parent", **columns.TITLE}[k]
    out = [width(title, u(10)) + u(12)]
    for o, c, _d in lines(context, region):
        s, more = words(k, o, c, sc)
        out.append(width(s, u(10)) + u(more) if s else 0)
    return round(max(out)) + 1


def adjust(context, region, K):
    """Chacune de ces colonnes prend la largeur de son plus long contenu, le nom en premier"""
    S = tl_colonnes.slots(region)
    for k in sorted(K, key=lambda k: k == "NAME"):
        size = col_places.fit(S, k, want(context, region, k), tl_colonnes.least(S))
        x, out = 0, []
        for q, _a, _b in S:
            out.append((q, x, x + size[q]))
            x += size[q]
        S = out
    tl_colonnes.keep_sizes({k: b - a for k, a, b in S})
    tl_colonnes.save()


class AK_OT_col_fit(bpy.types.Operator):
    "La colonne prend la largeur de son plus long contenu"
    bl_idname = "nemo_kit.col_fit"
    bl_label = "Ajuster la largeur au contenu"
    col: StringProperty(options={"SKIP_SAVE", "HIDDEN"})

    def execute(self, context):
        a = next((a for a in [context.area, *partout(context)] if a and a.type == "DOPESHEET_EDITOR" and a.spaces.active.mode != "TIMELINE" and not a_blender(a.spaces.active)), None)
        r = a and next((r for r in a.regions if r.type == "CHANNELS" and r.width > 8), None)
        if not r:
            return {"CANCELLED"}
        with context.temp_override(window=next(w for w in context.window_manager.windows if a in list(w.screen.areas)), area=a, region=r):
            K = [q[0] for q in tl_colonnes.slots(r) if q[0] not in col_places.FIXED]
            if self.col and self.col not in K:
                return {"CANCELLED"}
            adjust(bpy.context, r, [self.col] if self.col else K)
        return {"FINISHED"}


# ---------------------------------------------------------------- tirer
class AK_OT_col_title(bpy.types.Operator):
    "Tirer un bord change la largeur de la colonne, le double-clic l'ajuste à son contenu ; tirer le titre déplace la colonne"
    bl_idname = "nemo_kit.col_title"
    bl_label = "Titres des colonnes"
    bl_options = {"INTERNAL"}

    @tl_appui.follows
    def invoke(self, context, event):
        r, self.x = context.region, event.mouse_region_x
        self.was, self.order, self.moved, self.to = dict(tl_colonnes.widths), list(tl_colonnes.order), False, None
        self.S, b = tl_colonnes.slots(r), border(r, self.x)
        self.n = b[0] if b else None
        tl_survol.spot = None
        if b:
            if event.value == "DOUBLE_CLICK":
                k = self.S[b[0]][0]                     # la colonne qui finit là ; après des icônes, celle qui y commence
                adjust(context, r, [k if k not in col_places.FIXED else self.S[b[0] + 1][0]])
                return {"FINISHED"}
            tl_survol.edge, tl_survol.held = b[1], True
        else:
            self.k = columns.at(r, self.x)
            if self.k not in col_places.ORDER or len(self.S) < 3:
                return {"CANCELLED"}
        context.window_manager.modal_handler_add(self)
        r.tag_redraw()
        return {"RUNNING_MODAL"}

    def edge(self, d):
        """Les largeurs du départ, le bord déplacé de d"""
        size = col_places.pull(self.S, self.n, d, tl_colonnes.least(self.S))
        tl_colonnes.widths.clear()
        tl_colonnes.widths.update(self.was)
        tl_colonnes.keep_sizes(size)
        tl_survol.edge = sum(size[q[0]] for q in self.S[:self.n + 1])

    def finish(self, context):
        tl_survol.held, tl_survol.edge, tl_survol.title = False, None, None
        context.window.cursor_modal_restore() if self.moved else None
        context.region.tag_redraw()

    def modal(self, context, event):
        mx = event.mouse_region_x
        if event.type == "MOUSEMOVE":
            if not self.moved:
                if abs(mx - self.x) < T().px(1 if self.n is not None else 4):
                    return {"RUNNING_MODAL"}
                self.moved = True
                context.window.cursor_modal_set("MOVE_X" if self.n is not None else "HAND_CLOSED")
            if self.n is not None:
                self.edge(mx - self.x)
            else:
                self.to, line = col_places.moved(self.order, self.S, self.k, mx)
                tl_survol.title = self.k, max(0, min(mx, context.region.width)), line
            context.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            if self.moved:
                if self.n is None:
                    tl_colonnes.order[:] = self.to
                tl_colonnes.save()
            self.finish(context)
            return {"FINISHED"}
        if event.type in {"ESC", "RIGHTMOUSE"}:
            tl_colonnes.widths.clear()
            tl_colonnes.widths.update(self.was)
            self.finish(context)
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


def press(context, event):
    """Clic sur les titres. Il ne laisse pas d'annulation : ce n'est pas le projet qui change"""
    if not in_timeline(context) or not band(context.region, event.mouse_region_y):
        return None
    bpy.ops.nemo_kit.col_title("INVOKE_DEFAULT")
    return {"CANCELLED"}


def register():
    for c in (AK_OT_col_fit, AK_OT_col_title):
        bpy.utils.register_class(c)
    tl_survol.taps.append(press)


def unregister():
    tl_survol.taps.remove(press)
    for c in (AK_OT_col_title, AK_OT_col_fit):
        bpy.utils.unregister_class(c)
