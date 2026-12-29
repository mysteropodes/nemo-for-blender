"""Ce que les guides font aux traits : le pinceau de Blender reste celui qui dessine, puis le trait fini est copié en miroir, corrigé ou reporté sur d'autres dessins.
Quand un guide doit tenir la main (perspective, règle courbe) ou que le trait n'est pas un vrai trait (ombre), c'est le geste d'ici qui l'écrit.
Pinceau d'ombre : des traits de couleur qui séparent les zones pour le pot, visibles à l'écran seulement."""
import time
import bpy
import numpy as np
from . import anim2d, brosse_trait, brosses, bucket, canvas, cases, couleurs_dessin, guides2d, guides_decor, liens, paint, trait_rempli
from .comp import PX, frame
from .reperes import T, in_comp
from .traits_pose import add, flat, mene, plane, rewrite, take

SHADE = "ombre_couleur"                                 # sur un trait d'ombre : le numéro de sa couleur, à partir de 1
TINTS = ("FF3355", "FF8800", "FFDD00", "22CC55", "2288FF", "AA55FF")
live = {"o": "", "n": 0, "on": False, "key": False, "path": None}     # le trait en cours : son calque, et combien de traits il y avait avant


def tool(context):
    """L'outil de dessin, sauf ceux de Blender que le kit ne connaît pas (ils se diraient pinceau)"""
    from .outil_actif import DRAW, current
    q = context.workspace.tools.from_space_view3d_mode(context.mode)
    k = current(context)
    return k if context.mode == "PAINT_GREASE_PENCIL" and q and (q.idname in DRAW.values() or "Fill" in q.idname or "rase" in q.idname) else ""


def drawing(context):
    s = context.scene
    return in_comp(s) and s.ak_2d and context.region_data is not None and not context.window_manager.ak_native and anim2d.drawn(context.object) and "ak_espace" not in context.object


def held(f, k):
    """Le trait doit-il être écrit par le geste d'ici ?"""
    if k == "BRUSH":
        return f.persp or f.curve or f.shadow or f.rempli or brosses.on()
    return k in {"G_LINE", "G_BOX", "G_CIRCLE"} and (k != "G_LINE" and f.rempli or f.sym or f.multi or k == "G_LINE" and f.persp or brosses.on())


# ---------------------------------------------------------------- après le trait
def others(context, o, lay, f, scope):
    """Les autres dessins clés visés : ceux des cases choisies, ou tous"""
    ks = {q.frame_number: q for q in lay.frames if q.keyframe_type != "BREAKDOWN"}
    here = anim2d.holder(ks, f)
    if scope == "ALL":
        L = list(ks)
    else:
        a, b = cases.range_of(context)
        L = {anim2d.holder(ks, q) for q in range(a, b + 1)}
    L = [ks[k] for k in sorted(k for k in L if k is not None and k != here)]
    return [q.drawing for q in liens.once([ks[here], *L])][1:] if here is not None else [q.drawing for q in liens.once(L)]


def finish(context, o, n, straight=False):
    """Les guides sur les traits posés depuis qu'il y en avait n → combien d'autres dessins ont été touchés"""
    s, f, lay = context.scene, context.scene.ak_flot, o.data.layers.active
    dr = bucket.shown(lay, s.frame_current)
    k = len(dr.strokes) - n if dr else 0
    if k <= 0:
        return 0
    back = context.scene.tool_settings.use_gpencil_draw_onback
    rows = list(range(k)) if back else list(range(n, n + k))
    go, home = plane(o, s)
    if f.predict and not straight and k == 1:
        g = guides2d.guess(go(flat(dr, rows[0])))
        if g:
            rewrite(dr, rows[0], home(g[0]), g[1])
    if f.sym:
        for i in rows:
            c = guides2d.cut(f, go(flat(dr, i)))
            if c:
                st = dr.strokes[i]
                st.remove_points(len(st.points) - c[0])
                p = dr.strokes[i].points[-1]
                p.position = (*home(c[1][None])[0], p.position[2])
        src = take(dr, rows)
        P = src["attrs"]["position"][2]
        xy, new = go(P), []
        for m, t in guides2d.copies(f):
            Q = P.copy()
            Q[:, :2] = home(xy @ m.T + t)
            src["attrs"]["position"] = ("FLOAT_VECTOR", "POINT", Q)
            copy = add(dr, src)
            trait_rempli.neufs(dr, copy)
            new += copy
        if back:                                        # derrière le dessin : les copies aussi
            dr.reorder_strokes(new_indices=[*new, *range(new[0])])
            rows = list(range(k + len(new)))
        else:
            rows += new
    guides_decor.tient(s, o, dr, rows, k)
    done = 0
    if f.multi:
        src = take(dr, rows)
        for d in others(context, o, lay, s.frame_current, f.scope):
            m = len(d.strokes)
            new = add(d, src)
            trait_rempli.neufs(d, new)
            trait_rempli.recale(d)
            if back and m:
                d.reorder_strokes(new_indices=[*new, *range(m)])
            done += 1
    trait_rempli.recale(dr)
    dr.tag_positions_changed()
    anim2d.touch(o)
    return done


