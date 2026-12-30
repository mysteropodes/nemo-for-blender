"""Ce que l'effet Écriture demande au calque : la partition du texte et ses lettres découpées, rangées dans un maillage caché. Les nœuds ne font que le lire : le projet s'écrit et se rend sans Nemo Kit"""
import json
import re
import numpy as np
from . import ecrire, ecrire_table as t, lettres, objet_cache, source_text, text_noeuds
from .ecrire_glyphe import cut, known_as
from .ecrire_reperes import drawn
from .fx_pile import prop, stack

KEY, TAG, SIG = "ak_ecriture", "AK Écriture · ", "ak_ecrite"


def mine(o):
    """Le numéro de l'effet qui compte : le premier allumé"""
    return next((i for i, k, on in stack(o) if k == t.KIND and on), None) if o.type == "FONT" else None


def value(o, i, key):
    return float(o.get(prop(i, key), t.START[key]))


# ---------------------------------------------------------------- la partition
def faces(o):
    """[(police, taille)] de chaque caractère"""
    d = o.data
    if not lettres.on(o):
        return [(d.font, 1.0)] * len(d.body)
    code, L, more = lettres.table(o)
    K = [lettres.NU, *L]
    out = []
    for n in range(len(d.body)):
        k = int(code[2 * n:2 * n + 2] or 0)
        _c, z, f, _x = K[k] if k < len(K) else K[0]
        out.append((f or d.font, z / 100))
    return out


def tracks(body, how):
    """Les suites de caractères qui s'écrivent en même temps que les autres suites"""
    if how == t.LETTRES:
        return [range(len(body))]
    if how == t.ENSEMBLE:
        return [[n] for n in range(len(body))]
    return [range(*q.span()) for q in re.finditer(r"\S+" if how == t.MOTS else r"[^\n]+", body)]


def score(o, i, long_):
    """→ (départ, durée) de chaque caractère, sur 1, et la longueur totale à écrire. long_ : ce qu'il faut de plume à chacun"""
    a, d, over, end = np.zeros(len(long_)), np.zeros(len(long_)), value(o, i, "suite") * .01, 1e-6
    lift = value(o, i, "pause") * .01
    for run in tracks(o.data.body, int(value(o, i, "ordre"))):
        at = 0.0
        for n in run:
            if long_[n] <= 0:                           # une espace : la main avance
                at += lift * .5
                continue
            a[n], d[n] = at, long_[n]
            end = max(end, at + long_[n])
            at += (long_[n] + lift) * (1 - over)
    return a / end, d / end, end


# ---------------------------------------------------------------- le maillage caché
def sign(o, i):
    d = o.data
    return json.dumps([2, lettres.montre(o), known_as(d.font), [(known_as(f), z) for f, z in faces(o)] if lettres.on(o) else 0, [value(o, i, k) for k in t.FIXED], len(source_text.texts(o))], ensure_ascii=False)


def fill(o, i):
    """Prépare le maillage si le texte, une police ou un réglage a changé → (l'objet caché, nombre de lettres différentes, quelque chose a changé)"""
    h, s = objet_cache.holder(o, KEY, TAG), sign(o, i)
    if h.get(SIG) == s and len(h.data.vertices):
        return h, int(h.get("ak_nb", 0)), False
    F, body = faces(o), lettres.montre(o)
    want = {(known_as(f), c): (f, c) for (f, _z), c in zip(F, body) if not c.isspace()}
    for more in source_text.texts(o):                   # un texte à clés : toutes ses lettres sont là d'avance
        want.update({(known_as(o.data.font), c): (o.data.font, c) for c in more if not c.isspace()})
    cuts = {k: q for k, (f, c) in sorted(want.items()) if (q := cut(f, c))}
    rank = {k: n for n, k in enumerate(cuts)}
    lift, marks = value(o, i, "pause") * .01, value(o, i, "reperes") > .5
    full = {k: q["length"] + lift * (q["count"] - 1) for k, q in cuts.items()}
    who = [(known_as(f), c) for (f, _z), c in zip(F, body)]
    a, d, _end = score(o, i, [full.get(k, 0.0) * z for k, (_f, z) in zip(who, F)])
    _write(h.data, [cuts[k] for k in cuts], lift, marks, (a, d, [rank.get(k, -1) for k in who], [full.get(k, 1.0) for k in who]))
    h[SIG], h["ak_nb"] = s, len(cuts)
    return h, len(cuts), True


