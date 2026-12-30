"""Préréglages d'animation : les effets, les clés et les expressions d'un calque, gardés dans un fichier et reposés sur un autre.
Les temps sont en secondes. Position et rotation se reposent par rapport au calque, l'échelle en proportion."""
import json
import os
import re
import bpy
from . import anchor, anciens_mots, ancre, curves, expr_commandes, expr_notes, expr_valeurs, fx, fx_dosage_lu, fx_dosage_pose, fx_grains_vie, fx_pile, fx_table, rangement
from .reperes import OPA, ROT, T

ADD = {"location", ROT, "delta_location"}
FXKEY = re.compile(r'\["fx(\d+)_(.+)"\]$')


def folder():
    return rangement.dossier("prereglages")


# ---------------------------------------------------------------- lire et poser
def _keys(o, path, start, fps, picked=False):
    for fc in T().curves_for(o, path):
        K = [[(k.co.x - start) / fps, k.co.y, k.interpolation, k.easing, k.handle_left_type, (k.handle_left.x - k.co.x) / fps, k.handle_left.y - k.co.y, k.handle_right_type,
              (k.handle_right.x - k.co.x) / fps, k.handle_right.y - k.co.y, k.back, k.amplitude, k.period, k.type] for k in fc.keyframe_points if not picked or k.select_control_point]
        if K:
            yield {"p": path, "i": fc.array_index, "k": K, "m": [[m.type, m.mode_before, m.mode_after] for m in fc.modifiers if m.type == "CYCLES"]}


def moving(o, what="ANIM"):
    """Ce qui bouge sur ce calque → (les réglages animés, l'image de la première clé ou None)"""
    only = what == "CLES"
    paths = [p for p in dict.fromkeys(fc.data_path for fc in T().curves_of(o) if not fc.data_path.startswith("pose")) if what != "EFFETS" or FXKEY.match(p)]
    return paths, min((k.co.x for p in paths for fc in T().curves_for(o, p) for k in fc.keyframe_points if not only or k.select_control_point), default=None)


def read(o, rest="LAST", what="ANIM"):
    """Ce qui est animé ou posé sur le calque. rest : la clé qui correspond à la place normale du calque, FIRST, LAST, ou NONE pour des valeurs exactes.
    what : ANIM tout, EFFETS les effets et leur animation, CLES les clés choisies seulement"""
    s = bpy.context.scene
    fps = s.render.fps / s.render.fps_base
    only = what == "CLES"
    paths, start = moving(o, what)
    start, cles = s.frame_current if start is None else start, []
    for p in paths:
        for c in _keys(o, p, start, fps, only):
            v = c["k"][0 if rest == "FIRST" else -1][1]
            c["r"], c["mode"] = v, "SET" if rest == "NONE" else "ADD" if p in ADD else "MUL" if p == "scale" and abs(v) > 1e-6 else "SET"
            cles.append(c)
    E = {} if only else {p: r["t"] for p, r in expr_notes.recs(o).items() if r.get("on") and (what != "EFFETS" or FXKEY.match(p))}
    on_fx = {int(m[1]) for c in cles if (m := FXKEY.match(c["p"]))}      # des clés d'un effet : l'effet vient avec
    st = [q for q in fx_pile.stack(o) if (q[1] != "texte" or o.type == "FONT") and (not only or q[0] in on_fx)]
    F = [{"n": i, "sorte": k, "actif": on, "nom": o.get("ak_fxn", {}).get(str(i), ""), "vise": int(o.get(f"fx{i}_vise", 0)),
          "courbes": curves.points(o, i) if k == "curves" else fx_grains_vie.read(o, i) if k == "grains" else None,
          "v": fx_dosage_lu.valeurs(o, i) | {q[0]: expr_valeurs.flat(o[fx_pile.prop(i, q[0])]) for q in fx_dosage_lu.tous(k, o, i) if q[2] != fx_table.L and fx_pile.prop(i, q[0]) in o and fx_pile.path(i, q[0]) not in E}} for i, k, on in st]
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
        if e.get("vise"):
            o[f"fx{i}_vise"] = e["vise"]
        if e.get("courbes"):
            fx_grains_vie.write(fx_grains_vie.tree(o, i), e["courbes"]) if k == "grains" else curves.points(o, i, e["courbes"])
        for q in sorted(fx_table.FX[k][3], key=lambda q: q[2] != fx_table.S):      # la liste des éléments avant le choix, qui s'y limite
            if q[0] in e["v"]:
                fx.set_param(o, i, q, e["v"][q[0]])
        dit = fx_dosage_pose.recopie(o, i, k, e["v"], True)
        lost += [dit] if dit else []
        if e.get("nom") and e["nom"] not in {fx_pile.title(o, n, x) for n, x, _on in fx_pile.stack(o) if n != i}:
            fx_pile.rename(o, i, e["nom"])
        if not e.get("actif", True):
            fx.save(o, [[n, x, on and n != i] for n, x, on in fx_pile.stack(o)])

    def to(p):
        m = FXKEY.match(p)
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
    op = lambda a, b, t=.5, o=False: _k(OPA, 0, "SET", (0, 100 * a), (t, 100 * b), out=o)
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
    """Mes préréglages : « Dossier/Nom », sans l'extension"""
    out, top = [], folder()
    for d, D, F in os.walk(top):
        D[:] = [n for n in D if n[0] != "."]
        home = os.path.relpath(d, top).replace(os.sep, "/")
        out += [("" if home == "." else home + "/") + f[:-5] for f in F if f.endswith(".json") and f[0] != "."]
    return sorted(out, key=str.lower)


def path(key, end=".json"):
    return os.path.join(folder(), *key.split("/")) + end


def get(name, group=""):
    if group:
        return _shelf()[group][name]
    with open(path(name), encoding="utf-8") as f:
        return sound(json.loads(anciens_mots.words(f.read())))      # un préréglage d'avant la 0.7, ou reçu de quelqu'un


def sound(d):
    """Ce préréglage, s'il a bien la forme d'un préréglage. ValueError sinon"""
    many = d.get("calques", [d]) if isinstance(d, dict) else None
    if not isinstance(many, list) or not all(isinstance(q, dict) and isinstance(q.get("cles", []), list) and isinstance(q.get("effets", []), list) and isinstance(q.get("expressions", {}), dict) for q in many):
        raise ValueError("Préréglage illisible")
    return d
