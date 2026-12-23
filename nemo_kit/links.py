"""Pickwhip entre propriétés et expressions tapées, écrites comme dans After (pixels, %, degrés) et posées en pilotes Blender."""
import json
import re
import bpy
from bpy.props import IntProperty, StringProperty
from . import anchor, expr, exprs, fx, js, units
from .units import OPA, ROT, T

WORDS = {"valeur", "frame", "sin", "cos", "tan", "abs", "min", "max", "pow", "sqrt", "pi", "floor", "ceil", "round", "exp", "log", "atan2", "fmod",
         "lerp", "clamp", "smoothstep", "if", "else", "and", "or", "not"}


def notes(o):
    try:
        return json.loads(o.get("ak_links", "{}"))
    except ValueError:
        return {}


def parts(o, p, ci=None):
    """Composantes touchées ; None pour une propriété simple"""
    if ci is not None:
        return [ci]
    if units.ae(o, p) or p == anchor.PATH:
        return units.comps(o, p)
    v = o.path_resolve(p)
    return list(range(len(v))) if hasattr(v, "__len__") and not isinstance(v, str) else [None]


def scale(o, p, i):
    """(a, b) tels que valeur affichée = a × valeur Blender + b"""
    if p == anchor.PATH:
        return 1.0, -anchor.zero(o)[i]
    if not units.ae(o, p):
        return 1.0, 0.0
    b = units.to_ae(o, p, i, 0.0)
    return units.to_ae(o, p, i, 1.0) - b, b


def drivers(o, p):
    ad = o.animation_data
    return [d for d in ad.drivers if d.data_path == p and d.driver.expression != "frame"] if ad else []


def source(o, p):
    for d in drivers(o, p):
        for v in d.driver.variables:
            return v.targets[0].id
    return None


def shown(o, p):
    """Texte de l'expression, tel qu'il s'affiche dans la timeline"""
    r = exprs.rec(o, p)
    if r:
        L = [q.strip() for q in r["t"].strip().splitlines() if q.strip()]
        s = (L[-1] if len(L) < 2 or len(L[0]) < 4 else L[0]) + ("  …" if len(L) > 1 else "") if L else ""
        s = s if len(s) < 90 else s[:88] + "…"
        return ("⚠ " + (f"ligne {r['line']} : " if r.get("line") else "") + r["err"] + "   " if r.get("err") else "" if r["on"] else "(éteinte) ") + s
    n = notes(o).get(p)
    if n and drivers(o, p):
        s, src = n["text"], source(o, p)
        return f"{s}   ← {src.name} : {fx.label(src, n['src'])}" if src and n.get("src") else s
    fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    for fc in T().curves_for(o, p):
        for m in fc.modifiers:
            if m.type == "CYCLES":
                return 'loopOut("%s")' % {"REPEAT": "cycle", "MIRROR": "pingpong"}.get(m.mode_after, "offset")
            if m.type == "NOISE":
                unit = {"location": .01, "scale": .01, ROT: .0174533}.get(p, 1.0)
                return f"wiggle({fps / m.scale:.3g}, {m.strength / unit / 2:.3g})"
    return ""


def clean(text):
    """Accepte l'écriture d'After : Math.sin(time), value, point-virgule final"""
    s = text.strip().rstrip(";").replace("Math.", "").replace("PI", "pi")
    s = re.sub(r"\bvalue\b", "valeur", s)
    return re.sub(r"\b(time|temps)\b", "time", s)


def split(s):
    """[x, y] : une expression par composante"""
    if not (s.startswith("[") and s.endswith("]")):
        return None
    out, depth, cur = [], 0, ""
    for c in s[1:-1]:
        depth += (c in "([") - (c in ")]")
        if c == "," and not depth:
            out.append(cur)
            cur = ""
        else:
            cur += c
    return out + [cur]


def loops(o, p, src, sp):
    """La source dépend-elle déjà de la destination ?"""
    seen, todo = set(), [(src, sp)]
    while todo:
        q = todo.pop()
        if q == (o, p):
            return True
        if q in seen:
            continue
        seen.add(q)
        todo += [(v.targets[0].id, notes(q[0]).get(q[1], {}).get("src", q[1])) for d in drivers(*q) for v in d.driver.variables]
    return False


