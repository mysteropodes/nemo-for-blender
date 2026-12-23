"""Mode Animation 2D, comme dans Nemo : la même compo et les mêmes calques, mais une timeline de cases pour dessiner image par image.
Ici : ce que font les touches F5, F6, F7… et le passage d'un mode à l'autre. La grille est dans cells.py."""
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from . import paint, units
from .units import T, in_comp

FAR = 1_000_000                                        # rangement provisoire pendant un déplacement
clip = []                                              # copie : [(décalage, [dessin de chaque sous-calque])]
clip_len = 0
FIELD = {"FLOAT": ("value", 1, np.float32), "INT": ("value", 1, np.int32), "INT8": ("value", 1, np.int32), "BOOLEAN": ("value", 1, bool), "FLOAT_VECTOR": ("vector", 3, np.float32),
         "FLOAT2": ("vector", 2, np.float32), "FLOAT_COLOR": ("color", 4, np.float32), "BYTE_COLOR": ("color", 4, np.float32), "QUATERNION": ("value", 4, np.float32)}


def drawn(o):
    """Est-ce un calque de dessin ?"""
    return o is not None and o.type == "GREASEPENCIL"


def busy(f):
    return f.drawing is not None and len(f.drawing.strokes) > 0


def keys(o):
    """{image: "FULL", "EMPTY" ou "TWEEN"} des images clés du calque"""
    out = {}
    for lay in o.data.layers:
        for f in lay.frames:
            n = f.frame_number
            k = "TWEEN" if f.keyframe_type == "BREAKDOWN" else "FULL" if busy(f) else "EMPTY"
            if out.get(n, "EMPTY") == "EMPTY":
                out[n] = k
    return dict(sorted(out.items()))


def holder(ks, f):
    """L'image clé affichée à l'image f"""
    return max((k for k in ks if k <= f), default=None)


def after(ks, f):
    return min((k for k in ks if k > f), default=None)


def remap(o, move):
    """Déplace des images clés {ancienne: nouvelle}, toutes ensemble ; celles qui sont à l'arrivée sont remplacées"""
    from . import drawings
    move = {a: b for a, b in move.items() if a != b}
    for lay in o.data.layers:
        have = {f.frame_number for f in lay.frames}
        mine = {a: b for a, b in move.items() if a in have}
        for b in set(mine.values()) & (have - set(mine)):
            lay.frames.remove(b)
        for a in mine:
            lay.frames.move(a, a + FAR)
        for a, b in mine.items():
            lay.frames.move(a + FAR, b)
    drawings.follow(o, move)
    touch(o)


def shift(o, start, d):
    remap(o, {k: k + d for k in keys(o) if k >= start})


def drop(o, frames):
    from . import drawings
    for lay in o.data.layers:
        have = {f.frame_number for f in lay.frames}
        for f in frames:
            if f in have:
                lay.frames.remove(f)
    drawings.follow(o, {}, frames)
    touch(o)


def touch(o):
    o.data.update_tag()
    o.update_tag()


def copy_key(o, a, b):
    """Copie le dessin de l'image clé a en b"""
    for lay in o.data.layers:
        have = {f.frame_number for f in lay.frames}
        if a in have:
            if b in have:
                lay.frames.remove(b)
            lay.frames.copy(a, b)
    touch(o)


def blank(o, f):
    for lay in o.data.layers:
        if f in {q.frame_number for q in lay.frames}:
            lay.frames.remove(f)
        lay.frames.new(f)
    touch(o)


def cut_in(o, f):
    """Coupe l'image tenue en f : le dessin y devient une image clé. Vrai si c'était à faire"""
    ks = keys(o)
    if ks.get(f) == "TWEEN":                            # un intermédiaire devient un dessin clé
        from . import tween
        tween.promote(o, f)
        return True
    if f in ks:
        return False
    k = holder(ks, f)
    blank(o, f) if k is None else copy_key(o, k, f)
    for lay in o.data.layers:
        for q in lay.frames:
            if q.frame_number == f:
                q.keyframe_type = "KEYFRAME"
    return True


# ---------------------------------------------------------------- presse-papiers, d'un calque à l'autre
def pack(dr):
    if dr is None:
        return None
    out = {"sizes": [len(s.points) for s in dr.strokes], "attrs": []}
    for a in dr.attributes:
        if a.data_type in FIELD and len(a.data):
            name, n, kind = FIELD[a.data_type]
            v = np.empty(len(a.data) * n, kind)
            a.data.foreach_get(name, v)
            out["attrs"].append((a.name, a.data_type, a.domain, v))
    return out


