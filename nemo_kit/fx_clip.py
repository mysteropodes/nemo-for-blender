"""Copier un effet ou une propriété, comme dans After : on clique son nom (timeline ou volet Effets), Cmd+C, puis Cmd+V sur d'autres calques.
L'effet part entier : réglages, clés, expressions, nom. La propriété part avec ses clés, posées à partir de la tête de lecture, ou avec sa valeur."""
import time
import bpy
from bpy.props import IntProperty
from . import decor_objets, curves, dims_lues, expr_commandes, expr_notes, expr_valeurs, exprs, fx, fx_dosage_lu, fx_dosage_pose, fx_grains_vie, fx_juste, fx_lut, fx_pile, fx_table, liens_lus, links, masque_vif, presets
from .reperes import OPA, ROT, T

picked = []                                             # ("FX", calque, numéro, sorte) ou ("PROP", calque, propriété, composante)
held = {}
de_plus = []                                            # fonctions(menu, calque, numéro, sorte) : des lignes de plus dans le menu d'un effet
_last = [0.0, None]
LEVEL = '["ak_db"]'


# ---------------------------------------------------------------- ce qui est choisi
def able(o, p):
    q = fx_pile.spec(o, p)
    return q[2][2] not in fx_table.FREE if q else p in {"location", "scale", ROT, OPA} or p == LEVEL and "ak_db" in o


def chosen(context):
    """Le choix, s'il tient encore : son calque est toujours sélectionné, son effet toujours là"""
    for q in list(picked):
        o = context.scene.objects.get(q[1])
        if o is None or not o.select_get() or (not any(s[:2] == [q[2], q[3]] for s in fx_pile.stack(o)) if q[0] == "FX" else not able(o, q[2])):
            picked.remove(q)
    return picked


def clear():
    picked.clear()
    masque_vif.oublie()


def pick(q, add=False):
    """Un seul genre à la fois : des effets, ou des propriétés"""
    masque_vif.oublie()
    if add and picked and picked[0][0] == q[0]:
        picked.remove(q) if q in picked else picked.append(q)
    else:
        picked[:] = [q]


def pick_fx(o, i, add=False):
    kind = next((s[1] for s in fx_pile.stack(o) if s[0] == i), None)
    if kind:
        T().drop_keys(bpy.context)
        pick(("FX", o.name, i, kind), add)


def lit(o, i=None, p=None, ci=None):
    """Ce titre d'effet, ou cette propriété, est-il choisi ? Pour le dessin de la timeline"""
    return any(q[1] == o.name and (q[0] == "FX" and q[2] == i if i is not None else q[0] == "PROP" and q[2:] == (p, ci)) for q in picked) and o.select_get()


def keys_only(context, keys):
    """Des clés choisies à la main, et non toutes celles des propriétés choisies : ce sont elles qu'on copie"""
    if not keys:
        return False
    P = [q for q in chosen(context) if q[0] == "PROP"]
    if not P:
        return True
    ours = {(k.co.x, fc.data_path, fc.array_index, q[1]) for q in P for fc in T().curves_for(context.scene.objects[q[1]], q[2], q[3]) for k in fc.keyframe_points}
    return {(k.co.x, fc.data_path, fc.array_index, o.name) for o, fc, k in keys} != ours


# ---------------------------------------------------------------- lire
def _fps(s):
    return s.render.fps / s.render.fps_base


def _drive(o, p):
    """L'expression, ou le lien fait au pickwhip"""
    r, n = expr_notes.rec(o, p), liens_lus.notes(o).get(p)
    if r:
        return {"js": r["t"], "on": r["on"], "v": r.get("v")}
    if n and liens_lus.drivers(o, p):
        x = links.source(o, p)
        return {"text": n["text"], "src": x.name if x else "", "sp": n.get("src"), "ci": n.get("ci"), "sci": n.get("sci")}
    return None


def _first(o, P):
    x = [k.co.x for p, ci in P for fc in T().curves_for(o, p, ci) for k in fc.keyframe_points]
    return min(x) if x else 0.0


