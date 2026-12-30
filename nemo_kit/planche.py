"""La planche : les dessins clés d'un calque, ou d'une compo posée, vus comme un jeu de cartes. On en pose un à l'image courante, ici ou sur un autre calque.
Un dessin remplacé qui n'est plus nulle part est mis de côté avec son calque, au lieu de disparaître. Un nom donné à un dessin est écrit dans ses traits : il le suit partout."""
import json
import zlib
import bpy
import numpy as np
from . import anim2d, bucket, couleur, dossier, dossiers_lus, exprs, feuille_numeros, folder_time, liens, paint, temps_lecture, tween, tween_lu
from .comp_lu import comp_of
from .reperes import T

ASIDE, NAMES, NAME = "ak_cote", "ak_noms_dessins", "planche_nom"      # sur le calque : ses dessins mis de côté, le carnet des noms ; sur le trait : le numéro du nom
SEEN = ("position", "radius", "opacity", "vertex_color", "fill_color", "fill_opacity", "fill_id", "material_index", "cyclic", "hide_stroke")


class Card:                                             # un dessin de la planche. frames : les images clés où il est posé ; vide, il est mis de côté, au rang aside
    def __init__(self, sign, frames, aside=None, name=""):
        self.sign, self.frames, self.aside, self.name = sign, frames, aside, name
        self.look, self.shapes = sign, ()

    @property
    def id(self):
        return str(self.sign)


# ---------------------------------------------------------------- lire un dessin
def sign(drs, seed=0):
    """L'empreinte de ce qu'on voit : traits, aplats et couleurs. 0 : rien"""
    out = seed
    for n, dr in enumerate(drs):
        src = anim2d.pack(dr)
        if src and src["sizes"]:
            out = zlib.crc32(np.asarray([n, *src["sizes"]], np.int32).tobytes(), out)
            for name, _k, _d, v in sorted((a for a in src["attrs"] if a[0] in SEEN), key=lambda a: a[0]):
                if v.any():
                    out = zlib.crc32(name.encode() + np.ascontiguousarray(v).tobytes(), out)
    return out


def ink(o):
    """Les couleurs propres au calque : celle du trait, celle de l'aplat"""
    M = [q.grease_pencil for q in o.data.materials if q is not None and q.grease_pencil]
    return (tuple(M[0].color) if M else (.9,) * 4), (tuple(M[1].fill_color) if len(M) > 1 else (.9,) * 4)


def as_seen(c, own=(0, 0, 0)):
    """Une couleur de la compo, telle qu'on la voit ; own : celle du calque, pour un trait qui n'a pas la sienne"""
    v = np.asarray(own[:3]) * (1 - c[3]) + np.asarray(c[:3]) * c[3]
    return tuple(np.where(v <= .0031308, v * 12.92, 1.055 * np.clip(v, 0, None) ** (1 / 2.4) - .055))


def shapes(o, drs, m=None):
    """Les formes d'un dessin, de dessous à dessus, pour planche_traits.picture. m : du calque à la compo"""
    out = []
    line, fill = ink(o)
    for dr in drs:
        src = anim2d.pack(dr)
        if not src or not src["sizes"]:
            continue
        n, ends = len(src["sizes"]), np.r_[0, np.cumsum(src["sizes"])]
        at = {a: (d, v) for a, _k, d, v in src["attrs"]}
        get = lambda a, w, d, k: at[a][1].reshape(-1, w) if a in at and at[a][0] == d else np.tile(np.asarray(k, float), (n if d == "CURVE" else int(ends[-1]), 1))
        P, big = get("position", 3, "POINT", (0, 0, 0)).astype(float), 1.0
        if m is not None:
            M = np.array(m)
            P, big = P @ M[:3, :3].T + M[:3, 3], abs(M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0]) ** .5
        R, A, C = get("radius", 1, "POINT", (.01,))[:, 0] * big, get("opacity", 1, "POINT", (1,))[:, 0], get("vertex_color", 4, "POINT", (0, 0, 0, 0))
        mat, gid, cyc = (get(a, 1, "CURVE", (0,))[:, 0].astype(int) for a in ("material_index", "fill_id", "cyclic"))
        F, fa, hid = get("fill_color", 4, "CURVE", (0, 0, 0, 0)), get("fill_opacity", 1, "CURVE", (1,))[:, 0], get("hide_stroke", 1, "CURVE", (0,))[:, 0]
        done = set()
        for i in range(n):
            part = slice(ends[i], ends[i + 1])
            if (mat[i] == paint.FILL or gid[i]) and gid[i] not in done:
                rows = np.flatnonzero(gid == gid[i]) if gid[i] else [i]
                done |= {gid[i]} - {0}
                out.append(("FILL", [P[ends[q]:ends[q + 1]] for q in rows], (*as_seen(F[i], fill), float(fa[i]))))
            if mat[i] != paint.FILL and not hid[i]:
                out.append(("LINE", P[part], R[part], bool(cyc[i]), (*as_seen(C[part].mean(0), line), float(A[part].mean()))))
    return out