def unpack(dr, src):
    if not src or not src["sizes"]:
        return
    dr.add_strokes(src["sizes"])
    for name, kind, domain, v in src["attrs"]:
        if name == "curve_type":
            for t, word in enumerate(("CATMULL_ROM", "POLY", "BEZIER", "NURBS")):
                i = [int(q) for q in np.flatnonzero(v == t)]
                if i:
                    dr.set_types(type=word, indices=i)
            continue
        a = dr.attributes.get(name) or dr.attributes.new(name, kind, domain)
        if len(a.data) * FIELD[kind][1] == len(v):
            a.data.foreach_set(FIELD[kind][0], v)
    dr.tag_positions_changed()


# ---------------------------------------------------------------- calques et mode
def drawings(context):
    return [o for o in T().layers(context) if drawn(o)]


def targets(context):
    """Les calques de dessin choisis et non verrouillés"""
    return [o for o in drawings(context) if (o.select_get() or o == context.object) and not o.hide_select]


def pick(context, o, extend=False):
    """Choisit un calque sans quitter le pinceau en cours"""
    old, mode = context.object, context.mode
    if old == o and o.select_get():
        return
    if mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    if not extend:
        for q in context.view_layer.objects.selected:
            q.select_set(False)
    o.select_set(True)
    context.view_layer.objects.active = o
    if mode == "PAINT_GREASE_PENCIL" and drawn(o):
        bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL")


def view(context):
    for a in context.screen.areas:
        if a.type == "VIEW_3D":
            return a, next(r for r in a.regions if r.type == "WINDOW")
    return None, None


def sync():
    """Pelure d'oignon et affichage : seul le calque qu'on dessine est montré en traits bruts, les autres comme au rendu"""
    c = bpy.context
    w = c.window or c.window_manager.windows[0]
    s = w.scene
    if not in_comp(s):
        return
    act, play = w.view_layer.objects.active, w.screen.is_animation_playing
    from .tools import current
    for o in s.objects:
        if not drawn(o) or not o.modifiers.get(paint.MOD):
            continue
        raw = o == act and not (o.mode != "OBJECT" and current(c) == "BUCKET") and (s.ak_2d and not play and (s.ak_onion or o.mode != "OBJECT"))
        if s.ak_2d or o.mode == "OBJECT":
            paint.bake_view(o, not raw)
        if not (o.modifiers[paint.MOD].node_group or o).name.startswith(paint.fx_geo.NAME.format(paint.GROUP)):
            paint.fresh(o)
        d = o.data
        want = {"onion_mode": "RELATIVE" if s.ak_onion_by == "DRAWING" else "ABSOLUTE", "ghost_before_range": s.ak_onion_in, "ghost_after_range": s.ak_onion_out,
                "onion_factor": s.ak_onion_opacity, "use_ghost_custom_colors": True, "use_onion_fade": True}
        for k, v in want.items():
            if getattr(d, k) != v and not (isinstance(v, float) and abs(getattr(d, k) - v) < 1e-5):
                setattr(d, k, v)
        if d.before_color[1] > .1 or d.after_color[0] > .1:
            d.before_color, d.after_color = (1, .07, .07), (.07, .27, 1)
        for lay in d.layers:
            if lay.use_onion_skinning != s.ak_onion:
                lay.use_onion_skinning = s.ak_onion
    for a in w.screen.areas:
        if a.type == "VIEW_3D":
            v = a.spaces.active.overlay
            if v.use_gpencil_onion_skin != (s.ak_2d and s.ak_onion):
                v.use_gpencil_onion_skin = s.ak_2d and s.ak_onion


_seen = None


def _watch(*_a):
    """Changer de calque ou de mode, ou lancer la lecture, change ce qui est montré en traits bruts"""
    global _seen
    from . import tools
    c = bpy.context
    try:
        w = c.window or c.window_manager.windows[0]
        o = w.view_layer.objects.active
        now = w.scene.name, w.scene.ak_2d, o.name if o else "", o.mode if o else "", w.screen.is_animation_playing, bool(o) and o.mode == "PAINT_GREASE_PENCIL" and tools.current(c) == "BUCKET"
    except (AttributeError, IndexError):
        return
    if now != _seen:
        _seen = now
        bpy.app.timers.register(sync, first_interval=0)


