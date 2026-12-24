"""Préréglages d'animation : les effets, les clés et les expressions d'un calque, gardés dans un fichier et reposés sur un autre.
Les temps sont en secondes. Position et rotation se reposent par rapport au calque, l'échelle en proportion."""
import json
import os
import re
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from . import anchor, anciens_mots, ancre, expr_commandes, expr_notes, expr_valeurs, fx, fx_pile, fx_table, rangement
from .reperes import OPA, ROT, T, in_comp

ADD = {"location", ROT, "delta_location"}


def folder():
    return rangement.dossier("prereglages")


# ---------------------------------------------------------------- lire et poser
def _keys(o, path, start, fps):
    for fc in T().curves_for(o, path):
        K = [[(k.co.x - start) / fps, k.co.y, k.interpolation, k.easing, k.handle_left_type, (k.handle_left.x - k.co.x) / fps, k.handle_left.y - k.co.y, k.handle_right_type,
              (k.handle_right.x - k.co.x) / fps, k.handle_right.y - k.co.y, k.back, k.amplitude, k.period, k.type] for k in fc.keyframe_points]
        if K:
            yield {"p": path, "i": fc.array_index, "k": K, "m": [[m.type, m.mode_before, m.mode_after] for m in fc.modifiers if m.type == "CYCLES"]}


def read(o, rest="LAST"):
    """Ce qui est animé ou posé sur le calque. rest : la clé qui correspond à la place normale du calque, FIRST, LAST, ou NONE pour des valeurs exactes"""
    s = bpy.context.scene
    fps = s.render.fps / s.render.fps_base
    st = [q for q in fx_pile.stack(o) if q[1] != "texte" or o.type == "FONT"]
    paths = list(dict.fromkeys(fc.data_path for fc in T().curves_of(o) if not fc.data_path.startswith("pose")))
    first = [min(k.co.x for k in fc.keyframe_points) for p in paths for fc in T().curves_for(o, p) if len(fc.keyframe_points)]
    start, cles = min(first) if first else s.frame_current, []
    for p in paths:
        for c in _keys(o, p, start, fps):
            v = c["k"][0 if rest == "FIRST" else -1][1]
            c["r"], c["mode"] = v, "SET" if rest == "NONE" else "ADD" if p in ADD else "MUL" if p == "scale" and abs(v) > 1e-6 else "SET"
            cles.append(c)
    E = {p: r["t"] for p, r in expr_notes.recs(o).items() if r.get("on")}
    F = [{"n": i, "sorte": k, "actif": on, "nom": o.get("ak_fxn", {}).get(str(i), ""),
          "v": {q[0]: expr_valeurs.flat(o[fx_pile.prop(i, q[0])]) for q in fx_table.FX[k][3] if q[2] != fx_table.L and fx_pile.prop(i, q[0]) in o and fx_pile.path(i, q[0]) not in E}} for i, k, on in st]
    return {"effets": F, "cles": cles, "expressions": E}


def _here(o, p, i):
    try:
        v = o.path_resolve(p)
        return float(v[i] if hasattr(v, "__len__") else v)
    except Exception:
        return 0.0


def _write(o, c, path, frame, fps):
    from . import traj_cles
    cur, r = _here(o, path, c["i"]), c.get("r", 0.0)
    f = {"ADD": lambda v: v - r + cur, "MUL": lambda v: v / r * cur, "SET": lambda v: v}[c["mode"]]
    g = cur / r if c["mode"] == "MUL" else 1.0
    if path == OPA:
        T().prepare_opacity(o)
    if path == ancre.PATH:
        anchor.ensure(o)
    v = o.path_resolve(path)
    i = c["i"] if hasattr(v, "__len__") else -1
    o.keyframe_insert(path, index=i, frame=frame + c["k"][0][0] * fps)
    fc = next(x for x in T().curves_for(o, path) if i < 0 or x.array_index == i)
    P, X = fc.keyframe_points, [frame + k[0] * fps for k in c["k"]]
    for n in reversed(range(len(P))):                  # les clés déjà là, au même instant, laissent la place
        if any(abs(P[n].co.x - x) < .01 for x in X):
            P.remove(P[n], fast=True)
    for k, x in zip(c["k"], X):
        q = P.insert(x, f(k[1]), options={"FAST"})
        q.interpolation, q.easing, q.type = k[2], k[3], k[13]
        q.back, q.amplitude, q.period = k[10], k[11], k[12]
        if k[11] >= 512 and path == "location":
            o[traj_cles.KEY] = o.get(traj_cles.KEY) or [0.0]
    P.sort()
    for k, x in zip(c["k"], X):                         # les poignées après, une fois toutes les clés à leur place
        q = next(q for q in P if abs(q.co.x - x) < .01)
        q.handle_left_type, q.handle_right_type = (t if t in {"AUTO", "AUTO_CLAMPED", "VECTOR"} else "FREE" for t in (k[4], k[7]))
        q.handle_left, q.handle_right = (x + k[5] * fps, q.co.y + k[6] * g), (x + k[8] * fps, q.co.y + k[9] * g)
    for kind, a, b in c.get("m", []):
        m = fc.modifiers.new(kind)
        m.mode_before, m.mode_after = a, b
    fc.update()