def drawn_at(o, f):
    return [bucket.shown(lay, f) for lay in o.data.layers if not lay.hide]


# ---------------------------------------------------------------- les noms
def names(d):
    return {int(k): v for k, v in json.loads(d.get(NAMES, "{}")).items()}


def name_of(d, drs):
    B = names(d)
    for dr in drs if B else ():
        v = tween_lu.get(dr, NAME) if dr else None
        k = int(v.max()) if v is not None else 0
        if k in B:
            return B[k]
    return ""


def entitle(d, drs, name):
    """Écrit ce nom dans les traits du dessin ; vide, il n'en a plus"""
    feuille_numeros.memo.clear()
    B = names(d)
    k = next((k for k, v in B.items() if v == name), None) or max(B, default=0) + 1 if name else 0
    if name and k not in B:
        d[NAMES] = json.dumps({**B, k: name})
    for dr in drs:
        if dr and len(dr.strokes):
            a = dr.attributes.get(NAME) or dr.attributes.new(NAME, "INT", "CURVE")
            a.data.foreach_set("value", np.full(len(a.data), k, np.int32))


# ---------------------------------------------------------------- la planche d'un calque
def shelf(o, make=False):
    """Les dessins mis de côté : un dessin à part, que le calque emmène avec lui"""
    d = o.data.get(ASIDE)
    if d is not None and d.users > 1 and make:          # le calque a été dupliqué : chacun les siens
        d = o.data[ASIDE] = d.copy()
    if d is None and make:
        d = o.data[ASIDE] = bpy.data.grease_pencils.new(o.name + " – mis de côté")
        for m in o.data.materials:
            d.materials.append(m)
    if d is not None and make:
        while len(d.layers) < len(o.data.layers):
            d.layers.new(str(len(d.layers)))
    return d


def at(d, f):
    return [next((q.drawing for q in lay.frames if q.frame_number == f), None) for lay in d.layers]


def cards(o):
    """La planche d'un calque : ses dessins clés, une seule fois chacun, puis ceux mis de côté"""
    out, c = {}, couleur.mate(o)
    tone = zlib.crc32(repr([ink(q) for q in (o, c) if q]).encode())
    for f, kind in anim2d.keys(o).items():
        if kind != "FULL":
            continue
        drs = drawn_at(o, f)
        s = sign(drs)
        if s in out:
            out[s].frames.append(f)
        elif s:
            q = out[s] = Card(s, [f], name=name_of(o.data, drs))
            under = [bucket.shown(lay, f) for lay in c.data.layers] if c else []
            q.look = sign(under, s ^ tone)
            q.shapes = lambda drs=drs, under=under: (shapes(c, under) if c else []) + shapes(o, drs)
    d = shelf(o)
    for f in sorted({q.frame_number for lay in d.layers for q in lay.frames}) if d else ():
        drs = at(d, f)
        s = sign(drs)
        if s and s not in out:
            q = out[s] = Card(s, [], f, name_of(o.data, drs))
            q.look = s ^ tone
            q.shapes = lambda drs=drs: shapes(o, drs)
    return list(out.values())