@bpy.app.handlers.persistent
def _hook(*a):
    _watch()


def zoom_cells(context, px):
    """Règle le zoom de la timeline : px pixels d'interface par image, 0 pour voir toute la compo"""
    t, s = T(), context.scene
    for a in context.screen.areas:
        if a.type != "DOPESHEET_EDITOR":
            continue
        r = next(q for q in a.regions if q.type == "WINDOW")
        with context.temp_override(area=a, region=r):
            span = lambda: (r.view2d.region_to_view(0, 0)[0], r.view2d.region_to_view(r.width, 0)[0])
            pad = t.px(28)
            want = r.width / t.px(px) if px else (s.frame_end + 1 - s.frame_start) * r.width / max(1, r.width - 2 * pad)
            for _ in range(8):                          # Blender n'applique qu'une partie du zoom demandé : on recommence jusqu'à y être
                x0, x1 = span()
                if abs(x1 - x0 - want) < want * .01:
                    break
                bpy.ops.view2d.zoom("EXEC_REGION_WIN", deltax=(x1 - x0 - want) / 2)
            left = s.frame_start - pad * want / r.width if not px or (s.frame_current - s.frame_start) < want * .8 else s.frame_current - want / 2
            x0, x1 = span()
            bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=round((left - x0) * r.width / (x1 - x0)))
        a.tag_redraw()


class AK_OT_mode2d(bpy.types.Operator):
    "Passer de la timeline de Motion à celle d'Animation 2D. Ce sont les mêmes calques, vus autrement"
    bl_idname = "nemo_kit.mode2d"
    bl_label = "Animation 2D"
    on: BoolProperty(default=True)

    def execute(self, context):
        s, ts = context.scene, context.scene.tool_settings
        if not in_comp(s):
            w = units.space()
            if w:
                context.window.workspace = w
            c = next((q for q in bpy.data.scenes if in_comp(q)), None)
            if c is None:
                return {"CANCELLED"}
            context.window.scene = s = c
            ts = s.tool_settings
        if s.ak_2d == self.on:
            return {"FINISHED"}
        from .tools import leave
        from . import cells
        leave(self, context)
        cells.span = None
        if self.on:
            s["ak_avant_2d"] = [ts.use_keyframe_insert_auto, s.ak_frames]
            ts.use_keyframe_insert_auto = s.ak_frames = True
            ts.use_gpencil_draw_additive = False        # dessiner sur une image tenue y crée un dessin neuf
        else:
            ts.use_keyframe_insert_auto, s.ak_frames = (bool(q) for q in s.get("ak_avant_2d", (False, False)))
        s.ak_2d = self.on
        zoom_cells(context, 20 if self.on else 0)
        bpy.ops.nemo_kit.tool(tool="SELECT") if context.area and context.area.type == "VIEW_3D" else None
        sync()
        for a in context.screen.areas:
            a.tag_redraw()
        return {"FINISHED"}