def apply(context, o, d, frame):
    """Rend ce qui n'a pas pu se poser"""
    s, lost, new = context.scene, [], {}
    fps = s.render.fps / s.render.fps_base
    for e in d.get("effets", []):
        k = e["sorte"]
        if k not in fx_table.FX or not fx_pile.fits(o, k) or (i := fx.add(context, o, k)) is None:
            lost.append(fx_table.FX[k][0] if k in fx_table.FX else k)
            continue
        new[e["n"]] = i
        for q in fx_table.FX[k][3]:
            if q[0] in e["v"]:
                fx.set_param(o, i, q, e["v"][q[0]])
        if e.get("nom") and e["nom"] not in {fx_pile.title(o, n, x) for n, x, _on in fx_pile.stack(o) if n != i}:
            fx_pile.rename(o, i, e["nom"])
        if not e.get("actif", True):
            fx.save(o, [[n, x, on and n != i] for n, x, on in fx_pile.stack(o)])

    def to(p):
        m = re.match(r'\["fx(\d+)_(.+)"\]$', p)
        return p if not m else fx_pile.path(new[int(m[1])], m[2]) if int(m[1]) in new else None
    for c in d.get("cles", []):
        p = to(c["p"])
        if p:
            try:
                _write(o, c, p, frame, fps)
            except (TypeError, ValueError, AttributeError, KeyError, RuntimeError):
                lost.append(T().name_of(p))
    for p, text in d.get("expressions", {}).items():
        p = to(p)
        if p and expr_commandes.put(o, p, text):
            lost.append("expression : " + T().name_of(p))
    fx.rebuild(o)
    o.update_tag()
    return lost


# ---------------------------------------------------------------- ceux qui sont livrés
def _k(p, i, mode, *keys, rest=0.0, out=False):
    """keys : (seconde, valeur). Une arrivée freine longuement, un départ accélère"""
    K = []
    for n, (t, v) in enumerate(keys):
        a, b = keys[n - 1][0] - t if n else -.1, keys[n + 1][0] - t if n + 1 < len(keys) else .1
        K.append([t, v, "BEZIER", "AUTO", "FREE", a * (.12 if out else .82), 0.0, "FREE", b * (.72 if out else .2), 0.0, 1.70158, 0.0, 0.0, "KEYFRAME"])
    return {"p": p, "i": i, "k": K, "r": rest, "mode": mode, "m": []}