def before(context):
    """Combien de traits il y aura avant celui qui commence. Sur une image tenue, Blender ouvre un nouveau dessin"""
    o, s = context.object, context.scene
    lay = o.data.layers.active
    dr = bucket.shown(lay, s.frame_current)
    new = s.tool_settings.use_keyframe_insert_auto and s.frame_current not in {q.frame_number for q in lay.frames}
    return 0 if dr is None or new and not s.tool_settings.use_gpencil_draw_additive else len(dr.strokes)


class AK_OT_stroke_before(bpy.types.Operator):
    bl_idname = "nemo_kit.stroke_before"
    bl_label = "Avant le trait"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        live.update(o=context.object.name, n=before(context), on=True)
        return {"FINISHED"}


class AK_OT_stroke_after(bpy.types.Operator):
    bl_idname = "nemo_kit.stroke_after"
    bl_label = "Après le trait"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        live["on"] = False
        tell(self, context, finish(context, context.object, live["n"]))
        return {"FINISHED"}


def tell(op, context, n):
    f = context.scene.ak_flot
    if f.multi:
        op.report({"INFO"}, f"Trait reporté sur {n} autres dessins" if n else "Aucun autre dessin : choisir des cases dans la timeline")


class AK_OT_stroke_guided(bpy.types.Macro):
    "Dessiner avec la symétrie, le trait prédictif ou plusieurs images"
    bl_idname = "nemo_kit.stroke_guided"
    bl_label = "Trait"
    bl_options = {"UNDO"}

    @classmethod
    def poll(cls, context):
        if not drawing(context) or tool(context) != "BRUSH":
            return False
        f = context.scene.ak_flot
        return (f.sym or f.multi or f.predict) and not held(f, "BRUSH")


# ---------------------------------------------------------------- le geste d'ici
def open_frame(o, lay, s, n):
    """Le dessin où écrire : sur une image tenue, il s'en ouvre un neuf → son image, ou None s'il existait"""
    f = s.frame_current
    if f in {q.frame_number for q in lay.frames} or not (s.tool_settings.use_keyframe_insert_auto or bucket.shown(lay, f) is None):
        return None
    old = anim2d.holder({q.frame_number for q in lay.frames}, f)
    lay.frames.copy(old, f) if n else lay.frames.new(f)
    liens.copied(o.data, old, f) if n else liens.note(o.data, {f: None})
    next(q for q in lay.frames if q.frame_number == f).keyframe_type = "KEYFRAME"
    return f