class AK_OT_frames(bpy.types.Operator):
    "Images du calque de dessin"
    bl_idname = "nemo_kit.frames"
    bl_label = "Images"
    bl_options = {"REGISTER", "UNDO"}
    do: StringProperty()
    n: IntProperty(default=0, options={"SKIP_SAVE"})
    TIPS = {"INSERT": "Insérer une image : le dessin est tenu plus longtemps, la suite recule (F5)", "KEY": "Image clé : reprend le dessin affiché pour le modifier (F6)",
            "BLANK": "Image clé vide : un nouveau dessin (F7)", "REMOVE": "Supprimer l'image : la suite avance (Maj+F5)", "CLEAR": "Effacer l'image clé : le dessin d'avant est tenu (Maj+F6)",
            "DUP": "Dupliquer le dessin à la suite (D)", "TWEEN": "Calculer les dessins intermédiaires jusqu'à l'image clé suivante ; ils se refont tout seuls quand on retouche un dessin (T)", "LAYER": "Nouveau calque de dessin",
            "ONION": "Pelure d'oignon : voir les dessins d'avant et d'après (O)", "PREV": "Dessin précédent (J)", "NEXT": "Dessin suivant (K)", "PLAY": "Lire ou arrêter (Entrée)"}

    @classmethod
    def description(cls, context, p):
        return cls.TIPS.get(p.do, cls.__doc__)

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.scene.ak_2d

    def invoke(self, context, event):
        if self.do in ("ERASE", "COPY", "CUT", "PASTE") and event.value == "PRESS" and event.type != "LEFTMOUSE" and context.area and context.area.type in {"NLA_EDITOR", "GRAPH_EDITOR"}:
            return {"PASS_THROUGH"}                     # la souris est sur le volet Effets ou sur un graphe : la touche est pour eux
        return self.execute(context)

    def execute(self, context):
        s, do = context.scene, self.do
        if do == "LAYER":
            from .tools import focus
            focus(context, paint.new_layer(context, "Dessin"))
            sync()
            return bpy.ops.nemo_kit.tool(tool="BRUSH") if context.area.type == "VIEW_3D" else self.brush(context)
        if do == "ONION":
            s.ak_onion = not s.ak_onion
            return {"FINISHED"}
        if do == "PLAY":
            return bpy.ops.screen.animation_play()
        if do in ("BACK", "FORWARD"):
            s.frame_set(max(s.frame_start, s.frame_current + (1 if do == "FORWARD" else -1)))
            return {"FINISHED"}
        if do in ("ERASE", "COPY", "PASTE"):            # la souris sur une courbe d'intervalle : ces touches sont pour elle
            from . import ease_strip
            if ease_strip.key(context, do):
                return {"CANCELLED" if do == "COPY" else "FINISHED"}
        if do == "PASTE":                               # un SVG copié ailleurs devient des traits
            from . import svg2d
            try:
                said = svg2d.paste(context, context.window_manager.clipboard, True)
            except (ValueError, RuntimeError, OSError) as e:
                self.report({"WARNING"}, str(e))
                return {"CANCELLED"}
            if said:
                self.report({"INFO"}, said)
                sync()
                return {"FINISHED"}
        os = targets(context)
        if not os:
            if do in ("PREV", "NEXT", "COPY", "CUT", "PASTE", "DUP", "TWEEN"):
                return {"PASS_THROUGH"}
            self.report({"INFO"}, "Choisir un calque de dessin, ou en créer un avec « Nouveau dessin »")
            return {"CANCELLED"}
        from . import cells
        if do == "ERASE":                               # Suppr : les cases choisies ; sans elles, la touche garde son rôle
            if cells.span is None:
                return {"PASS_THROUGH"}
            do = "CLEAR"
        a, b = cells.range_of(context)
        done = getattr(self, do.lower())(context, os, a, b)
        s.frame_set(s.frame_current)
        for q in context.screen.areas:
            q.tag_redraw()
        return done or {"FINISHED"}

    def brush(self, context):
        a, r = view(context)
        with context.temp_override(area=a, region=r):
            return bpy.ops.nemo_kit.tool(tool="BRUSH")

    # -------------------------------------------------- une fonction par commande
    def insert(self, context, os, a, b):
        for o in os:
            shift(o, a + 1, b - a + 1)
            if o.ak_duree:
                T().set_span(o, o.ak_entree, o.ak_sortie + b - a + 1)
        if a == b:
            context.scene.frame_set(a + 1)

    def remove(self, context, os, a, b):
        n = b - a + 1
        for o in os:
            ks = keys(o)
            inside, nxt = [k for k in ks if a <= k <= b], after(ks, b)
            keep = inside.pop() if inside and nxt != b + 1 else None      # encore tenu au-delà : le dessin reste, plus court
            drop(o, inside)
            move = {k: k - n for k in ks if k > b}
            if keep is not None:
                move[keep] = a
            remap(o, move)

    def key(self, context, os, a, b):
        if not sum([cut_in(o, a) for o in os]):
            self.report({"INFO"}, "Il y a déjà une image clé ici")

    def blank(self, context, os, a, b):
        for o in os:
            blank(o, a)

    def clear(self, context, os, a, b):
        n = 0
        for o in os:
            ks = [k for k in keys(o) if a <= k <= b]
            n += len(ks)
            drop(o, ks)
        if not n:
            self.report({"INFO"}, "Pas d'image clé ici : se placer sur un carré plein ou vide")

    def dup(self, context, os, a, b):
        to = None
        for o in os:
            ks = keys(o)
            k = holder(ks, a)
            if k is None:
                continue
            if ks[k] == "TWEEN":
                cut_in(o, k)
            e = after(ks, k)
            if e is None:
                e = max(a, k) + 1
            else:
                shift(o, e, e - k)
            copy_key(o, k, e)
            to = e
        if to is not None:
            context.scene.frame_set(to)
            cells_reset()

    def convert(self, context, os, a, b):
        for o in os:
            for f in range(a, b + 1):
                cut_in(o, f)

    def step(self, context, os, a, b):
        """Tient chaque dessin n images : tout le calque, ou les images choisies"""
        for o in os:
            ks = list(keys(o))
            mine = [k for k in ks if a <= k <= b] if a != b else ks
            if not mine:
                continue
            move = {k: mine[0] + i * self.n for i, k in enumerate(mine)}
            nxt = after(ks, mine[-1])
            if nxt is not None:
                d = mine[0] + len(mine) * self.n - nxt
                move.update({k: k + d for k in ks if k >= nxt})
            remap(o, move)

    def reverse(self, context, os, a, b):
        for o in os:
            ks = list(keys(o))
            mine = [k for k in ks if a <= k <= b] if a != b else ks
            if len(mine) < 2:
                self.report({"INFO"}, "Choisir au moins deux dessins à inverser")
                continue
            end = after(ks, mine[-1])
            if end is None:
                end = mine[-1] + mine[-1] - mine[-2]
            hold = {k: e - k for k, e in zip(mine, mine[1:] + [end])}
            pos, move = mine[0], {}
            for k in reversed(mine):
                move[k] = pos
                pos += hold[k]
            remap(o, move)

    def repeat(self, context, os, a, b):
        """Répète les images choisies à la suite, en poussant le reste"""
        if a == b:
            self.report({"INFO"}, "Choisir d'abord les images à répéter en glissant sur les cases")
            return
        n = b - a + 1
        for o in os:
            cut_in(o, a)
            if after(keys(o), b) is not None:
                cut_in(o, b + 1)
            ks = keys(o)
            shift(o, b + 1, n * self.n)
            for i in range(1, self.n + 1):
                for k in ks:
                    if a <= k <= b:
                        copy_key(o, k, k + n * i)

    def copy(self, context, os, a, b):
        global clip_len
        clip.clear()
        from .svg2d import copied
        copied(context)
        clip_len = b - a + 1
        o = context.object if context.object in os else os[0]
        ks = keys(o)
        for k in ([holder(ks, a)] if holder(ks, a) not in (None, a) else []) + [k for k in ks if a <= k <= b]:
            clip.append((max(0, k - a), [pack(next((f.drawing for f in lay.frames if f.frame_number == k), None)) for lay in o.data.layers]))
        self.report({"INFO"}, f"{len(clip)} dessin{'s' * (len(clip) > 1)} copié{'s' * (len(clip) > 1)}")

    def cut(self, context, os, a, b):
        self.copy(context, os, a, b)
        for o in os:
            drop(o, [k for k in keys(o) if a <= k <= b])

    def paste(self, context, os, a, b):
        if not clip:
            return {"PASS_THROUGH"}
        o = context.object if context.object in os else os[0]
        drop(o, [k for k in keys(o) if a <= k < a + clip_len])
        for d, parts in clip:
            for lay, src in zip(o.data.layers, parts):
                if src is not None:
                    unpack(lay.frames.new(a + d).drawing, src)
        touch(o)

    def prev(self, context, os, a, b):
        self.hop(context, os, -1)

    def next(self, context, os, a, b):
        self.hop(context, os, 1)

    def hop(self, context, os, way):
        s = context.scene
        ks = {k for o in os for k in keys(o)}
        f = after(ks, s.frame_current) if way > 0 else max((k for k in ks if k < s.frame_current), default=None)
        if f is not None:
            s.frame_set(f)
            cells_reset()

    def tween(self, context, os, a, b):
        from . import tween
        done, near = [], 0
        for o in os:
            ks = keys(o)
            real = [k for k, v in ks.items() if v != "TWEEN"]
            k, e = holder(real, a), after(real, a)
            if k is None or e is None or "EMPTY" in (ks[k], ks[e]):
                continue
            if e - k < 2 and b <= a:
                near += 1
                continue
            some = [(k, e)] if b <= a else [(x, y) for x, y in zip(real, real[1:]) if x <= b and y > a and y - x > 1 and "EMPTY" not in (ks[x], ks[y])]
            for x, y in some:                           # plusieurs d'un coup : ils s'enchaînent, sauf ceux déjà réglés
                q = tween.read(o, x)
                if not q["step"] and len(some) > 1:
                    q.update(curve=tween.FLOW, pts=None)
                tween.write(o, x, {**q, "step": self.n or max(1, q["step"]), "live": True, "sig": 0})
            done += [tween.compute(o, x, y, tween.read(o, x)) for x, y in some]
        if not done:
            self.report({"INFO"}, "Les deux dessins se suivent : insérer des images avec F5 d'abord" if near else "Se placer entre deux dessins pour calculer les intermédiaires")
            return {"CANCELLED"}
        context.scene.frame_set(context.scene.frame_current)
        alone = sum(q[1] for q in done)
        if alone:
            self.report({"INFO"}, f"{alone} trait{'s' * (alone > 1)} sans pendant : tracé{'s' * (alone > 1)} au fil du mouvement. Bouton Intervalles › Paires de traits pour choisir")

    def untween(self, context, os, a, b):
        from . import tween
        for o in os:
            ks = keys(o)
            real = [k for k, v in ks.items() if v != "TWEEN"]
            k, e = holder(real, a), after(real, a)
            if k is not None:
                tween.write(o, k, {**tween.read(o, k), "step": 0, "sig": 0})
            drop(o, [q for q, v in ks.items() if v == "TWEEN" and (k is None or q > k) and (e is None or q < e)])


