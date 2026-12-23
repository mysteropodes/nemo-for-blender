"""Palettes de couleurs reliées aux calques : changer une teinte change tous les calques qui la portent, dans toutes les compos du fichier.
Une teinte peut habiller un fond, un contour, un dégradé ou la couleur d'un effet. Les palettes vivent dans le projet."""
import json
import os
import random
import re
import bpy
import bpy.utils.previews
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, FloatVectorProperty, IntProperty, StringProperty
from . import bench, fx, precomp, shape_look
from .blending import image_node
from .layers import color_source
from .units import T, in_comp

STORE, KEY = ".AK Palettes", "ak_teintes"
_busy = [False]
_pics = None


# ---------------------------------------------------------------- couleurs
def linear(c):
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4


def srgb(c):
    c = min(1.0, max(0.0, c))
    return c * 12.92 if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055


def hexa(c):
    return "".join(f"{round(srgb(v) * 255):02X}" for v in c[:3])


def from_hex(h):
    h = h.lstrip("#")
    h = "".join(x * 2 for x in h) if len(h) == 3 else h
    return tuple(linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


def close(a, b, e=.006):
    """Même couleur à l'écran, à un pas de 8 bits près"""
    return all(abs(srgb(x) - srgb(y)) < e for x, y in zip(a[:3], b[:3]))


# ---------------------------------------------------------------- les endroits d'un calque qui portent une couleur
def slots(o):
    """{endroit: nom affiché} : fond, bouts d'un dégradé, puis chaque couleur des effets"""
    out, n = {}, color_source(o) if o.get("ak_calque") else None
    if n and n.type == "RGB":
        out["fond"] = "Fond"
    elif n and n.type == "VALTORGB":
        out |= {f"d{i}": f"Dégradé {i + 1}" for i in range(len(n.color_ramp.elements))}
    for i, k, _on in fx.stack(o):
        for q in fx.params(k, o, i):
            if q[2] == fx.C:
                out[fx.prop(i, q[0])] = f"{fx.title(o, i, k)} · {q[1]}"
    return out


def get(o, s):
    if s.startswith("fx"):
        return tuple(o[s]) if s in o else None
    n = color_source(o)
    if s == "fond":
        return tuple(n.outputs[0].default_value) if n and n.type == "RGB" else None
    E = n.color_ramp.elements if n and n.type == "VALTORGB" else []
    return tuple(E[int(s[1:])].color) if s[1:].isdigit() and int(s[1:]) < len(E) else None


def put(o, s, c):
    """Change la couleur à cet endroit, sans toucher à la transparence"""
    old = get(o, s)
    if old is None:
        return False
    if close(old, c, 1e-5):
        return True
    c = (*c[:3], old[3] if len(old) > 3 else 1)
    if s.startswith("fx"):
        i, _, key = s[2:].partition("_")
        kind = next((k for n, k, _on in fx.stack(o) if str(n) == i), None)
        q = next((q for q in fx.FX[kind][3] if q[0] == key), None) if kind else None
        if q is None:
            return False
        fx.set_param(o, int(i), q, c)
        T().key_if_animated(bpy.context, o, fx.path(int(i), key), None)
        return True
    m = next((m for m in o.material_slots if m.material and m.material.node_tree == color_source(o).id_data), None)
    if m and m.material.users - m.material.use_fake_user > 1 and any(q is not o and m.material in [x.material for x in q.material_slots] for q in bpy.data.objects):
        m.material = m.material.copy()                  # sinon un autre calque changerait avec lui
    n = color_source(o)
    if s == "fond":
        n.outputs[0].default_value = c
        if m:
            m.material.diffuse_color = c
    else:
        n.color_ramp.elements[int(s[1:])].color = c
    o.update_tag()
    return True


def links(o):
    try:
        return json.loads(o.get(KEY, "{}"))
    except (TypeError, ValueError):
        return {}


def link(o, s, uid):
    d = links(o)
    d.pop(s, None)
    if uid:
        d[s] = uid
    if d:
        o[KEY] = json.dumps(d)
    elif KEY in o:
        del o[KEY]


# ---------------------------------------------------------------- les palettes du projet
def _uid():
    return f"{random.getrandbits(40):010x}"


def _changed(self, _context):
    if _busy[0] or not self.uid:
        return
    push(self)


def push(w):
    """Envoie la teinte à tous les calques qui la portent"""
    n = 0
    for o in bpy.data.objects:
        if KEY in o:
            for s, u in links(o).items():
                if u == w.uid:
                    n += put(o, s, w.color) or 0
    return n


class AK_Swatch(bpy.types.PropertyGroup):
    color: FloatVectorProperty(name="Teinte", subtype="COLOR", size=3, min=0, max=1, default=(.8, .8, .8), update=_changed, description="Changer cette teinte change tous les calques qui la portent")
    uid: StringProperty()


class AK_Palette(bpy.types.PropertyGroup):
    swatches: CollectionProperty(type=AK_Swatch)


def store(make=False):
    t = bpy.data.node_groups.get(STORE)
    if t is None and make:
        t = bpy.data.node_groups.new(STORE, "ShaderNodeTree")
        t.use_fake_user = True
    return t


def every():
    t = store()
    return t.ak_palettes if t else ()


def current(make=False):
    t = store(make)
    if t is None:
        return None
    if not len(t.ak_palettes):
        if not make:
            return None
        t.ak_palettes.add().name = "Palette 1"
    return t.ak_palettes[min(t.ak_palette_i, len(t.ak_palettes) - 1)]


def new(name, colors=()):
    t = store(True)
    names, n, k = {p.name for p in t.ak_palettes}, name, 2
    while n in names:
        n, k = f"{name} {k}", k + 1
    p = t.ak_palettes.add()
    p.name = n
    t.ak_palette_i = len(t.ak_palettes) - 1
    for c in colors:
        swatch(p, *(c if isinstance(c[0], str) else ("", c)))
    return p


def swatch(p, name, c):
    w = p.swatches.add()
    w.color = c[:3]                                     # avant l'identité : rien à prévenir
    w.uid, w.name = _uid(), name
    return w


def find(uid):
    return next((w for p in every() for w in p.swatches if w.uid == uid), None)


def wearers(scene, uid):
    return [o for o in scene.objects if o and KEY in o and uid in links(o).values()]


# ---------------------------------------------------------------- habiller les calques
def aim(context, o, where):
    """L'endroit du calque visé, créé s'il manque : un contour, ou « Remplir » sur une image"""
    S = slots(o)
    if where == "LINE":
        if not shape_look.able(o):
            return None
        shape_look.lay(o, True)
        return fx.prop(shape_look.stroke(o)[0], "couleur")
    if where == "FX":
        return next((s for s in S if s.startswith("fx") and not (shape_look.stroke(o) and s == fx.prop(shape_look.stroke(o)[0], "couleur"))), None)
    fill = next((fx.prop(i, "couleur") for i, k, on in fx.stack(o) if k == "fill" and on), None)
    if fill or "fond" in S:
        return fill or "fond"
    if "d0" in S:
        return "d0"
    if fx.fits(o, "fill"):
        i = fx.add(context, o, "fill")
        return fx.prop(i, "couleur") if i else None
    return next(iter(S), None)


def dress(context, o, w, where, keep):
    s = aim(context, o, where)
    if s is None:
        return False
    link(o, s, None)
    put(o, s, w.color)
    link(o, s, w.uid if keep else None)
    return True


def gather(objs):
    """Les couleurs différentes de ces calques, de la plus à la moins utilisée : [(couleur, [(calque, endroit)])]"""
    out = []
    for o in objs:
        for s in slots(o):
            c = get(o, s)
            if c:
                q = next((q for q in out if close(q[0], c)), None)
                q[1].append((o, s)) if q else out.append((c[:3], [(o, s)]))
    return sorted(out, key=lambda q: -len(q[1]))


def dominant(img, n=6):
    """Les couleurs principales d'une image : regroupement en moyennes, dans l'espace vu par l'œil"""
    import numpy as np
    w, h = img.size
    if not w or not h:
        return []
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(-1, 4)[::max(1, w * h // 20000)]
    a = a[a[:, 3] > .5][:, :3].clip(0, 1)
    if not len(a):
        return []
    lab = a if not img.is_float else np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
    C = [lab.mean(0)]
    for _k in range(min(n, len(np.unique(lab.round(2), axis=0))) - 1):          # départ : le point le plus loin de ceux déjà pris
        d = np.min([((lab - c) ** 2).sum(1) for c in C], 0)
        C.append(lab[(d * (d < np.quantile(d, .995) + 1e-6)).argmax()])
    C = np.array(C)
    for _k in range(24):
        near = ((lab[:, None] - C[None]) ** 2).sum(2).argmin(1)
        C = np.array([lab[near == k].mean(0) if (near == k).any() else C[k] for k in range(len(C))])
    count = np.bincount(near, minlength=len(C))
    return [tuple(linear(float(v)) for v in C[k]) for k in np.argsort(-count) if count[k]]


def read_ase(data):
    """Échantillons d'Adobe (.ase) : rouge vert bleu, gris, quadrichromie"""
    import struct
    if data[:4] != b"ASEF":
        raise ValueError("Ce fichier n'est pas un .ase")
    n, p, out = struct.unpack(">I", data[8:12])[0], 12, []
    for _b in range(n):
        kind, ln = struct.unpack(">HI", data[p:p + 6])
        q, p = data[p + 6:p + 6 + ln], p + 6 + ln
        if kind != 1:
            continue
        c = struct.unpack(">H", q[:2])[0]
        name, r = q[2:2 + c * 2].decode("utf-16-be").rstrip("\0"), 2 + c * 2
        model, r = q[r:r + 4].decode().strip(), r + 4
        v = struct.unpack(f">{ {'RGB': 3, 'CMYK': 4, 'LAB': 3}.get(model, 1)}f", q[r:r + 4 * {"RGB": 3, "CMYK": 4, "LAB": 3}.get(model, 1)])
        if model == "RGB":
            out.append((name, tuple(linear(x) for x in v)))
        elif model.upper() == "GRAY":
            out.append((name, (linear(v[0]),) * 3))
        elif model == "CMYK":
            out.append((name, tuple(linear((1 - x) * (1 - v[3])) for x in v[:3])))
    return out


def read_text(text):
    """Toutes les couleurs écrites en hexadécimal dans un texte : une liste, une adresse coolors, du CSS…"""
    seen, out = set(), []
    for h in re.findall(r"(?<![0-9A-Za-z])#?([0-9a-fA-F]{6})(?![0-9A-Za-z])", text) or re.findall(r"#([0-9a-fA-F]{3})(?![0-9A-Za-z])", text):
        if h.upper() not in seen:
            seen.add(h.upper())
            out.append(("", from_hex(h)))
    return out


# ---------------------------------------------------------------- commandes
class AK_OT_swatch(bench.Op, bpy.types.Operator):
    "Donner cette teinte aux calques sélectionnés"
    bl_idname = "nemo_kit.swatch"
    bl_label = "Appliquer la teinte"
    uid: StringProperty(options={"HIDDEN"})

    @classmethod
    def description(cls, _c, p):
        w = find(p.uid)
        return f"{w.name + ' · ' if w and w.name else ''}#{hexa(w.color) if w else ''}. Donner cette teinte aux calques sélectionnés"

    def execute(self, context):
        w, wm = find(self.uid), context.window_manager
        L = bench.picked(context, True)
        if not w or not L:
            return self.no("Sélectionner d'abord les calques à colorer")
        n = sum(dress(context, o, w, wm.ak_pal_where, wm.ak_pal_link) for o in L)
        if not n:
            return self.no({"LINE": "Un contour se pose sur une forme ou un texte", "FX": "Aucun effet de ces calques n'a de couleur"}.get(wm.ak_pal_where, "Ces calques n'ont pas de couleur à changer"))
        bench.redraw()
        return {"FINISHED"}


DO = [("NEW", "Nouvelle palette", "Palette vide"), ("ADD", "Ajouter une teinte", "Ajoute la couleur du calque sélectionné, ou un gris"), ("COMP", "Relever les couleurs de la compo", "Une palette avec toutes les couleurs des calques sélectionnés, ou de toute la compo ; chaque calque y est aussitôt relié"),
      ("IMAGE", "Relever les couleurs de l'image", "Les six couleurs principales de l'image sélectionnée"), ("PASTE", "Coller des codes couleur", "Lit tous les codes hexadécimaux du presse-papiers : liste, CSS, adresse coolors.co"),
      ("COPY", "Copier les codes couleur", "Met les codes hexadécimaux de la palette dans le presse-papiers"), ("SPREAD", "Répartir dans l'ordre", "Une teinte par calque sélectionné, dans l'ordre de la palette"),
      ("RANDOM", "Répartir au hasard", "Une teinte au hasard par calque sélectionné, jamais deux fois la même de suite"), ("SWAP", "Remplacer par cette palette", "Les calques qui portaient une autre palette prennent celle-ci, teinte pour teinte"),
      ("FREE", "Détacher", "Les calques sélectionnés gardent leur couleur mais ne suivent plus la palette"), ("DELETE", "Supprimer la palette", "Les calques gardent leur couleur")]


class AK_OT_palette(bench.Op, bpy.types.Operator):
    "Palette"
    bl_idname = "nemo_kit.palette"
    bl_label = "Palette"
    do: EnumProperty(items=DO)

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def execute(self, context):
        wm, do, L = context.window_manager, self.do, bench.picked(context, True)
        if do == "NEW":
            new("Palette")
        elif do == "ADD":
            p = current(True)
            s = aim(context, L[0], "FX") if L and wm.ak_pal_where == "FX" else next(iter(slots(L[0])), None) if L else None
            c = get(L[0], s) if s else (.8, .8, .8)
            swatch(p, "", c)
        elif do == "COMP":
            C = gather(L or [o for o in context.scene.objects if o and "ak_dessous" not in o])
            if not C:
                return self.no("Aucune couleur à relever dans ces calques")
            p = new(context.scene.name)
            for c, U in C[:64]:
                w = swatch(p, "", c)
                for o, s in U:
                    link(o, s, w.uid)
            self.report({"INFO"}, f"{len(p.swatches)} teintes, {sum(len(q[1]) for q in C[:64])} couleurs reliées")
        elif do == "IMAGE":
            n = next((n for n in map(image_node, L) if n and n.image), None)
            C = dominant(n.image) if n else []
            if not C:
                return self.no("Sélectionner d'abord une image")
            new(os.path.splitext(n.image.name)[0], C)
        elif do == "PASTE":
            C = read_text(wm.clipboard)
            if not C:
                return self.no("Aucun code couleur dans le presse-papiers (exemple : #3F6BF5)")
            new("Palette collée", C[:64])
        elif do in {"COPY", "SPREAD", "RANDOM", "SWAP", "DELETE"} and (current() is None or not len(current().swatches) and do != "DELETE"):
            return self.no("Cette palette est vide")
        elif do == "COPY":
            wm.clipboard = " ".join("#" + hexa(w.color) for w in current().swatches)
            self.report({"INFO"}, f"{len(current().swatches)} codes copiés")
        elif do in {"SPREAD", "RANDOM"}:
            if not L:
                return self.no("Sélectionner d'abord les calques à colorer")
            W, last = list(current().swatches), None
            for n, o in enumerate(L):
                w = W[n % len(W)] if do == "SPREAD" else random.choice([x for x in W if x != last] or W)
                last = w
                dress(context, o, w, wm.ak_pal_where, wm.ak_pal_link)
        elif do == "SWAP":
            p, n = current(), 0
            rank = {w.uid: i for q in every() if q != p for i, w in enumerate(q.swatches)}
            for o in L or context.scene.objects:
                for s, u in links(o).items():
                    if u in rank and rank[u] < len(p.swatches):
                        w = p.swatches[rank[u]]
                        put(o, s, w.color)
                        link(o, s, w.uid)
                        n += 1
            if not n:
                return self.no("Aucun calque ne porte une autre palette")
            self.report({"INFO"}, f"{n} couleurs passées à « {p.name} »")
        elif do == "FREE":
            n = [o for o in L if KEY in o]
            if not n:
                return self.no("Aucun calque sélectionné n'est relié à une palette")
            for o in n:
                del o[KEY]
        elif do == "DELETE":
            t = store()
            U = {w.uid for w in current().swatches}
            for o in bpy.data.objects:
                for s, u in links(o).items() if KEY in o else ():
                    if u in U:
                        link(o, s, None)
            t.ak_palettes.remove(min(t.ak_palette_i, len(t.ak_palettes) - 1))
            t.ak_palette_i = max(0, t.ak_palette_i - 1)
        bench.redraw()
        return {"FINISHED"}


class AK_OT_swatch_edit(bpy.types.Operator):
    "Ranger les teintes"
    bl_idname = "nemo_kit.swatch_edit"
    bl_label = "Ranger les teintes"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("UP", "Avancer", ""), ("DOWN", "Reculer", ""), ("DEL", "Enlever cette teinte", ""), ("PICK", "Sélectionner les calques qui portent cette teinte", "")])
    i: IntProperty()

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["do"].enum_items[p.do].name

    def execute(self, context):
        p = current()
        if p is None or self.i >= len(p.swatches):
            return {"CANCELLED"}
        if self.do == "PICK":
            L = [o for o in wearers(context.scene, p.swatches[self.i].uid) if not o.hide_select]
            if not L:
                self.report({"INFO"}, "Aucun calque de cette compo ne porte cette teinte")
                return {"CANCELLED"}
            T().pick(context, L)
            bench.redraw()
        elif self.do == "DEL":
            u = p.swatches[self.i].uid
            for o in bpy.data.objects:
                for s, v in links(o).items() if KEY in o else ():
                    if v == u:
                        link(o, s, None)
            p.swatches.remove(self.i)
        else:
            p.swatches.move(self.i, max(0, min(len(p.swatches) - 1, self.i + (-1 if self.do == "UP" else 1))))
        return {"FINISHED"}


class AK_OT_palette_open(bpy.types.Operator):
    "Lire une palette Adobe (.ase) ou un fichier de codes couleur (.txt, .css, .json, .hex)"
    bl_idname = "nemo_kit.palette_open"
    bl_label = "Ouvrir une palette"
    bl_options = {"REGISTER", "UNDO"}
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.ase;*.txt;*.css;*.json;*.hex;*.svg", options={"HIDDEN"})

    def invoke(self, context, _e):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        try:
            with open(self.filepath, "rb") as f:
                d = f.read()
            C = read_ase(d) if self.filepath.lower().endswith(".ase") else read_text(d.decode("utf-8", "replace"))
        except Exception as e:
            self.report({"WARNING"}, f"Palette illisible : {e}")
            return {"CANCELLED"}
        if not C:
            self.report({"WARNING"}, "Aucune couleur dans ce fichier")
            return {"CANCELLED"}
        new(os.path.splitext(os.path.basename(self.filepath))[0], C[:128])
        return {"FINISHED"}


class AK_OT_palette_show(bpy.types.Operator):
    "Montrer cette palette"
    bl_idname = "nemo_kit.palette_show"
    bl_label = "Montrer cette palette"
    bl_options = {"INTERNAL"}
    i: IntProperty()

    def execute(self, _c):
        store(True).ak_palette_i = self.i
        return {"FINISHED"}


class AK_MT_palettes(bpy.types.Menu):
    bl_label = "Palettes"

    def draw(self, _c):
        l, p = self.layout, current()
        for i, q in enumerate(every()):
            l.operator("nemo_kit.palette_show", text=q.name, translate=False, icon="CHECKMARK" if q == p else "BLANK1").i = i
        l.separator()
        for do, icon in (("NEW", "ADD"), ("COMP", "EYEDROPPER"), ("IMAGE", "IMAGE_DATA"), ("PASTE", "PASTEDOWN")):
            _do(l, do, icon)
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.palette_open", text="Ouvrir une palette (.ase, .txt, .css)…", icon="FILE_FOLDER")
        if p:
            l.separator()
            for do, icon in (("COPY", "COPYDOWN"), ("SWAP", "FILE_REFRESH"), ("DELETE", "TRASH")):
                _do(l, do, icon)


def _do(l, do, icon="NONE", text=None):
    l.operator("nemo_kit.palette", text=text if text is not None else next(d[1] for d in DO if d[0] == do), icon=icon).do = do


def chip(c):
    """Pastille de cette couleur, pour un bouton"""
    if _pics is None:
        return 0
    h = hexa(c)
    if h not in _pics:
        if len(_pics) > 512:
            _pics.clear()
        q, n = _pics.new(h), 32
        q.icon_size = (n, n)
        r = tuple(srgb(v) for v in c[:3])
        q.icon_pixels_float = [v for y in range(n) for x in range(n) for v in (*r, 1.0 if 3 <= x < n - 3 and 3 <= y < n - 3 else 0.0)]
    return _pics[h].icon_id


class Pane(bench.Pane):
    bl_label = "Palette"

    def draw(self, context):
        l, wm, p = self.layout, context.window_manager, current()
        if p is None:
            _do(l, "COMP", "EYEDROPPER")
            l.menu("AK_MT_palettes", text="Autre palette…")
            return
        r = l.row(align=True)
        r.menu("AK_MT_palettes", text="", icon="COLOR")
        r.prop(p, "name", text="")
        r.prop(wm, "ak_pal_edit", text="", icon="PREFERENCES")
        if wm.ak_pal_edit:
            c = l.column(align=True)
            for i, w in enumerate(p.swatches):
                r = c.row(align=True)
                s = r.row(align=True)
                s.ui_units_x = 2
                s.prop(w, "color", text="")
                r.prop(w, "name", text="", placeholder="#" + hexa(w.color))
                for do, icon in (("PICK", "RESTRICT_SELECT_OFF"), ("UP", "TRIA_UP"), ("DOWN", "TRIA_DOWN"), ("DEL", "X")):
                    b = r.operator("nemo_kit.swatch_edit", text="", icon=icon)
                    b.do, b.i = do, i
        else:
            r = l.row(align=True)
            for k, n in (("FILL", "Remplir"), ("LINE", "Contour"), ("FX", "Effet")):
                r.prop_enum(wm, "ak_pal_where", k, text=n, translate=False)
            n = max(4, int(context.region.width / (20 * context.preferences.system.ui_scale) / 2.1))
            g = l.grid_flow(row_major=True, columns=n, even_columns=True, even_rows=True, align=True)
            worn = {u for o in context.selected_objects for u in links(o).values()} if len(context.selected_objects) < 200 else set()
            for w in p.swatches:
                c = g.column(align=True)
                c.scale_y = 1.3
                c.operator("nemo_kit.swatch", text="", icon_value=chip(w.color), depress=w.uid in worn).uid = w.uid
            for _k in range(-len(p.swatches) % n):
                g.label(text="")
        r = l.row(align=True)
        _do(r, "ADD", "ADD", "Une teinte")
        _do(r, "SPREAD", "SORTSIZE", "Répartir")
        _do(r, "RANDOM", "FILE_REFRESH", "Hasard")
        if any(KEY in o for o in context.selected_objects):
            r = l.row(align=True)
            r.prop(wm, "ak_pal_link")
            _do(r, "FREE", "UNLINKED")
        else:
            l.prop(wm, "ak_pal_link")


FIND = [("Relever les couleurs de la compo", "Palette, Ray Dynamic Color, couleurs, swatches, thème", "nemo_kit.palette", {"do": "COMP"}, 0), ("Nouvelle palette", "Color palette, swatches, nuancier", "nemo_kit.palette", {"do": "NEW"}, 0),
        ("Relever les couleurs de l'image", "Extract palette from image, couleurs dominantes", "nemo_kit.palette", {"do": "IMAGE"}, 0), ("Ouvrir une palette…", "Adobe Swatch Exchange, ase, nuancier", "nemo_kit.palette_open", {}, 0),
        ("Répartir les couleurs de la palette", "Randomize colors, couleurs au hasard", "nemo_kit.palette", {"do": "RANDOM"}, 0)]
classes = (AK_Swatch, AK_Palette, AK_OT_swatch, AK_OT_palette, AK_OT_swatch_edit, AK_OT_palette_open, AK_OT_palette_show, AK_MT_palettes)


def register():
    global _pics
    for c in classes:
        bpy.utils.register_class(c)
    _pics = bpy.utils.previews.new()
    N, W = bpy.types.NodeTree, bpy.types.WindowManager
    N.ak_palettes = CollectionProperty(type=AK_Palette)
    N.ak_palette_i = IntProperty(min=0)
    W.ak_pal_where = EnumProperty(name="Colorer", items=[("FILL", "Remplir", "La couleur du calque ; sur une image, l'effet Couleur unie"), ("LINE", "Contour", "Le contour de la forme ou du texte, posé s'il manque"), ("FX", "Effet", "La première couleur de ses autres effets : ombre, lueur…")])
    W.ak_pal_link = BoolProperty(name="Garder le lien", default=True, description="Le calque suit la teinte quand on la change. Sinon, il en prend seulement la couleur")
    W.ak_pal_edit = BoolProperty(name="Changer les teintes", description="Changer les couleurs, les nommer, les ranger, trouver leurs calques")


def unregister():
    global _pics
    N, W = bpy.types.NodeTree, bpy.types.WindowManager
    del N.ak_palettes, N.ak_palette_i, W.ak_pal_where, W.ak_pal_link, W.ak_pal_edit
    bpy.utils.previews.remove(_pics)
    _pics = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