def _value(o, p):
    v = expr_valeurs.base(o, p)
    return [float(x) for x in v] if hasattr(v, "__len__") else float(v)


def read_prop(o, p, ci, start, fps):
    q = fx_pile.spec(o, p)
    return {"p": p, "ci": ci, "fx": (q[1], q[2][0]) if q else None, "v": expr_valeurs.flat(expr_valeurs.raw(o, p, bpy.context.scene.frame_current)), "of": o.name, "drive": _drive(o, p),
            "keys": [{**c, "r": 0.0, "mode": "SET"} for c in presets._keys(o, p, start, fps) if ci in (None, c["i"])]}


def read_fx(o, i, start, fps):
    kind, on = next(s[1:] for s in fx_pile.stack(o) if s[0] == i)
    raw = {}
    for k in o.keys():
        if k.startswith(f"fx{i}_"):
            v = o[k]
            if isinstance(v, bpy.types.Object):         # par son nom : après une annulation ou un autre projet, l'objet Blender n'existe plus
                raw[k[len(f"fx{i}_"):]] = ("O", v.name)
            elif not isinstance(v, bpy.types.ID):       # la table de couleurs se retrouve par son fichier et sa marque
                raw[k[len(f"fx{i}_"):]] = ("V", expr_valeurs.flat(v))
    lut = fx_lut.table(o, i) if kind == "lut" else None
    P = [(fx_pile.path(i, q[0]), q[0]) for q in fx_dosage_lu.tous(kind, o, i) if q[2] not in fx_table.FREE]
    for p, k in P:                                      # une expression a pu écrire dans la valeur : c'est celle d'avant qu'on garde
        if k in raw and expr_notes.rec(o, p):
            raw[k] = ("V", _value(o, p))
    return {"kind": kind, "on": on, "nom": o.get("ak_fxn", {}).get(str(i), ""), "raw": raw, "of": o.name, "i": i, "lut": lut["ak_lut"] if lut else None, "shape": curves.points(o, i) if kind == "curves" else fx_grains_vie.read(o, i) if kind == "grains" else None,
            "keys": {k: [{**c, "r": 0.0, "mode": "SET"} for c in presets._keys(o, p, start, fps)] for p, k in P if T().curves_for(o, p)},
            "drive": {k: d for p, k in P for d in [_drive(o, p)] if d}}


def copy(context, link=False):
    """Copie le choix. Rend de quoi l'annoncer, ou rien"""
    L, s = chosen(context), context.scene
    if not L:
        return None
    G, fps = s.objects, _fps(s)
    held.clear()
    held.update(scene=s.name, link=link)
    if L[0][0] == "FX":
        start = min((x for q in L for o in [G[q[1]]] for P in [[(fx_pile.path(q[2], z[0]), None) for z in fx_dosage_lu.tous(q[3], o, q[2]) if z[2] != fx_table.L]] if any(T().curves_for(o, p) for p, _c in P) for x in [_first(o, P)]), default=0.0)
        held.update(what="FX", L=[read_fx(G[q[1]], q[2], start, fps) for q in L])
        return fx_pile.title(G[L[0][1]], L[0][2], L[0][3]) if len(L) == 1 else f"{len(L)} effets"
    P = [(G[q[1]], q[2], q[3]) for q in L]
    start = min((_first(o, [(p, ci)]) for o, p, ci in P if T().curves_for(o, p, ci)), default=0.0)
    held.update(what="PROP", L=[read_prop(o, p, ci, start, fps) for o, p, ci in P])
    return fx_pile.label(P[0][0], P[0][1]) if len(P) == 1 else f"{len(P)} propriétés"