class Geste:
    """Ce que font tous les gestes d'ici : suivre la main, écrire le trait au fur et à mesure, annuler, finir. La boîte de Blender est dans les classes qui en héritent"""
    fond, seul = None, False                            # le rang du remplissage sous ce trait, s'il en a un ; seul : pas de contour

    def debut(self):
        """Le rang de ce que le geste a posé en premier"""
        return self.n if self.fond is None else self.fond

    def remplit(self, context, dr):
        """La forme se remplit sous le contour, si le carré Fond est allumé"""
        f = context.scene.ak_flot
        if not f.rempli or self.shade or self.kind == "G_LINE" or self.look and self.look.b["sorte"] == "FILL":
            return
        self.seul, self.fond = not f.contour, trait_rempli.ouvre(dr, couleurs_dessin.read(context, "FILL"), self.brush.strength)
        self.n = self.fond + 1

    def at(self, context, x, y):
        """La souris en pixels de la compo"""
        g = frame(context)
        x, y = canvas.of(context, f=g).flat(x, y)
        return np.array(((x - g[0]) / self.k, (g[3] - y) / self.k))

    def push(self, event):
        return self.r * (max(.05, event.pressure) if self.brush.use_pressure_size else 1)

    def alpha(self, event):
        return self.brush.strength * (event.pressure if self.brush.use_pressure_strength else 1)

    def step(self, context, event):
        f, p = context.scene.ak_flot, np.array((event.mouse_region_x, event.mouse_region_y), float)
        if self.brush.use_smooth_stroke and self.kind == "BRUSH":      # stabilisateur : la main tire le trait au bout d'un fil
            d = p - self.pull
            n = float(np.linalg.norm(d))
            if n <= self.brush.smooth_stroke_radius:
                return
            p = self.pull = self.pull + d * (1 - self.brush.smooth_stroke_radius / n)
        q = self.at(context, *p)
        if self.kind != "BRUSH":
            self.shape(q, event.shift, f)
            return
        if np.linalg.norm(q - self.raw) * self.k < 1.5:
            return
        self.raw, r, a = q, self.push(event), self.alpha(event)
        if self.rule:
            _d, i, q = guides2d.touch(*self.rule, q)
            way = guides2d.follow(*self.rule, self.rank, i)
            self.P += way
            self.R += [r] * len(way)
            self.A += [a] * len(way)
            self.F += [event.pressure] * len(way)
            self.H += [self.now()] * len(way)
            self.rank = i
        elif self.axes:
            q = guides2d.lean(self.axes, self.a, q, f.force / 100)
            if f.force >= 100:                          # droit à la règle : un seul segment
                self.P, self.R, self.A, self.F, self.H = (v[:1] for v in (self.P, self.R, self.A, self.F, self.H))
        self.P.append(q)
        self.R.append(r)
        self.A.append(a)
        self.F.append(event.pressure)
        self.H.append(self.now())

    def now(self):
        return time.perf_counter() - self.t0

    def shape(self, b, even, f):
        a, n = self.a, 24
        if self.kind == "G_LINE":
            if self.axes:
                b = guides2d.straight(self.axes, a, b, f.force / 100)
            elif even:
                q, _g = guides2d.nearest([np.array((np.cos(t), np.sin(t))) for t in np.radians((0, 45, 90, 135))], b - a)
                b = a + q * float((b - a) @ q) if q is not None else b
            P = a + (b - a) * np.linspace(0, 1, n)[:, None]
        else:
            d = b - a
            if even:
                d = np.where(d < 0, -1, 1) * np.abs(d).max()
            if self.kind == "G_BOX":
                P = a + d * np.array(((0, 0), (1, 0), (1, 1), (0, 1)))
            else:
                t = np.linspace(0, 2 * np.pi, 65)[:-1, None]
                P = a + d / 2 + d / 2 * np.c_[np.cos(t), np.sin(t)]
        self.P, self.R, self.A = list(P), [self.r] * len(P), [self.A[0]] * len(P)
        self.F, self.H = [1.0] * len(P), list(np.arange(len(P)) * .02)

    def neat(self):
        """Le trait prédictif, avec la matière de la brosse"""
        g = guides2d.guess(np.array(self.P))
        if g:
            P = np.r_[g[0], g[0][:1]] if g[1] else g[0]
            u, v = np.linspace(0, 1, len(P)), np.linspace(0, 1, len(self.F))
            self.F, self.H = list(np.interp(u, v, self.F)), list(np.interp(u, v, self.H))
            self.P, self.closed = list(P), g[1]

    def calm(self, context):
        """Le geste sans son tremblement. Pendant le trait comme au relâcher : lâcher la souris ne le redessine pas"""
        libre = self.kind == "BRUSH" and not self.rule and context.scene.ak_flot.force < 100
        return brosse_trait.calme(self.P) if libre and not self.fini else np.array(self.P, float)

    def write(self, context, last=False):
        o = context.object
        dr = bucket.shown(o.data.layers.active, self.fr)
        if self.seul:
            P = self.calm(context)
            trait_rempli.met(dr, self.fond, self.home(P))
            live["path"] = P, 2, True
            anim2d.touch(o)
            context.area.tag_redraw()
            return
        if self.look:
            brut, self.P = self.P, self.calm(context)
            live["path"] = self.look.write(dr, self.n, self, last)
            if self.fond is not None:
                trait_rempli.sous(dr, self.fond, self.home(self.P))
            self.P = brut
            anim2d.touch(o)
            context.area.tag_redraw()
            return
        if self.shade:
            from .rulers import rgb
            col = rgb(TINTS[context.scene.ak_flot.tint])
        else:
            col = (*self.brush.color, 1)
        mene(dr, self.n, self.home(self.calm(context)), radius=self.R, opacity=self.A, vertex_color=col)
        dr.strokes[self.n].cyclic = self.kind in {"G_BOX", "G_CIRCLE"}
        if self.fond is not None:
            trait_rempli.sous(dr, self.fond, None)
        dr.tag_positions_changed()
        anim2d.touch(o)
        context.area.tag_redraw()

    def modal(self, context, event):
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            self.step(context, event)
            self.write(context)
            return {"RUNNING_MODAL"}
        o = context.object
        lay = o.data.layers.active
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            live["on"] = False
            if self.new is not None:
                lay.frames.remove(self.new)
            else:
                (lambda d: d.remove_strokes(indices=list(range(self.debut(), len(d.strokes)))))(bucket.shown(lay, self.fr))
            anim2d.touch(o)
            context.area.tag_redraw()
            return {"CANCELLED"}
        if event.type != "LEFTMOUSE" or event.value != "RELEASE":
            return {"RUNNING_MODAL"}
        live.update(on=False, path=None)
        if self.look and context.scene.ak_flot.predict and self.kind == "BRUSH":
            self.P = list(self.calm(context))
            self.neat()
            self.fini = True
        self.write(context, True)
        dr, n = bucket.shown(lay, self.fr), self.debut()
        if self.fond is not None and not self.seul:
            trait_rempli.lie(dr, self.fond)
        if self.shade:
            shade(dr, n, context.scene.ak_flot.tint)
        if context.scene.tool_settings.use_gpencil_draw_onback and n:
            dr.reorder_strokes(new_indices=[*range(n, len(dr.strokes)), *range(n)])
        self.finish(context, o, n)
        context.area.tag_redraw()
        return {"FINISHED"}

    def begin(self, event, p):
        """Le premier point"""
        self.P, self.R, self.A, self.a, self.raw, self.pull = [p], [self.push(event)], [self.alpha(event)], p, p, np.array((event.mouse_region_x, event.mouse_region_y), float)
        self.F, self.H, self.t0 = [event.pressure], [0.0], time.perf_counter()
        self.rule, self.rank, self.axes, self.fini, live["path"] = None, 0, [], False, None

    def finish(self, context, o, n):
        tell(self, context, finish(context, o, n, straight=True))


