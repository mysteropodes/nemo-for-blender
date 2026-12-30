"""Calque de couleur : le pot peint sur un calque à part, juste sous le trait, pour toute la suite de dessins, intermédiaires compris.
Chaque aplat de couleur retient le dessin sur lequel il a été posé. Quand ce dessin change de place, sa couleur le suit ; quand il change de forme, elle se refait.
C'est un calque de dessin ordinaire, enfant du calque de trait : il s'ouvre pareil sans le kit."""
import json
import time
import zlib
import bpy
import numpy as np
from . import anim2d, bucket, dossier, dossiers_lus, fill2d, folders, inbetween, liens, paint, pairing, tint, tremble
from .comp import PX
from .empile import sync_stack
from .reperes import T

FLAG, BOOK = "ak_couleur", "ak_couleur_vu"             # sur le calque ; sur ses dessins : {image clé: dessin de trait colorié}
recolorie = []                                          # coloriage.py s'annonce ici : il refait lui-même les dessins qu'il a coloriés
VENU = 2                                                # pot_auto d'un aplat arrivé d'un autre dessin : coloriage.py peut le refaire, pas ceux qu'on a versés ici
AWAY = -600_000                                         # rangement provisoire des dessins, loin avant les autres


# ---------------------------------------------------------------- les deux calques
def mate(o):
    """Le calque de couleur d'un calque de trait"""
    return next((c for c in o.children if FLAG in c and anim2d.drawn(c)), None)


def line_of(o):
    """Le calque de trait d'un calque de couleur"""
    return o.parent if FLAG in o and anim2d.drawn(o.parent) else None


def create(context, o):
    c = paint.sheet(f"{o.name} – Couleur", 0)
    (o.users_collection or [context.collection])[0].objects.link(c)
    c[FLAG] = c["ak_calque"] = True
    if o.get("ak_3d"):
        c["ak_3d"] = o["ak_3d"]
    c.parent = o
    c.data.layers[0].use_onion_skinning = False         # la pelure montre les traits, pas les aplats
    span(o, c)
    if tremble.on(o):
        tremble.mount(c, o)
    if hasattr(c, "ak_ordre"):
        c.ak_ordre = o.ak_ordre + 1
        folders.put(context.scene, [c], next(iter(dossier.homes(context.scene).get(o, ())), None), o, True)
    sync_stack(context.scene)
    return c


def span(o, c):
    """Même durée que le trait"""
    if hasattr(o, "ak_duree") and (c.ak_duree, c.ak_entree, c.ak_sortie) != (o.ak_duree, o.ak_entree, o.ak_sortie):
        c.ak_duree = o.ak_duree
        T().set_span(c, o.ak_entree, o.ak_sortie)


def book(c):
    return {int(k): v for k, v in json.loads(c.data.get(BOOK, "{}")).items()}


def keep(c, B):
    v = json.dumps({str(k): B[k] for k in sorted(B)})
    if c.data.get(BOOK) != v:
        c.data[BOOK] = v


# ---------------------------------------------------------------- reconnaître un dessin
def print_of(dr, seed):
    """Empreinte des traits d'un dessin, sans ses aplats"""
    src = anim2d.pack(dr)
    if not src or not src["sizes"]:
        return seed
    at = {n: v for n, _k, d, v in src["attrs"] if n in ("position", "cyclic", "material_index", "hide_stroke", bucket.SHUT)}
    size = np.asarray(src["sizes"])
    some = at["material_index"] != paint.FILL if "material_index" in at else np.ones(len(size), bool)
    if not some.any():
        return seed
    parts = [size[some].astype(np.int32), at["position"].reshape(-1, 3)[np.repeat(some, size)]]
    parts += [np.asarray(at[n][some], np.int32) for n in ("cyclic", "hide_stroke", bucket.SHUT) if n in at and at[n].any()]
    for v in parts:
        seed = zlib.crc32(np.ascontiguousarray(v).tobytes(), seed)
    return seed or 1


def signs(o):
    """{image clé du trait: empreinte de ce qu'elle montre}, 0 pour une image vide"""
    seen, out = {}, {}
    for f in anim2d.keys(o):
        s = 0
        for lay in o.data.layers:
            dr = None if lay.hide else bucket.shown(lay, f)
            if dr:
                p = dr.as_pointer(), s
                if p not in seen:
                    seen[p] = print_of(dr, s)
                s = seen[p]
        out[f] = s
    return out