# ---------------------------------------------------------------- poser
def _redrive(o, p, d, of, move=None):
    """Repose l'expression ou le lien. move : le calque copié et le numéro de l'effet, avant et après"""
    if "js" in d:
        e = expr_commandes.put(o, p, d["js"], comme=d)
        if not d["on"]:
            expr_commandes.switch(o, p, False)
        return e
    x, sp = bpy.data.objects.get(d["src"]), d["sp"]
    if move and d["src"] == of:                         # un lien d'un réglage à l'autre du même calque reste chez lui
        a, b = move
        x, sp = o, sp.replace(f'["fx{a}_', f'["fx{b}_') if sp else sp
    if x is None and sp:
        return "calque introuvable"
    return links.put(o, p, d["ci"], d["text"], x, sp, d["sci"])


def _follow(o, p, of, sp, ci=None):
    """« Copier avec les liens de propriété » : une expression qui lit la propriété d'origine"""
    x = bpy.data.objects.get(of)
    t = exprs.ref(x, sp) if x else None
    if not t:
        return "calque introuvable"
    if ci is not None and p in {"location", "scale"}:   # dimensions séparées : les autres gardent leur valeur
        t = "[" + ", ".join(f"{t}[{n}]" if n == ci else f"value[{n}]" for n in range(3)) + "].slice(0, value.length)"
    return expr_commandes.put(o, p, t)


def _set(context, o, p, v, ci):
    q = fx_pile.spec(o, p)
    if q:
        fx.set_param(o, q[0], q[2], v)
    elif isinstance(v, list):
        vec = getattr(o, p)
        for i, w in enumerate(v):
            if ci in (None, i) and i < len(vec):
                vec[i] = exprs.nudge(o, p, i, w) if expr_notes.on(o, p) else w
    else:
        if p == OPA:
            T().prepare_opacity(o)
        o[p[2:-2]] = float(exprs.nudge(o, p, None, v) if expr_notes.on(o, p) else v)
    o.update_tag()
    T().key_if_animated(context, o, p, ci)


def _show(o, P):
    t = T()
    t.show(o, list(dict.fromkeys([*t.shown(o), *P])))


def _light(o, p, c, frame, fps):
    """Les clés collées restent choisies"""
    X = [frame + k[0] * fps for k in c["k"]]
    for fc in T().curves_for(o, p):
        if fc.array_index == c["i"]:
            for k in fc.keyframe_points:
                if any(abs(k.co.x - x) < .01 for x in X):
                    k.select_control_point = True


def paste_fx(context, o, d, frame, fps):
    """Rend (numéro du nouvel effet, ce qui n'a pas pu se poser)"""
    kind = d["kind"]
    if not fx_pile.fits(o, kind):
        return None, [f"{fx_table.FX[kind][0]} ne va pas sur {o.name}"]
    i = fx.add(context, o, kind)
    if i is None:
        return None, [f"{o.name} a déjà {fx_table.SLOTS} effets"]
    lost, here = [], {q[0]: q for q in fx_table.FX[kind][3]}
    dit = fx_dosage_pose.recopie(o, i, kind, {k: v for k, (_t, v) in d["raw"].items()}, o.name != d["of"])
    lost += [dit] if dit else []
    here.update({q[0]: q for q in fx_dosage_lu.tous(kind, o, i)})
    for k, (t, v) in d["raw"].items():
        if k in fx_dosage_lu.TOUT:
            continue
        if t == "O":
            x = context.scene.objects.get(v)
            if x and fx_pile.able(o, kind, x):
                o[fx_pile.prop(i, k)] = x
            else:
                lost.append(f"{here[k][1] if k in here else k} : {v}")
        else:
            o[fx_pile.prop(i, k)] = fx_pile.cast(here[k], v) if k in here else v
    if kind in fx_table.GROUP and "groupe" not in d["raw"]:   # copié d'un projet d'avant : ses expressions lisent X par effect("Point")(1)
        del o[fx_pile.prop(i, "groupe")]
    if kind in fx_table.FINE and "qualite" not in d["raw"]:   # copié d'un projet d'avant : son flou reste le même
        o[fx_pile.prop(i, "qualite")] = 0.0
    fx_juste.ancien(o, i, d["raw"])
    if d["shape"]:
        fx_grains_vie.write(fx_grains_vie.tree(o, i), d["shape"]) if kind == "grains" else curves.points(o, i, d["shape"])
    if d["lut"] and not fx_lut.find(o, i, d["lut"]):
        lost.append(f"{here['fichier'][1]} : {d['raw']['fichier'][1]}")
    if d["nom"] and d["nom"] not in {fx_pile.title(o, n, x) for n, x, _on in fx_pile.stack(o) if n != i}:
        fx_pile.rename(o, i, d["nom"])
    fx.save(o, [[n, x, on if n != i else d["on"]] for n, x, on in fx_pile.stack(o)])      # reconstruit l'effet avec ses vrais réglages
    P = []
    for k, C in d["keys"].items():
        if k not in here:
            continue
        P.append(fx_pile.path(i, k))
        for c in C:
            presets._write(o, c, P[-1], frame, fps)
    if held["link"]:
        for q in here.values():
            if q[2] not in fx_table.FREE and (kind, q[0]) not in fx_table.STILL and (kind, q[0]) not in fx_table.CHOICE:
                e = _follow(o, fx_pile.path(i, q[0]), d["of"], fx_pile.path(d["i"], q[0]))
                if e:
                    lost.append(f"{q[1]} : {e}")
    else:
        for k, r in ((k, r) for k, r in d["drive"].items() if k in here):
            e = _redrive(o, fx_pile.path(i, k), r, d["of"], (d["i"], i))
            if e:
                lost.append(f"{here[k][1]} : {e}")
    if P:
        _show(o, P)
    return i, lost


