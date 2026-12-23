"""« Dessins » : dans l'onglet Motion, les dessins d'un calque 2D sont une propriété à clés, une clé par dessin.
La timeline les reçoit comme une courbe ordinaire : tout ce qui sait choisir, glisser, étirer, coller ou effacer des clés marche donc aussi sur elles,
mélangées aux autres. Rien n'est écrit dans le calque avant la fin du geste : c'est « update » qui déplace ou retire vraiment les dessins."""
import bpy
import numpy as np
from bpy.props import EnumProperty, IntProperty, StringProperty
from mathutils import Vector
from . import anim2d, fx, tween
from .keylabels import COLORS, REST, STEP, rank
from .style import ACCENT, DIM, KEY, rgb
from .units import T, gesture

PATH, INK = "ak_dessins", "ak_couleurs"                # la propriété ; la couleur des clés, rangée avec les dessins
_book, clip = {}, []                                   # courbes déjà lues ; copie : [(calque, décalage, dessins des sous-calques, intermédiaire, couleur)]
_skip = [""]                                           # "ALL" : ne plus montrer les dessins aux autres commandes ; "HIDDEN" : seulement ceux dont la ligne est ouverte
_kept = [0]


class Spot:
    """Un point (image, valeur)"""
    __slots__ = ("x", "y")

    def __init__(self, x, y):
        self.x, self.y = x, y

    def __iter__(self):
        return iter((self.x, self.y))

    def __getitem__(self, i):
        return (self.x, self.y)[i]

    def __len__(self):
        return 2

    def copy(self):
        return Vector((self.x, self.y))


class Dessin:
    """Un dessin, présenté comme une image clé maintenue"""
    interpolation, easing, type = "CONSTANT", "AUTO", "KEYFRAME"
    handle_left_type = handle_right_type = "FREE"
    select_left_handle = select_right_handle = False
    amplitude = period = 0.0

    def __init__(self, fc, home, sel, y):
        for n, v in (("fc", fc), ("home", home), ("sel", sel), ("co", Spot(home, y)), ("handle_left", Spot(home, y)), ("handle_right", Spot(home, y))):
            object.__setattr__(self, n, v)

    def __setattr__(self, n, v):
        if n in ("co", "handle_left", "handle_right"):
            getattr(self, n).x = v[0]
        elif n == "select_control_point":
            if bool(v) != self.sel:
                object.__setattr__(self, "sel", bool(v))
                flag(self.fc.data, {self.home: bool(v)})
        elif n == "back":
            ink(self.fc.data, {self.home: rank(v)})
        # le reste (type de courbe, poignées) n'a pas de sens pour un dessin, qui se tient jusqu'au suivant

    @property
    def select_control_point(self):
        return self.sel and self.fc.seen

    @property
    def back(self):
        return REST + inks(self.fc.data).get(self.home, 0) * STEP

    def as_pointer(self):
        return id(self)


class Keys(list):
    """Les dessins d'un calque, avec les commandes d'une liste d'images clés"""
    def __init__(self, fc, it=()):
        super().__init__(it)
        self.fc = fc

    def remove(self, k, fast=False):
        super().remove(k)
        self.fc.gone.append(k)

    def sort(self):
        super().sort(key=lambda k: k.co.x)

    def insert(self, f, _v=0.0, **_kw):
        """Le dessin tenu à l'image f y devient une clé"""
        f, fc = round(f), self.fc
        anim2d.cut_in(fc.owner, f)
        fc.read()
        return next(k for k in self if k.home == f)