def put(o, p, ci, text, src=None, sp=None, sci=None):
    """Pose l'expression. Rend un message d'erreur, ou rien."""
    from .index import PATH
    if p == PATH:
        return "L'Index ne se relie pas à une autre propriété : ses clés, ou une expression JavaScript, donnent le numéro"
    t, s = T(), clean(text)
    m = re.fullmatch(r"wiggle\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", s)
    k = re.fullmatch(r"loopOut\(\s*[\"']?(cycle|pingpong|offset)?[\"']?\s*\)", s)
    if m or k:
        remove(o, p)
        need(o, p)
        t.pick(bpy.context, [o])
        if m:
            bpy.ops.nemo_kit.expression("EXEC_DEFAULT", kind="WIGGLE", path=p, freq=float(m[1]), amp=float(m[2]))
        elif {"CANCELLED"} == bpy.ops.nemo_kit.expression("EXEC_DEFAULT", kind=(k[1] or "cycle").upper(), path=p):
            return "Il faut au moins deux clés sur cette propriété"
        return
    bad = {w for w in re.findall(r"[A-Za-z_À-ÿ]\w*", s)} - WORDS - {"time"}
    if not s or bad:
        return f"Je ne connais pas : {', '.join(sorted(bad))}" if bad else "Expression vide"
    if src is None and t.curves_for(o, p) and "valeur" in s:
        return "Cette propriété a des clés : relie-la d'abord à une autre avec le pickwhip"
    if src is not None and loops(o, p, src, sp):
        return "Lien refusé : il créerait une boucle"
    need(o, p)
    if src is not None:
        need(src, sp)
    fps, each, mine = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base, split(s), parts(o, p, ci)
    if each and len(each) < len(mine):
        return f"Il faut {len(mine)} valeurs entre crochets"
    have = parts(src, sp, sci) if src is not None else mine
    v = o.path_resolve(p)
    now = {i: (v if i is None else v[i]) for i in mine}
    build = []
    for n, i in enumerate(mine):
        e, a, b, used = (each[n] if each else s), *scale(o, p, i), {}

        def name(j):
            """Valeur affichée de la composante j de la source, ou de la propriété elle-même"""
            if src is None:
                q = mine[min(j, len(mine) - 1)]
                x, y = scale(o, p, q)
                return f"({now[q] * x + y:.5g})"
            q = have[min(j, len(have) - 1)]
            used[f"v{j}"] = f"{sp}[{q}]" if q is not None else sp
            x, y = scale(src, sp, q)
            if sp == "location" and q is not None and q < 2:              # une trajectoire courbe s'ajoute à la Position
                used[f"w{j}"] = f"delta_location[{q}]"
                return f"((v{j}+w{j})*{x:.6g}+{y:.6g})"
            return f"v{j}" if (x, y) == (1, 0) else f"(v{j}*{x:.6g}+{y:.6g})"
        e = re.sub(r"\bvaleur\s*\[\s*(\d)\s*\]", lambda q: name(int(q[1])), e)
        e = re.sub(r"\bvaleur\b", lambda q: name(n if i is not None or len(have) == 1 else 0), e)
        e = re.sub(r"\btime\b", f"(frame/{fps:.6g})", e)
        e = e if (a, b) == (1, 0) else f"(({e})-({b:.6g}))/({a:.6g})"
        if len(e) > 250:
            return "Expression trop longue pour Blender"
        try:
            compile(e, "expression", "eval")
        except SyntaxError:
            return "Expression mal écrite"
        build.append((i, e, used))
    remove(o, p, keep=False)
    for i, e, used in build:
        d = (o.driver_add(p) if i is None else o.driver_add(p, i)).driver
        d.type = "SCRIPTED"
        for nm, q in used.items():
            x = d.variables.new()
            x.name = nm
            x.targets[0].id, x.targets[0].data_path = src, q
        d.expression = e
    n = notes(o)
    n[p] = {"text": text.strip(), "src": sp, "ci": ci, "sci": sci}
    o["ak_links"] = json.dumps(n)
    o.update_tag()


def need(o, p):
    """Propriétés qui n'existent qu'une fois demandées"""
    if p == OPA:
        T().prepare_opacity(o)
    elif p == anchor.PATH:
        anchor.ensure(o)