def cells_reset():
    from . import cells
    cells.span = None


class AK_OT_flip(bpy.types.Operator):
    "Garder F enfoncé pour revoir le dessin précédent, relâcher pour revenir : la feuille qu'on soulève"
    bl_idname = "nemo_kit.flip"
    bl_label = "Comparer au dessin précédent"
    poll = AK_OT_frames.poll

    def invoke(self, context, event):
        o, s = context.object, context.scene
        if not drawn(o):
            return {"PASS_THROUGH"}
        ks = keys(o)
        self.at, self.key = s.frame_current, event.type
        k = holder(ks, self.at)
        p = max((q for q in ks if k is not None and q < k), default=None)
        if p is None:
            return {"CANCELLED"}
        self.onion, s.ak_onion = s.ak_onion, False
        s.frame_set(p)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == self.key and event.value == "RELEASE" or event.type in {"ESC", "WINDOW_DEACTIVATE"}:
            context.scene.frame_set(self.at)
            context.scene.ak_onion = self.onion
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


def _changed(self, context):
    sync()
    for a in context.screen.areas:
        a.tag_redraw()


@bpy.app.handlers.persistent
def _play(*a):
    bpy.app.timers.register(sync, first_interval=.02)      # l'état de lecture change juste après cet appel


PLAY = ("animation_playback_pre", "animation_playback_post")
HOOKS = ("depsgraph_update_post", "undo_post", "redo_post", "load_post")
PROPS = ("ak_2d", "ak_onion", "ak_onion_in", "ak_onion_out", "ak_onion_opacity", "ak_onion_by")
classes = (AK_OT_mode2d, AK_OT_frames, AK_OT_flip)