def _write(me, cuts, lift, marks, table):
    n = len(table[0])
    V, F = [np.zeros((n, 3))], []
    P = {ecrire.TIME: [np.zeros(n)], ecrire.FTIME: [np.zeros(n)], ecrire.FROM: [np.zeros((n, 2))], ecrire.TINT: [np.zeros((n, 4))]}
    G, S, at = [], [], n
    for g, q in enumerate(cuts):
        for key, v in ((ecrire.TIME, q["T"] + lift * q["K"]), (ecrire.FTIME, q["TA"] + lift * q["K"]), (ecrire.FROM, q["A"] - q["V"]), (ecrire.TINT, np.zeros((len(q["V"]), 4)))):
            P[key].append(v)
        V.append(np.pad(q["V"], ((0, 0), (0, 1))))
        F += [[at + p for p in f] for f in q["F"]]
        G.append(np.full(len(q["F"]), g))
        S.append(q["T0"] + lift * q["KF"])
        at += len(q["V"])
    for g, q in enumerate(cuts if marks else (), len(cuts)):
        v, f, c = drawn(q)
        for key, z in ((ecrire.TIME, np.zeros(len(v))), (ecrire.FTIME, np.zeros(len(v))), (ecrire.FROM, np.zeros((len(v), 2))), (ecrire.TINT, c)):
            P[key].append(z)
        V.append(v)
        F += [[at + p for p in L] for L in f]
        G.append(np.full(len(f), g))
        S.append(np.zeros(len(f)))
        at += len(v)
    _mesh(me, V, F)
    for key, L in P.items():
        L = np.concatenate(L)
        if key == ecrire.FROM:
            L = np.pad(L, ((0, 0), (0, 1)))
        _attr(me, key, "FLOAT_COLOR" if key == ecrire.TINT else "FLOAT_VECTOR" if key == ecrire.FROM else "FLOAT", "POINT", L)
    _attr(me, ecrire.GROUP, "INT", "FACE", np.concatenate(G) if G else [])
    _attr(me, ecrire.SLICE, "FLOAT", "FACE", np.concatenate(S) if S else [])
    for key, v, kind in zip((ecrire.START, ecrire.LAST, ecrire.GLYPH, ecrire.LONG), table, ("FLOAT", "FLOAT", "INT", "FLOAT")):
        _attr(me, key, kind, "POINT", np.concatenate([v, np.zeros(at - n)]))


def _mesh(me, V, F):
    V = np.concatenate(V)
    size = np.array([len(f) for f in F], np.int32)
    me.clear_geometry()
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    if len(F):
        me.loops.add(int(size.sum()))
        me.loops.foreach_set("vertex_index", np.array([p for f in F for p in f], np.int32))
        me.polygons.add(len(F))
        me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(size)[:-1]]).astype(np.int32))
    me.update(calc_edges=True)


def _attr(me, name, kind, domain, v):
    q = me.attributes.new(name, kind, domain)
    v = np.asarray(v, np.int32 if kind == "INT" else np.float32)
    if len(q.data):
        q.data.foreach_set({"FLOAT_VECTOR": "vector", "FLOAT_COLOR": "color"}.get(kind, "value"), v.ravel())


# ---------------------------------------------------------------- pose sur le calque
def pose(o, add):
    """Le modificateur, une fois les lettres en place ; add vient de text_range.build"""
    from .fx_noeuds import drive
    i = mine(o)
    if i is None:
        return
    m, ids = add(ecrire.NAME, ecrire.tree())
    for key, name in (("fin", ecrire.DONE), ("doux", ecrire.SOFT)):
        drive(o, m, ids[name], prop(i, key))


def follow(o):
    """Le texte ou un réglage a changé : la partition suit. Vrai si quelque chose a bougé"""
    m, i = o.modifiers.get(ecrire.NAME), mine(o)
    if m is None or m.node_group is None or i is None:
        return False
    h, count, moved = fill(o, i)
    I = text_noeuds.inputs(m)
    for k, v in ((ecrire.PACK, h), (ecrire.SIZE, o.data.size), (ecrire.MARKS, value(o, i, "reperes")), (ecrire.COUNT, count)):
        was = I[k].value
        if (abs(was - v) > 1e-6) if isinstance(v, float) else was != v:
            I[k].value, moved = v, True
    return moved