def _target(context, o, d):
    """La même propriété sur ce calque. Pour un réglage d'effet : l'effet choisi, sinon le premier du même genre, sinon un nouveau"""
    if not d["fx"]:
        if d["p"] == LEVEL and "ak_db" not in o or d["p"] == OPA and o.type in {"CAMERA", "LIGHT"}:
            return None
        return d["p"]
    kind, key = d["fx"]
    S = [i for i, k, _on in fx_pile.stack(o) if k == kind]
    i = next((q[2] for q in chosen(context) if q[0] == "FX" and q[1] == o.name and q[2] in S), None) or next((s[0] for q in chosen(context) if q[0] == "PROP" and q[1] == o.name for s in [fx_pile.spec(o, q[2])] if s and s[0] in S), None)
    if i is None:
        i = S[0] if S else fx.add(context, o, kind) if fx_pile.fits(o, kind) else None
    return None if i is None else fx_pile.path(i, key)


def paste_prop(context, o, d, frame, fps):
    p, ci = _target(context, o, d), d["ci"]
    if p is None:
        return None, [f"{o.name} n'a pas cette propriété"]
    e = None
    if held["link"]:
        e = _follow(o, p, d["of"], d["p"], ci)
    else:
        if d["keys"]:
            have = {c["i"] for c in d["keys"]}
            for n in range(len(d["v"])) if ci is None and isinstance(d["v"], list) and not fx_pile.spec(o, p) else ():
                if n not in have:                       # un seul axe animé : les autres viennent avec leur valeur
                    _set(context, o, p, d["v"], n)
            for c in d["keys"]:
                presets._write(o, c, p, frame, fps)
                _light(o, p, c, frame, fps)
        elif d["v"] is not None:                        # « Copier l'expression seulement » n'emporte pas de valeur
            _set(context, o, p, d["v"], ci)
        if d["drive"]:
            e = _redrive(o, p, d["drive"], d["of"], None)
    _show(o, [p])
    return p, [e] if e else []


