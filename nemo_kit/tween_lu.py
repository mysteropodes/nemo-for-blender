"""Les intervalles d'un dessin : ce qui en est rangé sur le calque, et comment le relire"""
import json
import zlib
import bpy
import numpy as np
from functools import lru_cache
from . import anim2d, liens

AUTO, CURVE, ARC, SIG, OWN, PTS = "ak_auto", "ak_curve", "ak_arc", "ak_sig", "ak_own", "ak_points"
BOOK = "ak_courbes"                                    # courbes à plusieurs points, rangées dans le dessin ; le trait n'en porte que le numéro
KIND = {PTS: "INT", AUTO: "INT", CURVE: "FLOAT_COLOR", ARC: "FLOAT", SIG: "INT", OWN: "INT"}
SOFT = (.65, 0.0, .35, 1.0)


# ---------------------------------------------------------------- réglages d'un intervalle
def at(o, k):
    """Les dessins du calque à l'image clé k, un par sous-calque"""
    return [f.drawing for lay in o.data.layers for f in lay.frames if f.frame_number == k and f.drawing]


def get(dr, name):
    a = dr.attributes.get(name)
    if a is None or not len(a.data) or a.domain != "CURVE":
        return None
    f, w, typ = anim2d.FIELD[a.data_type]
    v = np.empty(len(a.data) * w, typ)
    a.data.foreach_get(f, v)
    return v.reshape(-1, w)


def put(dr, name, v):
    n = len(dr.strokes)
    if not n:
        return
    a = dr.attributes.get(name) or dr.attributes.new(name, KIND[name], "CURVE")
    f, w, typ = anim2d.FIELD[KIND[name]]
    a.data.foreach_set(f, np.tile(np.asarray(v, typ).reshape(1, w), (n, 1)).ravel())


def read(o, k):
    """{pas (0 : pas d'intervalle), direct, courbe, arc, empreinte}"""
    out = {"step": 0, "live": False, "curve": SOFT, "arc": 0.0, "sig": 0, "pts": None}
    r = liens.notes(o.data).get(k)
    if r:                                               # dessin lié : ses réglages sont ceux de cette image
        q = r["q"]
        return {**out, **q, "curve": tuple(q["curve"]), "pts": tuple(map(tuple, q["pts"])) if q["pts"] else None}
    for dr in at(o, k):
        v = get(dr, AUTO)
        if v is None or not v.any():
            continue
        i = int(np.flatnonzero(v[:, 0])[0])             # un trait ajouté depuis n'a pas encore les réglages
        n = int(v[i, 0])
        c, a, s = get(dr, CURVE), get(dr, ARC), get(dr, SIG)
        out.update(step=abs(n), live=n > 0, curve=tuple(round(float(x), 4) for x in c[i]) if c is not None and c[i].any() else SOFT, arc=float(a[i, 0]) if a is not None else 0.0, sig=int(s[i, 0]) if s is not None else 0)
        n = get(dr, PTS)
        out["pts"] = book(o, int(n[i, 0])) if n is not None and n[i, 0] else None
        break
    return out


_shelf = lru_cache(16)(json.loads)                      # relu à chaque dessin de la timeline


def book(o, n):
    """La courbe numéro n ; un dessin collé d'un autre calque amène la sienne"""
    for d in [o.data, *bpy.data.grease_pencils]:
        P = _shelf(d.get(BOOK, "{}")).get(str(n))
        if P:
            return tuple(tuple(p) for p in P)
    return None


def shelve(o, P):
    if not P:
        return 0
    n = zlib.crc32(repr(P).encode()) & 0x7FFFFFFF or 1
    B = json.loads(o.data.get(BOOK, "{}"))
    if str(n) not in B:
        o.data[BOOK] = json.dumps({**B, str(n): P})
    return n


def write(o, k, q, suit=None):
    """suit : l'intervalle à reprendre (liens.SAME, liens.BACK), "" pour n'en suivre aucun, rien pour ne pas y toucher"""
    r = liens.notes(o.data).get(k)
    if r or suit or k in liens.groups(o):
        liens.note(o.data, {k: {"q": {"step": int(q["step"]), "live": bool(q["live"]), "curve": [round(float(v), 4) for v in q["curve"]], "arc": round(float(q["arc"]), 6), "sig": int(q["sig"]), "pts": q.get("pts")},
                                "suit": (r or {}).get("suit", "") if suit is None else suit}})
        return
    n = shelve(o, q.get("pts"))
    for dr in at(o, k):
        if n or get(dr, PTS) is not None:
            put(dr, PTS, n)
        for name, v in ((AUTO, q["step"] if q["live"] else -q["step"]), (CURVE, q["curve"]), (ARC, q["arc"]), (SIG, q["sig"])):
            put(dr, name, v)


def spans(o):
    """[(clé, clé suivante ou rien, [intermédiaires])]"""
    ks = anim2d.keys(o)
    real = [k for k, v in ks.items() if v != "TWEEN"]
    return [(k, e, [f for f, v in ks.items() if v == "TWEEN" and k < f and (e is None or f < e)]) for k, e in zip(real, real[1:] + [None])], ks