def put_aside(o, f, avec=()):
    """Met de côté le dessin posé en f, s'il n'est nulle part ailleurs → vrai si c'était à faire. avec : les autres images qui partent en même temps"""
    s = sign(at(o.data, f))
    if not s or any(q.sign == s and (q.aside is not None or not {f} <= set(q.frames) <= {f, *avec}) for q in cards(o)):
        return False
    d = shelf(o, True)
    n = max((q.frame_number for lay in d.layers for q in lay.frames), default=-1) + 1
    for lay, dr in zip(d.layers, at(o.data, f)):
        anim2d.unpack(lay.frames.new(n).drawing, anim2d.pack(dr))
    return True


def forget(o, card):
    """Retire de la planche un dessin mis de côté"""
    d = shelf(o)
    for lay in d.layers if d and card.aside is not None else ():
        if any(q.frame_number == card.aside for q in lay.frames):
            lay.frames.remove(card.aside)


def rename(o, card, name):
    for f in card.frames:
        entitle(o.data, at(o.data, f), name)
    if card.aside is not None:
        entitle(o.data, at(shelf(o), card.aside), name)
    anim2d.touch(o)


# ---------------------------------------------------------------- poser
def gather(parts):
    """Plusieurs sous-calques en un seul dessin, pour un calque qui n'en a pas autant"""
    if len(parts) < 2:
        return parts[0] if parts else None
    out, last = {"sizes": [n for q in parts for n in q["sizes"]], "attrs": []}, 0
    for a, kind, domain in dict.fromkeys(x[:3] for q in parts for x in q["attrs"]):
        w, L = anim2d.FIELD[kind][1], []
        for q in parts:
            v = next((x[3] for x in q["attrs"] if x[:3] == (a, kind, domain)), None)
            v = np.zeros((sum(q["sizes"]) if domain == "POINT" else len(q["sizes"])) * w, anim2d.FIELD[kind][2]) if v is None else v
            if a == "fill_id":                          # chaque aplat garde son numéro à lui
                v = np.where(v, v + last, 0)
                last = max(last, int(v.max(initial=0)))
            L.append(v)
        out["attrs"].append((a, kind, domain, np.concatenate(L)))
    return out


def back(o, card, f):
    """Un dessin mis de côté revient sur le calque, à l'image f"""
    anim2d.blank(o, f)
    for dr, src in zip(at(o.data, f), at(shelf(o), card.aside)):
        part = anim2d.pack(src)
        if part and part["sizes"]:
            anim2d.unpack(dr, part)
    entitle(o.data, at(o.data, f), card.name)
    forget(o, card)


def put(o, f, src, card, linked=True):
    """Pose ce dessin sur le calque o à l'image f. src : le calque de la planche → vrai si quelque chose a changé"""
    if src == o and f in card.frames:
        return False
    tween.cut_in(o, f)
    q = tween_lu.read(o, f)
    put_aside(o, f)
    parts = None
    if src != o or not card.frames:                     # d'un calque à l'autre, Blender ne sait pas partager un dessin : c'est une copie
        drs = at(src.data, card.frames[0]) if card.frames else at(shelf(src), card.aside)
        parts = [anim2d.pack(dr) for lay, dr in zip(src.data.layers, drs) if src == o or not lay.hide]      # un sous-calque masqué n'est pas sur la carte
        if src != o or len(drs) > len(o.data.layers):   # chez lui, chaque sous-calque retrouve le sien
            parts = [q for q in parts if q and q["sizes"]]
        anim2d.blank(o, f)
        L = at(o.data, f)
        for dr, part in zip(L, [*parts[:len(L) - 1], gather([q for q in parts[len(L) - 1:] if q])]):
            if part and part["sizes"]:
                anim2d.unpack(dr, part)
        entitle(o.data, L, card.name)
    elif linked:
        liens.put(o, card.frames[0], f)
    else:
        anim2d.copy_key(o, card.frames[0], f)
    for lay in o.data.layers:
        for x in lay.frames:
            if x.frame_number == f:
                x.keyframe_type = "KEYFRAME"
    if parts:
        for dr in at(o.data, f):
            tween_lu.put(dr, tween_lu.PTS, 0)
            tween_lu.put(dr, tween_lu.OWN, 0)
    tween_lu.write(o, f, {**q, "sig": 0})               # l'intervalle qui partait d'ici garde ses réglages : ceux du dessin posé sont pour ailleurs
    anim2d.touch(o)
    tween.soon(o)
    return True