# ---------------------------------------------------------------- suivre les images
def timing(o, c, S):
    """Remet chaque dessin de couleur en face de son trait → vrai si quelque chose a changé de place"""
    lay, B = c.data.layers[0], book(c)
    have = {f.frame_number for f in lay.frames}
    homes, plan, new = {}, {}, {}
    for f, s in B.items():
        if f in have and s:
            homes.setdefault(s, []).append(f)
    there = set(S.values())
    for f, s in S.items():
        if f in have and B.get(f) == s:
            plan[f], new[f] = f, s
        elif s in homes:                                # ce trait était ailleurs : sa couleur vient avec lui
            plan[f], new[f] = min(homes[s], key=lambda k: abs(k - f)), s
        elif f in have and (f not in B or B[f] not in there):       # corrigé sur place, ou pas encore colorié
            plan[f] = f
        else:
            plan[f] = None
        if not s:
            new[f] = 0
    moved = have != set(S) or any(a != b for a, b in plan.items())
    if moved:
        for f in sorted(have):
            lay.frames.move(f, f + AWAY)
        for f, src in plan.items():
            if src is None:
                lay.frames.new(f)
            else:
                lay.frames.copy(src + AWAY, f, instance_drawing=True)
        for f in have:
            lay.frames.remove(f + AWAY)
    keep(c, new)
    kind = {f.frame_number: f.keyframe_type for q in reversed(o.data.layers) for f in q.frames}
    for f in lay.frames:                                # les intermédiaires de couleur se montrent comme ceux du trait
        if f.keyframe_type != kind.get(f.frame_number, f.keyframe_type):
            f.keyframe_type = kind[f.frame_number]
    return moved


# ---------------------------------------------------------------- colorier
def zones(dr):
    """{numéro de zone: traits de l'aplat}. Négatif : cette zone ne concerne que ce dessin"""
    z = bucket.column(dr, bucket.ZONE)
    return {int(z[r[0]]): r for r in bucket.groups(dr).values()} if dr else {}


class Page:                                             # un dessin de trait à colorier : ses murs, calculés une fois pour toutes ses zones
    def __init__(self, context, o, f):
        self.o, self.f, self.s = o, f, context.scene.ak_pot
        self.walls, self.sheets, self.ways = bucket.walls(context, o, f, self.s.lines), {}, {}

    def lines(self, f):
        return [q for lay in self.o.data.layers if not lay.hide for q in inbetween.strokes(bucket.shown(lay, f)) if "material_index" not in q["at"] or int(q["at"]["material_index"][2][0][0]) != paint.FILL]

    def way(self, k):
        """Les traits de l'image k et ceux d'ici, et lequel devient lequel"""
        if k not in self.ways:
            A, B = self.lines(k), self.lines(self.f)
            self.ways[k] = A, B, bucket.paired(A, B)
        return self.ways[k]

    def fit(self, dr, rows, k=None):
        """La zone d'un aplat, retrouvée ici → (contours, apparence) ou rien. k : l'image d'où il vient"""
        look, old = bucket.look_of(dr, rows[0]), bucket.outline(dr, rows)

        def tries():
            c, seed = fill2d.heart(old), look[bucket.SEED][:2]
            if k is None:
                yield seed
            else:
                A, B, P = self.way(k)
                yield bucket.follow(A, B, c, P)
                yield bucket.follow(A, B, seed, P)
            yield c
        return bucket.refit(self.walls, look, old, tries(), self.s.grow / PX, sheets=self.sheets)


def lay(dr, L, look, z, at=None, auto=0):
    """auto : 0, posé à la main ; sinon ce qu'en dit coloriage.py"""
    gid = bucket.lay_down(dr, L, look, "FRONT", at)
    rows = bucket.groups(dr)[gid]
    bucket.put(dr, bucket.ZONE, rows, z)
    if auto:
        bucket.put(dr, bucket.AUTO, rows, auto)


def bring(page, frame, c, near, only=None):
    """Apporte sur ce dessin les zones des dessins voisins qui lui manquent → celles qui n'ont pas trouvé leur place"""
    lost, here = {}, zones(frame)
    for k in near:
        src = bucket.shown(c.data.layers[0], k)
        for z, rows in zones(src).items():
            if z < 0 or z in here or only not in (None, z) or lost.get(z, 0) > 1:
                continue
            got = page.fit(src, rows, k)
            if got and not any(tint.common(got[0], bucket.outline(frame, r)) > .8 for r in here.values()):
                lay(frame, *got, z, auto=VENU)
                here = zones(frame)
                lost.pop(z, None)
            else:
                lost[z] = lost.get(z, 0) + 1
    return set(lost) - set(here)