class Curve:
    data_path, array_index, group, driver = PATH, 0, None, None
    lock = hide = False
    select, modifiers, extrapolation = True, (), "CONSTANT"

    def __init__(self, o):
        self.name, self.seen, self.gone = o.name, False, []
        self.keyframe_points = Keys(self)
        self.read()

    @property
    def owner(self):
        return bpy.data.objects.get(self.name)

    @property
    def data(self):
        return self.owner.data

    id_data = owner

    def as_pointer(self):
        return self.data.as_pointer()

    def evaluate(self, f):
        return float(sum(k.co.x <= f for k in self.keyframe_points))

    def read(self):
        """Relit les dessins du calque ; les clés déjà connues restent les mêmes objets, un geste en cours les tient"""
        old = {k.home: k for k in [*self.keyframe_points, *self.gone]}
        self.where, sel = state(self.data)
        L = []
        for i, f in enumerate(self.where):
            k = old.get(f) or Dessin(self, f, False, i + 1.0)
            object.__setattr__(k, "sel", f in sel)
            for s in (k.co, k.handle_left, k.handle_right):
                s.x, s.y = f, i + 1.0
            L.append(k)
        self.keyframe_points[:] = L
        self.gone.clear()

    @property
    def dirty(self):
        return bool(self.gone) or any(k.co.x != k.home for k in self.keyframe_points)

    def update(self):
        """Fin du geste : déplace et retire les vrais dessins. Deux dessins à la même image : le choisi reste, et un vrai dessin passe avant un intermédiaire"""
        o = self.owner
        if o is None or not self.dirty:
            return
        ks, drop, at = anim2d.keys(o), {k.home for k in self.gone}, {}
        for k in sorted(self.keyframe_points, key=lambda k: (ks.get(k.home) == "TWEEN", not k.sel, k.home)):
            x = round(k.co.x)
            if x in at:
                drop.add(k.home)
            else:
                at[x] = k
        if not at and drop:                             # comme dans After, retirer toutes les clés garde ce qui est à l'écran
            keep = anim2d.holder(ks, bpy.context.scene.frame_current)
            keep = min(ks) if keep is None else keep
            drop.discard(keep)
            _kept[0] += 1
        move, sel = {k.home: x for x, k in at.items()}, {x: True for x, k in at.items() if k.sel}
        if drop:
            anim2d.drop(o, drop)
        if any(a != b for a, b in move.items()):
            anim2d.remap(o, move)
            slider(o, move)
        flag(o.data, {**dict.fromkeys(state(o.data)[0], False), **sel})
        self.read()

    def flat(self, a=-anim2d.FAR, b=anim2d.FAR):
        """Fige les intermédiaires : un intervalle automatique ne sait pas se jouer à l'envers"""
        o = self.owner
        for k, e, mid in tween.spans(o)[0]:
            if k <= b and (e is None or e >= a) and tween.read(o, k)["step"]:
                loose(o, k, mid)

    def reverse(self, a, b):
        """Joue les dessins à l'envers entre les images a et b, chacun tenu aussi longtemps qu'avant"""
        o, L = self.owner, [k.home for k in self.keyframe_points]
        self.flat()
        ends = [n - 1 for n in L[1:]] + [max(b, L[-1])]
        for k, e in zip(self.keyframe_points, ends):
            k.co.x = a + b - e
        self.update()
        if a < L[0] <= b:                               # rien avant le premier dessin : rien après, une fois retourné
            anim2d.blank(o, a + b - L[0] + 1)
            self.read()


# ---------------------------------------------------------------- lecture et écriture dans le calque
def mine(fc):
    return isinstance(fc, Curve)


def has(o):
    return anim2d.drawn(o) and any(len(lay.frames) for lay in o.data.layers)


def state(d):
    """Images des dessins, et celles qui sont choisies"""
    F, S = set(), set()
    for lay in d.layers:
        n = len(lay.frames)
        f, s = np.empty(n, np.int32), np.empty(n, bool)
        lay.frames.foreach_get("frame_number", f)
        lay.frames.foreach_get("select", s)
        F.update(f.tolist())
        S.update(f[s].tolist())
    return sorted(F), S