def paste(context):
    """Colle sur chaque calque sélectionné. Rend (nombre de calques servis, ce qui manque)"""
    from . import dossier
    t, s = T(), context.scene
    L = [o for o in t.picked_layers(context) if not o.hide_select and dossier.LOW not in o]
    if not L:
        return 0, ["Sélectionner d'abord un calque"]
    fps, n, lost, new = _fps(s), 0, [], []
    if held["link"] and held["scene"] != s.name:        # une expression ne lit que sa compo
        lost.append("les liens (ils ne marchent que dans une même compo ; valeurs et clés sont collées)")
    link, held["link"] = held["link"], held["link"] and held["scene"] == s.name
    t.drop_keys(context)
    for o in L:
        done = 0
        for d in held["L"]:
            if held["what"] == "FX":
                i, e = paste_fx(context, o, d, s.frame_current, fps)
                if i is not None:
                    new.append(("FX", o.name, i, d["kind"]))
            else:
                i, e = paste_prop(context, o, d, s.frame_current, fps)
                if i is not None:
                    new.append(("PROP", o.name, i, d["ci"]))
            lost += e
            done += i is not None
        n += bool(done)
    held["link"] = link
    if new:
        picked[:] = new
    s.frame_set(s.frame_current)
    t.redraw()
    return n, list(dict.fromkeys(lost))


def follow_layers(context, made):
    """Un calque collé avec les liens de propriété suit l'original : géométrie, opacité, réglages d'effets"""
    lost = []
    if held["scene"] != context.scene.name:
        return ["les liens : ils ne marchent que dans une même compo"]
    for o, of in made:
        x = bpy.data.objects.get(of)
        if x is None:
            continue
        for p in ["location", "scale", ROT, OPA, *fx_pile.paths(x)]:
            if p == OPA and "ak_opacite" not in x:
                continue
            e = _follow(o, p, of, p)
            if e:
                lost.append(e)
    return lost


def delete(context):
    """Suppr avec un effet choisi : c'est l'effet qui part, pas le calque"""
    L = [q for q in chosen(context) if q[0] == "FX"]
    for _w, n, i, _k in L:
        o = context.scene.objects[n]
        fx.save(o, [s for s in fx_pile.stack(o) if s[0] != i])
        fx.drop(o, i)
    clear()
    return bool(L)


def cut(context):
    """Couper : l'effet s'en va, la propriété perd ses clés en gardant sa valeur"""
    from .chrono import stopwatch
    if picked and picked[0][0] == "FX":
        delete(context)
        return
    for _w, n, p, ci in list(picked):
        o = context.scene.objects[n]
        if T().curves_for(o, p, ci):
            dims_lues.stopwatch(o, p, ci) if ci is not None and dims_lues.divided(o, p) else stopwatch(context, o, p)


# ---------------------------------------------------------------- le nom d'un effet dans le volet Effets
class AK_OT_fx_pick(bpy.types.Operator):
    """Choisir cet effet : Cmd+C le copie, Suppr l'enlève. Glisser : le ranger au-dessus ou au-dessous des autres. Maj : en choisir plusieurs. Double-clic : renommer"""
    bl_idname = "nemo_kit.fx_pick"
    bl_label = "Choisir l'effet"
    i: IntProperty(options={"HIDDEN"})

    def invoke(self, context, event):
        o = decor_objets.vise(context)
        if o is None:
            return {"CANCELLED"}
        now, me = time.monotonic(), (o.name, self.i)
        again = _last[1] == me and now - _last[0] < .4
        _last[:] = now, None if again else me
        if again:
            bpy.ops.nemo_kit.fx_rename("INVOKE_DEFAULT", i=self.i)
            return {"FINISHED"}
        pick_fx(o, self.i, event.shift or event.oskey or event.ctrl)
        T().redraw()
        context.area.tag_redraw()
        r = next((r for r in context.area.regions if r.x <= event.mouse_x < r.x + r.width and r.y <= event.mouse_y < r.y + r.height and r.type == "UI"), None)
        if r is None:
            return {"FINISHED"}
        self.box = r.x, r.y, r.width, r.height          # pendant le geste, Blender ne donne plus la bonne région
        context.window_manager.modal_handler_add(self)  # sous la souris, le bouton de Blender garderait Cmd+C pour lui
        return {"RUNNING_MODAL"}

    def execute(self, context):
        pick_fx(decor_objets.vise(context), self.i)
        return {"FINISHED"}

    def modal(self, context, event):
        (x, y, w, h), k = self.box, event.type
        if k in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            if not (x <= event.mouse_x < x + w and y <= event.mouse_y < y + h):
                return {"FINISHED", "PASS_THROUGH"}
            return {"PASS_THROUGH"}
        if event.value == "PRESS" and k in {"C", "X", "V", "D"} and (event.oskey or event.ctrl) and not (k == "D" and event.shift):
            if k == "D":                                # le bouton sous la souris garderait aussi Cmd+D pour lui
                bpy.ops.nemo_kit.duplicate("EXEC_DEFAULT", True)
                context.area.tag_redraw()
                return {"FINISHED"}
            do = "LINK" if k == "C" and event.alt else {"C": "COPY", "X": "CUT", "V": "PASTE"}[k]
            if bpy.ops.nemo_kit.press.poll():
                bpy.ops.nemo_kit.press("EXEC_DEFAULT", True, do=do)
            context.area.tag_redraw()
            return {"RUNNING_MODAL"} if k == "C" else {"FINISHED"}
        if event.value == "PRESS" and k in {"DEL", "BACK_SPACE"} and picked:
            bpy.ops.nemo_kit.fx_drop("EXEC_DEFAULT", True)
            return {"FINISHED"}
        if k in {"LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE"} and event.value == "PRESS" or k == "ESC" or k == "WINDOW_DEACTIVATE":
            return {"FINISHED", "PASS_THROUGH"}
        return {"PASS_THROUGH"}