def one(context, o, c, f, S, B, only=None):
    """Colorie le dessin de l'image f : refait ses aplats, puis va chercher chez ses voisins ceux qui manquent"""
    q = c.data.layers[0]
    near = sorted((k for k in B if S.get(k) and k != f), key=lambda k: abs(k - f))
    twin = next((k for k in near if S[k] == S[f]), None)
    if twin is not None and only is None:
        kind = next(x.keyframe_type for x in q.frames if x.frame_number == f)
        liens.put(c, twin, f)
        next(x for x in q.frames if x.frame_number == f).keyframe_type = kind
        return set()
    if any(S.get(k) != S[f] for k in liens.groups(c).get(f, ())):
        liens.free(c, [f])
    dr = bucket.shown(q, f)
    if only is not None and only in zones(dr):
        return set()
    if only is None and context.scene.ak_pot.follow and any(do(context, o, c, f, S, B) for do in recolorie):
        return set()
    page = Page(context, o, f)
    for z in zones(dr) if only is None and context.scene.ak_pot.follow else ():
        rows = zones(dr)[z]
        got = page.fit(dr, rows)
        for k in near if got is None and z > 0 else ():     # le dessin a beaucoup bougé : on repart d'un voisin
            src = bucket.shown(q, k)
            if z in zones(src):
                got = page.fit(src, zones(src)[z], k)
                break
        if got:
            auto = int(bucket.column(dr, bucket.AUTO)[rows[0]])
            dr.remove_strokes(indices=rows)
            lay(dr, *got, z, rows[0], auto)
    return bring(page, dr, c, near, only)


def complete(context, o, c, S, room=None):
    """Colorie les dessins qui attendent, de proche en proche. room : secondes au plus → combien attendent encore"""
    B, t0 = book(c), time.perf_counter()
    todo, n = [f for f in S if f not in B], 0
    while todo and (room is None or not n or time.perf_counter() - t0 < room):
        f = min(todo, key=lambda f: min((abs(f - k) for k in B if S.get(k)), default=0))
        todo.remove(f)
        one(context, o, c, f, S, B)
        B[f] = S[f]
        n += 1
    keep(c, B)
    if n:
        anim2d.touch(c)
    return len(todo)


def check(context, o, room=.12):
    """Après un changement du trait : remet la couleur à jour → (quelque chose a changé, il en reste à faire)"""
    o = line_of(o) or o
    c = mate(o)
    if c is None:
        return False, False
    S, B = signs(o), book(c)
    span(o, c)
    moved = timing(o, c, S)
    if moved:
        anim2d.touch(c)
    if all(f in book(c) for f in S):
        return moved or B != book(c), False
    return True, complete(context, o, c, S, room) > 0


# ---------------------------------------------------------------- un clic du pot
def spread(context, o, c, f, S, z, room=1.0):
    """Reporte la zone z de l'image f sur toute la suite → (images remplies, images où elle est restée ouverte)"""
    B, t0, W = book(c), time.perf_counter(), liens.who(c)
    seen, full, open_ = {W[f]}, 1, []
    done = {f: S[f]}
    for k in sorted((k for k in S if S[k] and k != f), key=lambda k: abs(k - f)):
        if k not in B:                                  # il attend déjà : il prendra cette zone avec les autres
            continue
        if W[k] in seen:
            done[k], full = S[k], full + 1
            continue
        if time.perf_counter() - t0 > room:             # longue suite : le reste se colorie juste après le clic
            del B[k]
            continue
        seen.add(W[k])
        way = sorted(done, key=lambda q: abs(q - k))[:2]
        lost = one(context, o, c, k, S, dict.fromkeys(way, 1) | {k: 1}, z)
        done.update({} if lost else {k: S[k]})
        full, open_ = full + (not lost), open_ + [k] * bool(lost)
    keep(c, B)
    return full, sorted(open_)


def repaint(c, f, z, look, all_):
    """Change la couleur d'une zone déjà posée, ici ou partout → combien de dessins"""
    n, q = 0, c.data.layers[0]
    ici = bucket.shown(q, f)
    home = bucket.outline(ici, zones(ici)[z])
    for x in liens.once(q.frames if all_ else [x for x in q.frames if x.frame_number == f]):
        rows = zones(x.drawing).get(z)
        if rows:
            auto = 0 if x.drawing == ici else int(bucket.column(x.drawing, bucket.AUTO)[rows[0]])      # posée à la main ici, pas ailleurs
            old, seed = bucket.outline(x.drawing, rows), bucket.look_of(x.drawing, rows[0])[bucket.SEED]
            x.drawing.remove_strokes(indices=rows)
            lay(x.drawing, old, {**bucket.moved(look, home, old), bucket.SEED: seed}, z, rows[0], auto)
            n += 1
    return n


def known(context, o, c, f, S, L):
    """La zone L de l'image f est-elle, chez un voisin, une zone déjà peinte qui manque ici ? → son numéro"""
    q, page = c.data.layers[0], Page(context, o, f)
    here = zones(bucket.shown(q, f))
    for k in sorted((k for k in S if S[k] and k != f), key=lambda k: abs(k - f))[:2]:
        src = bucket.shown(q, k)
        for z, rows in zones(src).items():
            old = bucket.outline(src, rows)
            if z > 0 and z not in here and .25 < bucket.size(L) / max(bucket.size(old), 1e-9) < 4:
                A, B, P = page.way(k)
                if fill2d.inside(bucket.follow(A, B, fill2d.heart(old), P), L):
                    return z
    return None