def remove(o, p, keep=True):
    """Retire l'expression en gardant la valeur du moment"""
    if drivers(o, p) and not exprs.rec(o, p):
        v = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).path_resolve(p) if keep else None
        v = v.copy() if hasattr(v, "copy") else v
        o.driver_remove(p)
        if keep:
            try:
                setattr(o, p, v)
            except (AttributeError, TypeError):
                o[p[2:-2]] = v
    exprs.remove(o, p)
    n = notes(o)
    if n.pop(p, None):
        o["ak_links"] = json.dumps(n)
    for fc in T().curves_for(o, p):
        for m in [m for m in fc.modifiers if m.type in expr.MINE]:
            fc.modifiers.remove(m)
    if p == anchor.PATH and keep:
        anchor.rest(o)
    o.update_tag()


class AK_OT_expr_text(bpy.types.Operator):
    "Taper une expression sur la propriété : valeur + 50, wiggle(2, 30), loopOut(\"cycle\"), 960 + sin(time*3)*200"
    bl_idname = "nemo_kit.expr_text"
    bl_label = "Expression"
    bl_options = {"REGISTER", "UNDO"}
    path: StringProperty(options={"HIDDEN"})
    ci: IntProperty(default=-1, options={"HIDDEN"})
    text: StringProperty(name="", description="valeur, time, frame, sin, cos, abs, min, max, clamp, wiggle(2, 30), loopOut(\"cycle\")")

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.object is not None

    def invoke(self, context, event):
        o = context.object
        self.path = self.path or context.window_manager.ak_expr_path or "location"
        n, r = notes(o).get(self.path), exprs.rec(o, self.path)
        if r and "\n" in r["t"].strip():
            return bpy.ops.nemo_kit.expr_editor("INVOKE_DEFAULT", path=self.path)
        self.text = r["t"].strip() if r else n["text"] if n else shown(o, self.path) or "value"
        return context.window_manager.invoke_props_dialog(self, width=460, title=f"Expression : {fx.label(context.object, self.path)}", confirm_text="Appliquer")

    def draw(self, context):
        c = self.layout.column()
        c.activate_init = True
        c.prop(self, "text", text="")
        c.label(text="value + [50, 0]     wiggle(2, 30)     loopOut(\"cycle\")     thisComp.layer(\"Titre\").transform.position", translate=False)
        r = c.row()
        r.alignment = "RIGHT"
        r.operator("nemo_kit.expr_editor", text="Ouvrir le grand éditeur", icon="WORDWRAP_ON").path = self.path

    def execute(self, context):
        o = context.object
        n = notes(o).get(self.path) or {}
        src = source(o, self.path)
        if not self.text.strip():
            remove(o, self.path)
            err = None
        elif js.available() and not (src and re.search(r"\bvaleur\b", self.text)):
            err = exprs.put(o, self.path, self.text)
        elif js.available() and src and put(o, self.path, None if self.ci < 0 else self.ci, self.text, src, n.get("src"), n.get("sci")):
            src_ref = exprs.ref(src, n.get("src"), n.get("sci"))        # trop riche pour un lien simple : la même chose, en After
            remove(o, self.path)
            err = exprs.put(o, self.path, re.sub(r"\bvaleur\b", lambda _m: src_ref or "value", self.text))
        elif js.available() and src:
            err = None
        else:
            err = put(o, self.path, None if self.ci < 0 else self.ci, self.text, src, n.get("src") if src else None, n.get("sci") if src else None)
        T().redraw()
        if err:
            self.report({"WARNING"}, err)
            return {"CANCELLED"}
        return {"FINISHED"}


def whip(op, context, o, p, ci, target):
    """Fin du pickwhip : la propriété suit celle qu'on a visée"""
    q, sp, _y0, _y1, sci = target
    if (q, sp) == (o, p):
        return
    err = put(o, p, ci, "valeur", q, sp, sci)
    op.report({"WARNING"} if err else {"INFO"}, err or f"{fx.label(o, p)} suit {q.name} : {fx.label(q, sp)}")


def register():
    bpy.utils.register_class(AK_OT_expr_text)


def unregister():
    bpy.utils.unregister_class(AK_OT_expr_text)