class AK_OT_fx_forget(bpy.types.Operator):
    "Un clic dans la compo oublie l'effet ou la propriété choisie, sans rien prendre au clic"
    bl_idname = "nemo_kit.fx_forget"
    bl_label = "Oublier l'effet choisi"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if picked or masque_vif.encore():
            clear()
            T().redraw()
        return {"PASS_THROUGH"}


class AK_OT_fx_drop(bpy.types.Operator):
    "Supprimer les effets choisis"
    bl_idname = "nemo_kit.fx_drop"
    bl_label = "Supprimer l'effet"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        if not delete(context):
            return {"CANCELLED"}
        T().redraw()
        return {"FINISHED"}


class AK_OT_fx_rename(bpy.types.Operator):
    "Renommer l'effet. Les expressions l'appellent par ce nom"
    bl_idname = "nemo_kit.fx_rename"
    bl_label = "Renommer l'effet"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(options={"HIDDEN"})
    name: bpy.props.StringProperty(name="Nom")

    def invoke(self, context, event):
        o = decor_objets.vise(context)
        self.name = next((fx_pile.title(o, n, k) for n, k, _on in fx_pile.stack(o) if n == self.i), "")
        return context.window_manager.invoke_props_dialog(self, width=280)

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(self, "name", text="")

    def execute(self, context):
        fx_pile.rename(decor_objets.vise(context), self.i, self.name)
        return {"FINISHED"}


class AK_MT_fx_row(bpy.types.Menu):
    bl_label = "Effet"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        lines(l)
        q = next((q for q in picked if q[0] == "FX"), None)
        l.separator()
        if q:
            for do, text, icon in (("UP", "Monter", "TRIA_UP"), ("DOWN", "Descendre", "TRIA_DOWN"), ("RESET", "Réinitialiser", "LOOP_BACK")):
                b = l.operator("nemo_kit.fx_edit", text=text, icon=icon)
                b.do, b.i = do, q[2]
            l.operator("nemo_kit.fx_rename", text="Renommer…").i = q[2]
            for f in de_plus:
                f(l, context.scene.objects.get(q[1]), q[2], q[3])
        l.operator("nemo_kit.fx_drop", text="Supprimer")


def lines(l):
    """Copier, coller : les lignes communes aux menus du clic droit"""
    for do, text in (("COPY", "Copier"), ("LINK", "Copier avec les liens de propriété"), ("PASTE", "Coller")):
        l.operator("nemo_kit.press", text=text).do = do


classes = (AK_OT_fx_pick, AK_OT_fx_forget, AK_OT_fx_drop, AK_OT_fx_rename, AK_MT_fx_row)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    clear()
    held.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