def flag(d, want):
    """Choisit ou lâche des dessins {image: choisi}"""
    for lay in d.layers:
        for q in lay.frames if len(want) > 4 else filter(None, map(lay.get_frame_at, want)):
            if q.select != want.get(q.frame_number, q.select):
                q.select = want[q.frame_number]


def loose(o, k, frames):
    """L'intervalle qui part de k n'est plus automatique : ses intermédiaires deviennent des dessins comme les autres"""
    for dr in tween.at(o, k):
        tween.put(dr, tween.AUTO, 0)
    for lay in o.data.layers:
        for q in lay.frames:
            if q.frame_number in frames:
                q.keyframe_type = "KEYFRAME"
                tween.put(q.drawing, tween.OWN, 0)


def inks(d):
    return {int(f): n for f, n in d[INK].items()} if INK in d else {}


def ink(d, new):
    """Range des couleurs {image: numéro} ; 0 l'enlève"""
    C = {f: n for f, n in {**inks(d), **new}.items() if n}
    if C:
        d[INK] = {str(f): n for f, n in C.items()}
    elif INK in d:
        del d[INK]


def follow(o, move, gone=()):
    """La couleur suit le dessin, d'où que vienne le déplacement (appelé par anim2d)"""
    C = inks(o.data)
    if C:
        there = set(move.values())
        ink(o.data, {**{f: 0 for f in C if f in move or f in there or f in gone}, **{move[f]: n for f, n in C.items() if f in move and f not in gone}})


def slider(o, move):
    """Dessin au curseur : son premier et son dernier dessin restent les mêmes dessins"""
    d = {b - a for a, b in move.items()}
    for q in bpy.data.objects:
        if q.data == o.data:
            for i, kind, _on in fx.stack(q):
                for n in (fx.prop(i, "a"), fx.prop(i, "b")) if kind == "turn" else ():
                    if n in q:
                        q[n] = float(q[n] + min(d) if len(d) == 1 else move.get(round(q[n]), q[n]))
            q.update_tag()


# ---------------------------------------------------------------- ce que voit la timeline
def shown(o):
    return not bpy.context.scene.ak_2d and PATH in T().shown(o)


def curve(o):
    d = o.data
    c = _book.get(d.name)
    if c is None or c.owner is None or c.data != d:
        c = _book[d.name] = Curve(o)
    else:
        F, S = state(d)
        if F != c.where:                                # changés ailleurs : autre onglet, annulation, autre fichier
            c = _book[d.name] = Curve(o)
        elif S != {k.home for k in [*c.keyframe_points, *c.gone] if k.sel}:
            for k in [*c.keyframe_points, *c.gone]:
                object.__setattr__(k, "sel", k.home in S)
    c.name, c.seen = o.name, shown(o)
    return c


def curves(objs):
    if _skip[0] == "ALL":
        return
    met = set()
    for o in objs:
        if has(o) and o.data not in met and (not _skip[0] or shown(o)):
            met.add(o.data)
            yield curve(o)


class without:
    """Le temps d'une commande, elle ne voit pas les dessins"""
    def __init__(self, what="ALL"):
        self.what = what

    def __enter__(self):
        self.old, _skip[0] = _skip[0], self.what

    def __exit__(self, *_a):
        _skip[0] = self.old


def count(o):
    """(rang du dessin affiché, nombre de dessins), sans les intermédiaires"""
    ks = anim2d.keys(o)
    real = [k for k, v in ks.items() if v != "TWEEN"]
    return sum(k <= bpy.context.scene.frame_current for k in real), len(real)


def words(o):
    a, n = count(o)
    return f"{a or '–'} / {n}"