def _shelf():
    op = lambda a, b, t=.5, o=False: _k(OPA, 0, "SET", (0, a), (t, b), out=o)
    move = lambda i, d, o=False: _k("location", i, "ADD", *(((0, 0), (.6, d)) if o else ((0, d), (.8, 0))), out=o)
    size = lambda a, b, t=.7, o=False: [_k("scale", i, "MUL", (0, a), (t, b), rest=1.0, out=o) for i in (0, 1)]
    blur = lambda a, b, t=.6, o=False: ([{"n": 1, "sorte": "blur", "actif": True, "nom": "", "v": {}}], [_k('["fx1_rayon"]', 0, "SET", (0, a), (t, b), out=o)])
    K = lambda *c, fx=(), e=None: {"effets": list(fx), "cles": list(c), "expressions": e or {}}
    fi, ki = blur(40, 0)
    fo, ko = blur(0, 40, .5, True)
    return {"Entrées": {"Fondu": K(op(0, 1)), "Glisser depuis la gauche": K(move(0, -3), op(0, 1, .4)), "Glisser depuis la droite": K(move(0, 3), op(0, 1, .4)),
                        "Glisser depuis le bas": K(move(1, -2), op(0, 1, .4)), "Glisser depuis le haut": K(move(1, 2), op(0, 1, .4)), "Grandir": K(*size(1e-4, 1), op(0, 1, .25)),
                        "Se poser (de grand à normal)": K(*size(1.35, 1), op(0, 1, .35)), "Mise au point": K(op(0, 1), *ki, fx=fi), "Tourner et grandir": K(*size(1e-4, 1, .9), _k(ROT, 2, "ADD", (0, 1.5708), (.9, 0)), op(0, 1, .25))},
            "Sorties": {"Fondu": K(op(1, 0, .4, True)), "Partir à gauche": K(move(0, -3, True), op(1, 0, .6, True)), "Partir à droite": K(move(0, 3, True), op(1, 0, .6, True)),
                        "Partir en bas": K(move(1, -2, True), op(1, 0, .6, True)), "Partir en haut": K(move(1, 2, True), op(1, 0, .6, True)), "Rapetisser": K(*size(1, 1e-4, .5, True)), "Perte de netteté": K(op(1, 0, .5, True), *ko, fx=fo)},
            "En continu": {"Flotter": K(e={"location": "value + [Math.sin(time*1.3)*6, Math.sin(time*1.9 + index)*12, 0].slice(0, value.length)"}), "Tourner": K(e={ROT: "value + time*45"}),
                           "Respirer": K(e={"scale": "s = 1 + .03*Math.sin(time*2.2 + index); [value[0]*s, value[1]*s, value[2]].slice(0, value.length)"}), "Trembler": K(e={"location": "wiggle(8, 5)"}), "Clignoter": K(e={OPA: "Math.floor(time*4) % 2 ? 0 : value"})}}


def mine():
    try:
        return sorted((f[:-5] for f in os.listdir(folder()) if f.endswith(".json")), key=str.lower)
    except OSError:
        return []


def get(name, group=""):
    if group:
        return _shelf()[group][name]
    with open(os.path.join(folder(), name + ".json"), encoding="utf-8") as f:
        return json.loads(anciens_mots.words(f.read()))      # un préréglage d'avant la 0.7, ou reçu de quelqu'un


# ---------------------------------------------------------------- commandes
class _Op:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)


class AK_OT_preset_save(_Op, bpy.types.Operator):
    "Garder les effets, les clés et les expressions du calque pour les reposer ailleurs"
    bl_idname = "nemo_kit.preset_save"
    bl_label = "Enregistrer le préréglage"
    name: StringProperty(name="Nom")
    rest: EnumProperty(name="Place du calque", items=[("LAST", "À la fin", "Une entrée : le calque arrive à sa place"), ("FIRST", "Au début", "Une sortie : le calque part de sa place"),
                                                      ("NONE", "Valeurs exactes", "Mêmes coordonnées, où que soit le calque")])

    def invoke(self, context, event):
        o = context.object
        if o is None or not o.select_get():
            self.report({"INFO"}, "Sélectionner d'abord un calque animé")
            return {"CANCELLED"}
        self.name = o.name
        return context.window_manager.invoke_props_dialog(self, width=360)

    def draw(self, context):
        self.layout.use_property_split = True
        self.layout.prop(self, "name")
        self.layout.prop(self, "rest", expand=True)

    def execute(self, context):
        o = context.object
        n = re.sub(r'[\\/:*?"<>|]', "-", self.name).strip(" .")
        d = read(o, self.rest) if o else {}
        if not n or not any(d.values()):
            self.report({"WARNING"}, "Rien à garder : ce calque n'a ni effet, ni clé, ni expression" if n else "Donner un nom")
            return {"CANCELLED"}
        p, k = os.path.join(folder(), n + ".json"), 2
        while os.path.exists(p):                        # jamais d'écrasement
            p, k = os.path.join(folder(), f"{n} {k}.json"), k + 1
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"nemo_kit": 1, **d}, f, ensure_ascii=False)
        context.window_manager.ak_pre_mine = True
        self.report({"INFO"}, f"Préréglage « {os.path.basename(p)[:-5]} » enregistré")
        return {"FINISHED"}