def register():
    Sc = bpy.types.Scene
    Sc.ak_2d = BoolProperty()
    Sc.ak_onion = BoolProperty(name="Pelure d'oignon", default=True, update=_changed)
    Sc.ak_onion_in = IntProperty(name="Avant", description="Combien d'images voir avant, en rouge", min=0, max=120, default=2, update=_changed)
    Sc.ak_onion_out = IntProperty(name="Après", description="Combien d'images voir après, en bleu", min=0, max=120, default=2, update=_changed)
    Sc.ak_onion_opacity = FloatProperty(name="Opacité", min=0, max=1, default=.5, subtype="FACTOR", update=_changed)
    Sc.ak_onion_by = EnumProperty(name="Compter en", items=[("FRAME", "Images", "Les dessins à moins de n images"), ("DRAWING", "Dessins", "Les n dessins d'avant et d'après, quelle que soit leur durée")], default="DRAWING", update=_changed)
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        for h in HOOKS:
            getattr(bpy.app.handlers, h).append(_hook)
        for h in PLAY:
            getattr(bpy.app.handlers, h).append(_play)


def unregister():
    for h in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if _hook in q:
            q.remove(_hook)
    for h in PLAY:
        q = getattr(bpy.app.handlers, h)
        if _play in q:
            q.remove(_play)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in PROPS:
        delattr(bpy.types.Scene, n)