class AK_OT_stroke(Geste, bpy.types.Operator):
    "Dessiner en suivant la perspective ou la règle courbe"
    bl_idname = "nemo_kit.stroke"
    bl_label = "Trait"
    bl_options = {"UNDO"}

    @classmethod
    def poll(cls, context):
        return drawing(context) and context.object.data.layers.active is not None and held(context.scene.ak_flot, tool(context))

    def invoke(self, context, event):
        o, s, f = context.object, context.scene, context.scene.ak_flot
        lay, libre = o.data.layers.active, getattr(event, "shift", False) and tool(context) == "BRUSH"
        if libre and not guides_decor.allume(s):         # Maj lisse les traits, comme dans Blender ; dans un décor, elle dessine à main levée
            return {"PASS_THROUGH"}
        if lay.lock or lay.hide:
            self.report({"WARNING"}, "Ce sous-calque est verrouillé ou masqué")
            return {"CANCELLED"}
        r3, k = context.region_data, frame(context)
        if k is None:                                   # avant d'ouvrir un dessin neuf, qui resterait vide
            self.report({"WARNING"}, "Revenir à la vue caméra pour dessiner avec les guides")
            return {"CANCELLED"}
        self.kind, self.fr = tool(context), s.frame_current
        self.shade = f.shadow and self.kind == "BRUSH"
        n = before(context)
        self.new = open_frame(o, lay, s, n)
        b = s.tool_settings.gpencil_paint.brush
        self.k = (k[2] - k[0]) / s.render.resolution_x   # pixels d'écran par pixel de compo
        scale = max(1e-6, abs(o.matrix_world.to_2x2().determinant()) ** .5)
        self.wide = PX * scale                          # pixels de la compo par unité de rayon
        self.r = (b.unprojected_size / 2 if b.use_locked_size == "SCENE" else b.size / 2 / self.k / PX) / scale
        self.brush, self.look = b, None if self.shade else brosses.start(b)
        x, y = event.mouse_region_x, event.mouse_region_y
        p = self.at(context, x, y)
        self.begin(event, p)
        if f.curve and self.kind == "BRUSH":
            R, closed = guides2d.ruler(f)
            d, i, q = guides2d.touch(R, closed, p)
            if d * self.k < 16 * (T().px(1) if T() else 1):
                self.rule, self.rank, self.P[0] = (R, closed), i, q
        self.axes = guides2d.axes(f, p) if f.persp and self.kind in {"BRUSH", "G_LINE"} and self.rule is None and not libre else []
        self.home = plane(o, s)[1]
        live.update(o=o.name, n=n, on=True)
        dr = bucket.shown(lay, self.fr)
        self.n = len(dr.strokes)
        self.remplit(context, dr)
        if self.look or self.seul:
            self.write(context)
            context.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}
        dr.add_strokes([1])
        st = dr.strokes[self.n]
        st.material_index = paint.LINE
        dr.set_types(type="POLY", indices=[self.n])
        caps = b.gpencil_settings.caps_type if hasattr(b.gpencil_settings, "caps_type") else "ROUND"
        if caps == "FLAT":
            st.start_cap = st.end_cap = 1
        self.write(context)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}