# ---------------------------------------------------------------- la planche d'une compo posée
def inside(s):
    """Les calques de dessin qu'une compo montre, de dessous à dessus"""
    return [x for x in reversed(dossiers_lus.ordered(s)) if anim2d.drawn(x) and not x.hide_render]


def comp_cards(k):
    """La planche d'une compo posée : une carte par image où l'un de ses dessins change"""
    s = comp_of(k)
    L, out = [(x, *T().span_of(x, s)) for x in inside(s)], {}
    F = {f for x, a, b in L for f, v in anim2d.keys(x).items() if v != "TWEEN" and a <= f <= b} | {round(a) for _x, a, _b in L}
    for f in sorted(q for q in F if s.frame_start <= q <= s.frame_end):
        seen, n = [], 0
        for x, a, b in L:
            if a <= f <= b:
                drs, m = drawn_at(x, f), exprs.matrix(x, f)
                n = zlib.crc32(np.round(np.array(m), 4).tobytes(), sign(drs, n)) if any(map(anim2d.pack, drs)) else n
                seen.append((x, drs, m))
        if n and n in out:
            out[n].frames.append(f)
        elif n:
            q = out[n] = Card(n, [f])
            q.shapes = lambda seen=seen: [p for x, drs, m in seen for p in shapes(x, drs, m)]
    return list(out.values())


def hold(k, scene, f, x):
    """À partir de l'image f, la compo posée montre son image x, tenue jusqu'à la clé suivante. Avant f, rien ne change"""
    z, fps, path = k[temps_lecture.ZERO], temps_lecture.rate(scene, k), temps_lecture.PATH
    a, _b = T().span_of(k, scene)
    was = temps_lecture.image(k, f - 1, scene) if f > a else None
    for fc in T().curves_for(k, path):
        P = sorted(fc.keyframe_points, key=lambda q: q.co.x)
        last = next((q for q in reversed(P) if q.co.x <= f), None)
        ramp = last is None or last.interpolation != "CONSTANT"
        after = [q.co.x for q in P if q.co.x > f]
        if ramp and len(after) == 1:                    # la fin de la lecture ordinaire : il n'y a plus rien à atteindre
            fc.keyframe_points.remove(next(q for q in fc.keyframe_points if q.co.x == after[0]))
        fc.extrapolation = "CONSTANT"
        if was is not None and ramp:
            fc.keyframe_points.insert(f - 1, (was - z) / fps).interpolation = "CONSTANT"
        fc.keyframe_points.insert(f, (x - z) / fps).interpolation = "CONSTANT"
        fc.update()
    folder_time.sync(scene)


# ---------------------------------------------------------------- quoi montrer
def source(context):
    """Le calque ou la compo que montre la planche : celui qu'on garde, sinon celui qui est choisi"""
    return only(context.scene.ak_planche_de) or only(context.object)


def only(o):
    """o, s'il a une planche ; pour un calque de couleur, c'est celle de son trait"""
    if o is None or o.name not in bpy.context.scene.objects:
        return None
    o = couleur.line_of(o) or o
    return o if anim2d.drawn(o) or dossier.is_ctl(o) and comp_of(o) else None


def all_of(o):
    return cards(o) if anim2d.drawn(o) else comp_cards(o)


def now(o, L, scene):
    """La carte affichée en ce moment"""
    f = scene.frame_current if anim2d.drawn(o) else temps_lecture.image(o, scene.frame_current, scene) if temps_lecture.KEY in o else scene.frame_current
    k = max((q for c in L for q in c.frames if q <= f), default=None)
    return next((c for c in L if k in c.frames), None)