def draw(p, o, X, y0, y1, w, end, u):
    """La ligne : une bande par dessin tenu, un carré plein par dessin, un carré creux pour un dessin vide, un point pour un intermédiaire"""
    c = curve(o)
    if c.dirty and not gesture():                       # geste abandonné en route
        c.read()
    ks, col, cy, C = anim2d.keys(o), T().tint_of(o), (y0 + y1) / 2, inks(o.data)
    L = sorted(c.keyframe_points, key=lambda k: k.co.x)
    x = [X(k.co.x) for k in L]
    stop = [*x[1:], max(X(end + 1), x[-1] if x else 0)]
    for k, a, b in zip(L, x, stop):
        if b > 0 and a < w and ks.get(k.home) != "EMPTY":
            p.rect(max(0, a), y0 + u(6), min(w, b - 1), y1 - u(6), col + (.12 if ks.get(k.home) == "TWEEN" else .24,), u(2))
    now = {k.home: k.co.x for k in L}
    for k, e, mid in tween.spans(o)[0]:                 # intervalle automatique : un trait relie ses deux dessins
        if mid and e is not None and k in now and e in now and tween.read(o, k)["live"]:
            p.rect(max(0, X(now[k])), cy - u(.75), min(w, X(now[e])), cy + u(.75), col + (.8,))
    big = [q for q, k in zip(x, L) if ks.get(k.home) != "TWEEN"]
    r = max(u(2.5), min([u(4.5), *((b - a) * .45 for a, b in zip(big, big[1:]))]))      # serrés : plus petits, jamais l'un sur l'autre
    for k, a in zip(L, x):
        if not -u(12) < a < w + u(12):
            continue
        kind, on, tag = ks.get(k.home), k.select_control_point, C.get(k.home, 0)
        hue = rgb(COLORS[tag - 1][1]) if tag else rgb("FFFFFF") if on else rgb(KEY)
        if on:
            p.dot(a, cy, r * 2, rgb(ACCENT, .35))
        if kind == "TWEEN":
            p.dot(a, cy, max(u(1.5), r * .5), hue if on or tag else col + (.95,))
        elif kind == "EMPTY":
            p.box(a, cy, r, r, (0, 0, 0, 0), u(1.5), hue if on or tag else rgb(DIM), u(1.3))
        else:
            if on and tag:                              # un liseré blanc autour de sa couleur
                p.box(a, cy, r + u(1.5), r + u(1.5), rgb("FFFFFF"), u(1.5))
            p.box(a, cy, r, r, hue, u(1))


# ---------------------------------------------------------------- gestes et commandes
def click(self, context, event, o, mx, u):
    """Clic sur la ligne, dans la liste : flèches, losange, nom"""
    from . import tl_places
    t, sc = T(), context.scene
    f, F = sc.frame_current, state(o.data)[0]
    near = lambda x: abs(mx - u(x)) <= u(7)
    if near(tl_places.K_PREV) or near(tl_places.K_NEXT):
        g = anim2d.after(F, f) if near(tl_places.K_NEXT) else max((q for q in F if q < f), default=None)
        if g is not None:
            sc.frame_set(g)
    elif near(tl_places.K_KEY):
        run(self, context, o, "TOGGLE")
    elif mx >= u(tl_places.WATCH - 8):                       # l'icône, le nom ou le compte : tous les dessins
        if not event.shift:
            t.drop_keys(context)
        t.pick(context, [o], extend=event.shift)
        for k in curve(o).keyframe_points:
            k.select_control_point = True
    return True


def run(self, context, o, do):
    """Vrai si le calque a changé"""
    f, ks = context.scene.frame_current, anim2d.keys(o)
    if do == "TOGGLE":
        do = "DROP" if ks.get(f, "TWEEN") != "TWEEN" else "ADD"
    if do == "DROP" and len(ks) < 2:
        self.report({"INFO"}, "C'est le seul dessin du calque : il reste")
        return False
    if do == "ADD":
        if not anim2d.cut_in(o, f):
            self.report({"INFO"}, "Il y a déjà un dessin ici")
            return False
    elif do == "BLANK":
        anim2d.blank(o, f)
    elif do == "DROP":
        k = anim2d.holder(ks, f)
        if k is None:
            return False
        anim2d.drop(o, [k])
    elif do == "FIRM":
        L = {k.home for k in curve(o).keyframe_points if k.select_control_point and ks.get(k.home) == "TWEEN"} or {k for k in ks if ks[k] == "TWEEN"}
        for k, _e, mid in tween.spans(o)[0]:
            if mid and L.issuperset(mid):
                loose(o, k, mid)
            else:
                for m in L.intersection(mid):
                    tween.promote(o, m)
        if not L:
            self.report({"INFO"}, "Pas d'intermédiaire automatique sur ce calque")
            return False
    context.scene.frame_set(f)
    return True