# ---------------------------------------------------------------- traits d'ombre
def shade(dr, i, tint):
    """Le trait devient une limite invisible au rendu : le pot s'y arrête, l'écran seul la montre"""
    st = dr.strokes[i]
    for p in st.points:
        p.radius, p.opacity = .01, 0
    st.hide_stroke = True
    bucket.put(dr, bucket.SHUT, [i], 1)
    a = dr.attributes.get(SHADE) or dr.attributes.new(SHADE, "INT", "CURVE")
    a.data[i].value = tint + 1
    dr.tag_positions_changed()


def shades(dr):
    """[(trait, numéro de couleur)]"""
    v = bucket.raw(dr, SHADE) if dr else None
    return [(int(i), int(v[i, 0]) - 1) for i in np.flatnonzero(v[:, 0])] if v is not None else []


class AK_OT_shades(bpy.types.Operator):
    "Retire les traits d'ombre de ce dessin. Les aplats posés restent"
    bl_idname = "nemo_kit.shades_clear"
    bl_label = "Effacer les traits d'ombre"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return anim2d.drawn(context.object)

    def execute(self, context):
        n = 0
        for lay in context.object.data.layers:
            dr = bucket.shown(lay, context.scene.frame_current)
            rows = [i for i, _t in shades(dr)]
            if rows:
                dr.remove_strokes(indices=rows)
                n += len(rows)
        if not n:
            self.report({"INFO"}, "Aucun trait d'ombre sur ce dessin")
            return {"CANCELLED"}
        anim2d.touch(context.object)
        return {"FINISHED"}


def current(context):
    """(points en pixels de compo, épaisseur) du trait qu'on est en train de faire"""
    o = context.object
    if not live["on"] or o is None or o.name != live["o"] or not o.data.layers.active:
        return None
    if live["path"] is not None:
        return live["path"]
    dr = bucket.shown(o.data.layers.active, context.scene.frame_current)
    if dr is None or len(dr.strokes) <= live["n"]:
        return None
    st = dr.strokes[0 if context.scene.tool_settings.use_gpencil_draw_onback and len(dr.strokes) == 1 else -1]
    n = len(st.points)
    if n < 2:
        return None
    L = [st.points[i] for i in range(0, n, max(1, n // 80))] + [st.points[n - 1]]
    k = abs(o.matrix_world.to_2x2().determinant()) ** .5 * PX
    return plane(o, context.scene)[0](np.array([p.position[:] for p in L], float)), 2 * k * max(p.radius for p in L), st.cyclic


keys = []
classes = (AK_OT_stroke_before, AK_OT_stroke_after, AK_OT_stroke_guided, AK_OT_stroke, AK_OT_shades)
LINES = ("3D View Tool: Paint Grease Pencil, Line", "3D View Tool: Paint Grease Pencil, Box", "3D View Tool: Paint Grease Pencil, Circle")


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for n in ("NEMO_KIT_OT_stroke_before", "GREASE_PENCIL_OT_brush_stroke", "NEMO_KIT_OT_stroke_after"):
        AK_OT_stroke_guided.define(n)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="Grease Pencil Draw Mode", space_type="EMPTY")
        for n, shift in (("nemo_kit.stroke", False), ("nemo_kit.stroke", True), ("nemo_kit.stroke_guided", False)):
            keys.append((km, km.keymap_items.new(n, "LEFTMOUSE", "PRESS", shift=shift)))
        for n in LINES:
            km = kc.keymaps.new(name=n, space_type="VIEW_3D", region_type="WINDOW")
            for shift in (False, True):
                keys.append((km, km.keymap_items.new("nemo_kit.stroke", "LEFTMOUSE", "PRESS", shift=shift)))


def unregister():
    for km, k in keys:
        km.keymap_items.remove(k)
    keys.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