def clear_under(o, mid):
    """La zone était déjà peinte sur le calque de trait : cet aplat-là s'en va, il cacherait le nouveau"""
    for q in o.data.layers:
        for x in liens.once(q.frames):
            if x.keyframe_type != "BREAKDOWN" and x.drawing:
                G = [r for r in bucket.groups(x.drawing).values() if fill2d.inside(mid(x.frame_number), bucket.outline(x.drawing, r))] if mid(x.frame_number) is not None else []
                if G:
                    x.drawing.remove_strokes(indices=[i for r in G for i in r])


def pour(context, o, at, line=None):
    """Un clic du pot, au bénéfice du calque de couleur → (réussi, message)"""
    o = line_of(o) or o
    s, f = context.scene.ak_pot, anim2d.holder(anim2d.keys(o), context.scene.frame_current)
    S = signs(o)
    if not S.get(f):
        return False, "Aucun trait à remplir sur cette image"
    c = mate(o)
    if c is None:
        W = bucket.walls(context, o, f, s.lines)
        if not bucket.find(W, at, s.gap / PX, s.grow / PX)[0]:      # rien à remplir : pas de calque vide laissé derrière
            return False, bucket.opened(W, at)
        c = create(context, o)
    timing(o, c, S)
    if any(zones(x.drawing) for x in c.data.layers[0].frames):
        complete(context, o, c, S, 1.0)                 # ce qui attendait d'abord
    else:
        keep(c, S)
    dr, all_ = bucket.shown(c.data.layers[0], f), s.frames == "ALL"
    Z = zones(dr)
    under = next((z for z in reversed(list(Z)) if fill2d.inside(at, bucket.outline(dr, Z[z]))), None)
    if under is not None and under < 0 and all_:         # elle ne concernait que ce dessin : la voici pour tous
        dr.remove_strokes(indices=Z[under])
        under = None
    if under is not None:
        look = bucket.style(context, at, bucket.outline(dr, Z[under]), line)
        n, open_ = repaint(c, f, under, look, all_), []
    else:
        W = bucket.walls(context, o, f, s.lines)
        L, links = bucket.find(W, at, s.gap / PX, s.grow / PX)
        if not L:
            return False, bucket.opened(W, at)
        same = known(context, o, c, f, S, L) if all_ else None
        z = same or max((abs(z) for x in c.data.layers[0].frames for z in zones(x.drawing)), default=0) + 1
        if not all_ and any(S[k] != S[f] for k in liens.groups(c).get(f, ())):
            liens.free(c, [f])
            dr = bucket.shown(c.data.layers[0], f)
        look = bucket.style(context, at, L, line)
        lay(dr, L, look, z if all_ else -z)
        if same:
            repaint(c, f, z, look, True)
        bucket.drag.update(o=o.name, links=[(tuple(a), tuple(b)) for a, b in links])
        n, open_ = spread(context, o, c, f, S, z) if all_ else (1, [])
        hearts = {x.frame_number: fill2d.heart(bucket.outline(x.drawing, r)) for x in c.data.layers[0].frames for k, r in zones(x.drawing).items() if abs(k) == z}
        clear_under(o, hearts.get)
    anim2d.touch(c)
    if open_:
        return True, f"Couleur posée sur {n} image{'s' * (n > 1)}, zone ouverte à l'image {', '.join(map(str, open_[:6]))}"
    if any(k not in book(c) for k in S):
        return True, f"Couleur posée sur {n} image{'s' * (n > 1)}, les autres suivent"
    return True, f"Couleur posée sur {n} image{'s' * (n > 1)}"


def again(context, o, do, f):
    """Recalculer ou retirer les aplats du calque de couleur, ici ou partout"""
    o = line_of(o) or o
    c, S = mate(o), signs(o)
    if c is None:
        return 0
    timing(o, c, S)
    f = anim2d.holder(S, f)
    if do == "CLEAR":
        dr = bucket.shown(c.data.layers[0], f)
        rows = [i for r in zones(dr).values() for i in r]
        if rows:
            dr.remove_strokes(indices=rows)
        anim2d.touch(c)
        return 0
    keep(c, {k: v for k, v in book(c).items() if do == "REFRESH" and k != f})
    complete(context, o, c, S)
    return sum(len(zones(x.drawing)) for x in liens.once(c.data.layers[0].frames) if do == "REFRESH_ALL" or x.frame_number == f)


def register():
    bucket.apart.append((lambda o: o is not None and (FLAG in o or bpy.context.scene.ak_pot.apart), pour, again))


def unregister():
    bucket.apart.clear()