DO = [("ADD", "Dessin ici", "Le dessin affiché devient une image clé ici, à modifier sans toucher au précédent"), ("BLANK", "Dessin vide ici", "Une image clé vide : plus rien ne s'affiche à partir d'ici"),
      ("DROP", "Retirer le dessin affiché", "Le dessin d'avant est tenu à sa place"), ("KEYS", "Choisir tous les dessins", ""), ("FIRM", "Changer les intermédiaires en dessins", "Ceux qui sont choisis, sinon tous ceux du calque"),
      ("OPEN", "Ouvrir dans Animation 2D", "La même timeline, en cases, pour dessiner image par image"), ("TOGGLE", "Ajouter ou retirer un dessin", "")]


class AK_OT_drawings(bpy.types.Operator):
    "Dessins du calque"
    bl_idname = "nemo_kit.drawings"
    bl_label = "Dessins du calque"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=DO)
    name: StringProperty(options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def description(cls, context, p):
        q = p.bl_rna.properties["do"].enum_items[p.do]
        return q.description or q.name

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.mode == "OBJECT"

    def execute(self, context):
        o = context.scene.objects.get(self.name) or context.object
        if not has(o) or o.hide_select:
            return {"CANCELLED"}
        t = T()
        if self.do == "KEYS":
            t.drop_keys(context)
            t.pick(context, [o])
            for k in curve(o).keyframe_points:
                k.select_control_point = True
        elif self.do == "OPEN":
            t.pick(context, [o])
            context.view_layer.objects.active = o
            return bpy.ops.nemo_kit.mode2d(on=True)
        elif not run(self, context, o, self.do):
            return {"CANCELLED"}
        t.redraw()
        return {"FINISHED"}


_on = [""]


class AK_MT_drawings(bpy.types.Menu):
    bl_label = "Dessins"

    def draw(self, context):
        l, o = self.layout, context.scene.objects.get(_on[0])
        if not has(o):
            return
        icons = {"ADD": "ADD", "BLANK": "SELECT_SET", "DROP": "REMOVE", "KEYS": "KEYFRAME_HLT", "FIRM": "KEYFRAME", "OPEN": "GREASEPENCIL"}

        def b(do):
            q = l.operator("nemo_kit.drawings", text=next(n for k, n, _d in DO if k == do), icon=icons[do])
            q.do, q.name = do, o.name
        for do in ("ADD", "BLANK", "DROP"):
            b(do)
        l.separator()
        b("KEYS")
        some = any(k.select_control_point for k in curve(o).keyframe_points)
        if some:
            for do, name in (("COPY", "Copier"), ("CUT", "Couper")):
                l.operator("nemo_kit.press", text=name).do = do
        if clip:
            l.operator("nemo_kit.press", text="Coller").do = "PASTE"
        if some:
            l.menu("AK_MT_key_label")
        if "TWEEN" in anim2d.keys(o).values():
            l.separator()
            b("FIRM")
        l.separator()
        b("OPEN")


def menu(context, event, sub):
    """Clic droit sur la ligne, dans la liste ou sur une de ses clés"""
    t, o, region = T(), sub[0], context.region
    if region.type == "WINDOW":
        hit = t.key_at(context, event.mouse_region_x, event.mouse_region_y)
        k = next((k for k in curve(o).keyframe_points if hit and abs(k.co.x - hit[3]) < .5), None)
        if k and not k.select_control_point:
            t.drop_keys(context)
            k.select_control_point = True
    if not o.select_get():
        t.pick(context, [o])
    context.view_layer.objects.active = o
    _on[0] = o.name
    bpy.ops.wm.call_menu(name="AK_MT_drawings")


def tell(self):
    """Après un effacement qui a laissé un dessin"""
    if _kept[0]:
        self.report({"INFO"}, "Un calque de dessin garde toujours un dessin : celui qui est affiché reste")
    _kept[0] = 0


# ---------------------------------------------------------------- presse-papiers, mélangé aux clés ordinaires
def copy(self, context):
    from . import tl_keys
    t = T()
    L = t.picked_keys_by_layer(context)
    A, B = [k.co.x for _o, fc, k in L if not mine(fc)], [(o, k) for o, fc, k in L if mine(fc)]
    if A or not B:
        with without():
            r = tl_keys.copy_keys(self, context)
        if "FINISHED" not in r:
            return r
    else:
        t.key_clipboard.clear()
    base = min([*A, *(k.co.x for _o, k in B)])
    for c in t.key_clipboard:
        c["dt"] += min(A) - base
    clip.clear()
    for o in dict.fromkeys(o for o, _k in B):
        ks, C, sel = anim2d.keys(o), inks(o.data), {k.home for q, k in B if q == o}
        whole = {m for k, e, mid in tween.spans(o)[0] if k in sel and e in sel for m in mid}      # l'intervalle entier : il reste automatique
        for f in sorted(sel):
            clip.append((o.name, f - base, [anim2d.pack(next((q.drawing for q in lay.frames if q.frame_number == f), None)) for lay in o.data.layers], f in whole, C.get(f, 0)))
    if B:
        n = len(L)
        self.report({"INFO"}, f"{n} clé{'s' * (n > 1)} copiée{'s' * (n > 1)}")
    return {"FINISHED"}


def paste(self, context):
    from . import tl_keys
    t, f0 = T(), context.scene.frame_current
    r = {"CANCELLED"}
    if t.key_clipboard or not clip:
        r = tl_keys.paste_keys(self, context)
    if not clip:
        return r
    src, picked = {c[0] for c in clip}, [o for o in t.picked_layers(context) if anim2d.drawn(o) and not o.hide_select]
    done = {}
    for name, dt, parts, auto, tag in clip:
        o, f = context.scene.objects.get(name), round(f0 + dt)
        for o in picked if len(src) == 1 and picked else [o] if anim2d.drawn(o) else []:
            anim2d.drop(o, [f])
            for lay, part in zip(o.data.layers, parts):
                if part is not None:
                    q = lay.frames.new(f)
                    anim2d.unpack(q.drawing, part)
                    if auto:
                        q.keyframe_type = "BREAKDOWN"
                    else:
                        tween.put(q.drawing, tween.OWN, 0)
            if tag:
                ink(o.data, {f: tag})
            done.setdefault(o, []).append(f)
    for o, F in done.items():
        flag(o.data, {**dict.fromkeys(state(o.data)[0], False), **dict.fromkeys(F, True)})
        t.show(o, {*t.shown(o), PATH})
        anim2d.touch(o)
    if done:
        context.scene.frame_set(f0)
        t.redraw()
        return {"FINISHED"}
    self.report({"INFO"}, "Sélectionner un calque de dessin pour y coller des dessins")
    return r


classes = (AK_OT_drawings, AK_MT_drawings)


def register():
    # Lue comme n'importe quelle propriété de la timeline : le nombre de dessins
    bpy.types.Object.ak_dessins = IntProperty(name="Dessins", get=lambda o: count(o)[1] if anim2d.drawn(o) else 0, options={"HIDDEN", "SKIP_SAVE"})
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.Object.ak_dessins
    _book.clear()
    clip.clear()