class AK_OT_preset_apply(_Op, bpy.types.Operator):
    "Poser ce préréglage sur les calques sélectionnés, à partir de l'image courante"
    bl_idname = "nemo_kit.preset_apply"
    bl_label = "Appliquer le préréglage"
    name: StringProperty()
    group: StringProperty()

    def execute(self, context):
        t, s = T(), context.scene
        L = [o for o in t.layers(context) if o.select_get() and not o.hide_select] or [o for o in t.picked_layers(context) if not o.hide_select]
        if not L:
            self.report({"INFO"}, "Sélectionner d'abord un calque")
            return {"CANCELLED"}
        try:
            d = get(self.name, self.group)
        except (OSError, ValueError, KeyError):
            self.report({"ERROR"}, f"Préréglage « {self.name} » illisible")
            return {"CANCELLED"}
        lost = []
        for n, o in enumerate(L):
            lost += apply(context, o, d, s.frame_current + n * context.window_manager.ak_pre_step)
        for o in L:
            t.show(o, list(dict.fromkeys([*t.shown(o), *[c["p"] for c in d["cles"] if not c["p"].startswith("[")]])))
        s.frame_set(s.frame_current)
        t.redraw()
        if lost:
            self.report({"WARNING"}, "Non posé : " + ", ".join(dict.fromkeys(lost)))
        return {"FINISHED"}


class AK_OT_preset_do(bpy.types.Operator):
    "Gérer mes préréglages"
    bl_idname = "nemo_kit.preset_do"
    bl_label = "Préréglages"
    do: EnumProperty(items=[("DELETE", "Supprimer", "Supprimer ce préréglage"), ("FOLDER", "Ouvrir le dossier", "Ouvrir le dossier de mes préréglages")])
    name: StringProperty()

    def invoke(self, context, event):
        if self.do == "DELETE":
            return context.window_manager.invoke_confirm(self, event, title="Supprimer le préréglage", message=f"« {self.name} » sera supprimé de la liste et du disque.", confirm_text="Supprimer")
        return self.execute(context)

    def execute(self, context):
        if self.do == "FOLDER":
            bpy.ops.wm.path_open(filepath=folder())
        elif self.name in mine():
            os.remove(os.path.join(folder(), self.name + ".json"))
        return {"FINISHED"}


def browser(l, wm, q):
    """La fin de la liste des effets : mes préréglages, puis ceux qui sont livrés"""
    def head(prop, text):
        shown = bool(q) or getattr(wm, prop)
        r = l.row(align=True)
        r.alignment = "LEFT"
        r.prop(wm, prop, text=text, icon="DOWNARROW_HLT" if shown else "RIGHTARROW", emboss=False)
        return l.column(align=True) if shown else None

    def line(c, n, g):
        r = c.row(align=True)
        a = r.row(align=True)
        a.alignment = "LEFT"
        a.label(text="", icon="BLANK1")
        b = a.operator("nemo_kit.preset_apply", text=n, icon="PRESET", emboss=False)
        b.name, b.group = n, g
        return r
    M = [n for n in mine() if q in ("préréglage " + n).lower()]
    if M or not q:
        c = head("ak_pre_mine", "Mes préréglages")
        if c:
            for n in M:
                r = line(c, n, "")
                r.label(text="")
                b = r.operator("nemo_kit.preset_do", text="", icon="X", emboss=False)
                b.do, b.name = "DELETE", n
            r = c.row(align=True)
            r.operator("nemo_kit.preset_save", text="Enregistrer le calque…", icon="ADD")
            r.operator("nemo_kit.preset_do", text="", icon="FILE_FOLDER").do = "FOLDER"
    for k, (g, D) in enumerate(_shelf().items()):
        F = [n for n in D if q in f"préréglage {g} {n}".lower()]
        c = head(f"ak_pre_{k}", g) if F else None
        for n in F if c else ():
            line(c, n, g)
    if not q and any(getattr(wm, p) for p in ("ak_pre_mine", "ak_pre_0", "ak_pre_1", "ak_pre_2")):
        l.prop(wm, "ak_pre_step")


classes = (AK_OT_preset_save, AK_OT_preset_apply, AK_OT_preset_do)


def register():
    W = bpy.types.WindowManager
    for n in ("mine", "0", "1", "2"):
        setattr(W, "ak_pre_" + n, BoolProperty(name="Préréglages"))
    W.ak_pre_step = IntProperty(name="Cascade (images)", min=0, max=200, description="Décalage d'un calque sélectionné au suivant quand on applique un préréglage")
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ("mine", "0", "1", "2", "step"):
        delattr(bpy.types.WindowManager, "ak_pre_" + n)
