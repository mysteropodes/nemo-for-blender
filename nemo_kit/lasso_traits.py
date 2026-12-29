"""Le lasso, côté dessin : ce qu'il tient, et ce qu'on en fait. Entourer ne change rien au dessin ; il ne se coupe qu'au moment de bouger, copier ou effacer.
Les morceaux coupés restent des traits et des aplats ordinaires. Un aplat du pot partagé en deux ne se recalcule plus : il garde la forme qu'on lui a donnée."""
import copy
import zlib
import numpy as np
from . import anim2d, bucket, couleur, inbetween, lasso_coupe, paint, trait_rempli, tween_coupe
from .anim2d import FIELD
from .comp import PX
from .lasso_coupe import a_la_place, affine, va
from .traits_pose import add, plane, take

SEL = ".selection"
LIEUX = (bucket.SEED, bucket.D0, bucket.D1)             # les points que porte un aplat du pot : son départ, les deux bouts de son dégradé
TOUT, TRAITS, APLATS = "TOUT", "TRAITS", "APLATS"


# ---------------------------------------------------------------- lire et écrire un dessin
def lit(dr):
    """[{attribut: (type, domaine, valeurs du trait)}, …]"""
    src = anim2d.pack(dr)
    if not src or not src["sizes"]:
        return []
    ends, out = np.cumsum([0, *src["sizes"]]), [{} for _ in src["sizes"]]
    for name, kind, domain, v in src["attrs"]:
        if name[0] != ".":
            v = v.reshape(-1, FIELD[kind][1])
            for i, q in enumerate(out):
                q[name] = kind, domain, v[ends[i]:ends[i + 1]] if domain == "POINT" else v[i:i + 1]
    return out


def _colonnes(L):
    """Ces traits mis bout à bout → {"sizes", "attrs": {attribut: (type, domaine, une rangée par point ou par trait)}}"""
    out = {"sizes": [len(q["position"][2]) for q in L], "attrs": {}}
    for name, (kind, domain, _v) in {n: a for q in L for n, a in q.items()}.items():
        w, typ = FIELD[kind][1:]
        vide = lambda q: np.full((len(q["position"][2]) if domain == "POINT" else 1, w), "opacity" in name, typ)
        out["attrs"][name] = kind, domain, np.concatenate([q[name][2] if name in q else vide(q) for q in L]).astype(typ)
    return out


def ecrit(dr, L):
    """Remplace tous les traits du dessin par ceux-là"""
    dr.remove_strokes(indices=list(range(len(dr.strokes))))
    if L:
        src = _colonnes(L)
        anim2d.unpack(dr, {"sizes": src["sizes"], "attrs": [(n, k, d, v.ravel()) for n, (k, d, v) in src["attrs"].items()]})


def val(q, name, usual=0):
    return q[name][2][0, 0] if name in q else usual


def met(q, name, kind, v):
    q[name] = kind, "CURVE", np.array([[v]], FIELD[kind][2])


def empreinte(dr):
    n = 0
    for name, _k, _d, v in (anim2d.pack(dr) or {"attrs": ()})["attrs"]:
        if name[0] != ".":
            n = zlib.crc32(np.ascontiguousarray(v).tobytes(), zlib.crc32(name.encode(), n))
    return n


# ---------------------------------------------------------------- ce que le lasso tient
class Feuille:                                          # Un dessin touché par le lasso

    def __init__(self, o, rang, K, dr):
        self.o, self.rang, self.K, self.crc = o.name, rang, K, empreinte(dr)
        self.L, self.pris, self.coupe = None, [], False                 # les traits à écrire, lesquels sont dedans, le dessin a-t-il été partagé

    def dessin(self, objets, f):
        o = objets.get(self.o)
        return bucket.shown(o.data.layers[self.rang], f) if anim2d.drawn(o) and self.rang < len(o.data.layers) else None


class Prise:                                            # Ce qui est entouré : les zones et le cadre dans le plan du calque, les feuilles, et les contours à montrer

    def __init__(self, o, cle):
        self.o, self.cle, self.zones, self.feuilles, self.cadre, self.vus = o.name, cle, [], [], None, []

    def copie(self):
        p = copy.copy(self)
        p.feuilles = [copy.copy(q) for q in self.feuilles]
        return p

    def signe(self):
        return self.o, self.cle, tuple((q.o, q.rang, q.crc) for q in self.feuilles)

    def passe(self, M):
        """Les zones, le cadre et les contours montrés, une fois M appliquée"""
        self.zones, self.cadre = [va(M, z) for z in self.zones], va(M, self.cadre)
        self.vus = [(va(M, P), ferme, plein) for P, ferme, plein in self.vus]


def base(o):
    """Plan du calque → plan de la compo, en unités de Blender"""
    m = o.matrix_world
    return affine([[m[0][0], m[0][1]], [m[1][0], m[1][1]]], (m[0][3], m[1][3]))


def calques(o):
    """Le calque et, s'il en a un, son calque de couleur"""
    c = couleur.mate(o)
    return [o] + ([c] if c and not c.hide_select and c.visible_get() else [])


def cle(o, f):
    """L'image clé affichée : le lasso ne vaut que pour ce dessin"""
    return anim2d.holder(anim2d.keys(o), f)


def prend(o, f, zones, quoi=TOUT, avant=None, grain=0.0):
    """Ce que ces zones (dans le plan du calque) entourent → Prise ou None. avant : une prise dont on garde les traits ; grain : la taille d'un pixel, dans le plan du calque"""
    objets, p = {x.name: x for x in calques(o)}, Prise(o, cle(o, f))
    if avant is not None and any(q.L for q in avant.feuilles):          # rien n'est encore coupé : on repart du dessin d'origine
        zones, avant = [*avant.zones, *zones], None
    p.zones = [*(avant.zones if avant else ()), *zones]
    coins = []
    for x in objets.values():
        K = np.linalg.pinv(base(x)) @ base(o)
        k = abs(np.linalg.det(K)) ** .5
        Z = [va(K, z) for z in zones]
        for rang, lay in enumerate(x.data.layers):
            dr = None if lay.hide or lay.lock else bucket.shown(lay, f)
            if dr is None or not len(dr.strokes):
                continue
            q = Feuille(x, rang, K, dr)
            deja = next((set(np.flatnonzero(a.pris)) for a in avant.feuilles if (a.o, a.rang) == (q.o, q.rang)), set()) if avant else set()
            q.L, q.pris, q.coupe = partage(lit(dr), Z, deja, quoi, grain * k)
            if not any(q.pris):
                continue
            back = np.linalg.pinv(K)
            for t, dedans in zip(q.L, q.pris):
                if dedans:
                    P, plein = va(back, trace(t)), val(t, "material_index") == paint.FILL
                    p.vus.append((P, plein or bool(val(t, "cyclic")), plein))
                    r = 0 if plein or val(t, "hide_stroke") else float(t["radius"][2].max()) / k if "radius" in t else 0
                    coins += [P.min(0) - r, P.max(0) + r]
            if not q.coupe:
                q.L = None                              # tout est pris en entier : rien à écrire
            p.feuilles.append(q)
    if not p.feuilles:
        return None
    a, b = np.min(coins, 0), np.max(coins, 0)
    plus = np.maximum(grain * 6 - (b - a), 0) / 2       # un trait bien droit garde un cadre qu'on peut prendre
    (x0, y0), (x1, y1) = a - plus, b + plus
    p.cadre = np.array(((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
    return p


def trace(q):
    """Les points d'un trait ; une courbe de Bézier est déroulée"""
    if int(val(q, "curve_type", 1)) == 2 and "handle_right" in q:
        z = {"at": dict(q), "loop": bool(val(q, "cyclic")), "xy": q["position"][2].astype(float)}
        inbetween.bezier(z)
        return z["xy"][:, :2]
    return q["position"][2][:, :2].astype(float)


def deroule(q):
    """Le même trait en simple suite de points, pour le couper"""
    if int(val(q, "curve_type", 1)) != 2 or "handle_right" not in q:
        return q
    z = {"at": dict(q), "loop": bool(val(q, "cyclic")), "xy": q["position"][2].astype(float)}
    inbetween.bezier(z)
    met(z["at"], "curve_type", "INT8", 1)
    return z["at"]


# ---------------------------------------------------------------- partager
def partage(L, Z, deja, quoi, grain):
    """Les traits d'un dessin, coupés au bord des zones → (nouveaux traits, lesquels sont dedans, quelque chose a-t-il été coupé)"""
    plein = [int(val(q, "material_index")) == paint.FILL for q in L]
    aplats, morceaux = {}, {}                           # {numéro d'aplat: ses contours} ; {trait: [(dedans, trait neuf)]}
    for i, q in enumerate(L):
        if plein[i]:
            aplats.setdefault(int(val(q, "fill_id")) or -1 - i, []).append(i)
        elif i in deja or quoi == APLATS:
            morceaux[i] = [(i in deja, q)]
        else:
            morceaux[i] = ligne(q, Z, grain)
    num = max((int(val(q, "fill_id")) for q in L), default=0)
    for rows in aplats.values():
        if quoi == TRAITS or deja.issuperset(rows):
            continue
        dedans, dehors = lasso_coupe.coupe_aplat([trace(L[i]) for i in rows], Z, grain * grain)
        if dehors is None:
            morceaux.update({i: [(True, L[i])] for i in rows})
        elif dedans is None:
            morceaux.update({i: [(i in deja, L[i])] for i in rows})
        else:
            neufs = []
            for cote, I in ((False, dehors), (True, dedans)):
                for ilot in I:
                    num += 1
                    neufs += [(cote, contour(L[rows[0]], P, num)) for P in ilot]
            morceaux.update({i: [] for i in rows[1:]})
            morceaux[rows[0]] = neufs
    coupe = any(len(m) != 1 for m in morceaux.values()) | delie(L, morceaux, deja)
    out = [(d, q) for i, q in enumerate(L) for d, q in morceaux.get(i, [(i in deja, q)])]
    return [q for _d, q in out], [d for d, _q in out], coupe


def ligne(q, Z, grain):
    q2 = deroule(q)
    P, ferme = q2["position"][2].astype(float), bool(val(q, "cyclic"))
    bouts = lasso_coupe.coupe_ligne(P[:, :2], ferme, Z, grain)
    if len(bouts) == 1:
        return [(bouts[0][0], q)]
    out = []
    for d, u in bouts:
        new = {n: (k, dom, a_la_place(v, u, len(P)) if dom == "POINT" else v.copy()) for n, (k, dom, v) in q2.items()}
        if "cyclic" in new:
            met(new, "cyclic", "BOOLEAN", False)
        out.append((d, new))
    return out


def contour(q, P, num):
    """Un contour neuf, de la même couleur que l'aplat q. Sans point de départ, le pot ne le refait plus"""
    n = len(P)
    new = {name: (k, d, np.repeat(v[:1], n, 0) if d == "POINT" else v.copy()) for name, (k, d, v) in q.items()}
    new["position"] = "FLOAT_VECTOR", "POINT", np.c_[P, np.full(n, q["position"][2][0, 2])].astype(np.float32)
    met(new, "fill_id", "INT", num)
    met(new, "cyclic", "BOOLEAN", True)
    met(new, "curve_type", "INT8", 1)
    if bucket.SEED in new:
        new[bucket.SEED] = *new[bucket.SEED][:2], np.zeros((1, 3), np.float32)
    return new


def delie(L, morceaux, deja):
    """Un trait et son remplissage ne se suivent plus s'ils sont coupés, ou pris l'un sans l'autre → vrai si un lien est défait"""
    groupes, fait = {}, False
    for i, q in enumerate(L):
        n = int(val(q, trait_rempli.LIEN))
        if n:
            groupes.setdefault(n, []).append(i)
    for rows in groupes.values():
        M = [morceaux.get(i, [(i in deja, L[i])]) for i in rows]
        if any(len(m) != 1 for m in M) or len({m[0][0] for m in M}) > 1:
            fait = True
            for i, m in zip(rows, M):
                morceaux[i] = [(d, {**q, trait_rempli.LIEN: ("INT", "CURVE", np.zeros((1, 1), np.int32))}) for d, q in m]
    return fait


# ---------------------------------------------------------------- agir
def pose(p, objets, f):
    """Coupe pour de bon, et marque comme choisis les morceaux pris → faux si le dessin a changé entre-temps"""
    o = objets.get(p.o)
    if not anim2d.drawn(o) or any(q.dessin(objets, f) is None or empreinte(q.dessin(objets, f)) != q.crc for q in p.feuilles):
        return False
    cle_faite(o, p.cle)
    for q in p.feuilles:
        dr = q.dessin(objets, f)
        if q.L is not None:
            ecrit(dr, q.L)
            q.L = None
        marque(dr, q.pris)
        q.crc = empreinte(dr)
    return True


def cle_faite(o, k):
    """Retoucher un intermédiaire en fait un dessin clé → vrai si c'en était un"""
    if anim2d.keys(o).get(k) != "TWEEN":
        return False
    tween_coupe.promote(o, k)
    return True


def marque(dr, pris):
    a = dr.attributes.get(SEL)
    if a is not None and a.domain != "CURVE":
        dr.attributes.remove(a)
        a = None
    a = a or dr.attributes.new(SEL, "BOOLEAN", "CURVE")
    a.data.foreach_set("value", np.array(pris, FIELD[a.data_type][2]))


class Tire:                                             # Un geste sur ce qui est pris : la place de départ de chaque point, et ce qu'elle devient

    def __init__(self, p, objets, f, epais=True):
        self.p, self.objets, self.f, self.epais, self.depart = p, objets, f, epais, []
        for q in p.feuilles:
            dr = q.dessin(objets, f)
            n = np.array([len(s.points) for s in dr.strokes])
            traits = np.array(q.pris, bool)
            avant = {name: _tout(dr, name) for name in ("position", "handle_left", "handle_right", "radius", *LIEUX) if name in dr.attributes}
            self.depart.append((q, np.repeat(traits, n), traits, avant))

    def va(self, M):
        """Tout ce qui est pris, déplacé par M depuis le début du geste"""
        for q, pts, traits, avant in self.depart:
            dr, N = q.dessin(self.objets, self.f), q.K @ M @ np.linalg.pinv(q.K)
            for name, v in avant.items():
                w, ou = v.copy(), pts if name in {"position", "handle_left", "handle_right", "radius"} else traits
                if name == "radius":
                    w[ou] *= abs(np.linalg.det(N)) ** .5 if self.epais else 1
                elif name in LIEUX:                     # 0 en troisième : ce point ne sert pas
                    ou = ou & (avant[bucket.SEED if name == bucket.SEED else bucket.D0][:, 2] != 0) if bucket.D0 in avant and bucket.SEED in avant else ou
                    w[ou, :2] = va(N, v[ou, :2])
                else:
                    w[ou, :2] = va(N, v[ou, :2])
                dr.attributes[name].data.foreach_set(FIELD[dr.attributes[name].data_type][0], w.ravel())
            dr.tag_positions_changed()
        for n in {q.o for q in self.p.feuilles}:
            self.objets[n].data.update_tag()
            self.objets[n].update_tag()

    def fini(self, context, M):
        """Le geste est lâché : les aplats du pot partis de leur zone ne seront plus recalculés"""
        self.va(M)
        self.p.passe(M)
        for q, _pts, traits, _avant in self.depart:
            dr = q.dessin(self.objets, self.f)
            libere(context, self.objets[q.o], dr, self.f, traits)
            trait_rempli.recale(dr, [z for z in trait_rempli.paires(dr) if traits[z[0]]])
            q.crc = empreinte(dr)
        touche(self.p, self.objets)


def _tout(dr, name):
    a = dr.attributes[name]
    f, w, typ = FIELD[a.data_type]
    v = np.empty(len(a.data) * w, typ)
    a.data.foreach_get(f, v)
    return v.reshape(-1, w)


def libere(context, o, dr, f, traits):
    G = {g: rows for g, rows in bucket.groups(dr).items() if traits[rows[0]]}
    if not G:
        return
    s, feuilles = context.scene.ak_pot, {}
    W = bucket.walls(context, o, f, s.lines)
    for rows in G.values():
        look, old = bucket.look_of(dr, rows[0]), bucket.outline(dr, rows)
        if bucket.refit(W, look, old, (look[bucket.SEED][:2],), s.grow / PX, True, feuilles) is None:
            bucket.put(dr, bucket.SEED, rows, (0, 0, 0))


def touche(p, objets):
    for n in dict.fromkeys(q.o for q in p.feuilles):
        anim2d.touch(objets[n])


def efface(p, objets, f):
    for q in p.feuilles:
        q.dessin(objets, f).remove_strokes(indices=np.flatnonzero(q.pris).tolist())
    touche(p, objets)


def range_(p, objets, f, devant):
    """Ce qui est pris passe devant, ou derrière, le reste de son dessin"""
    for q in p.feuilles:
        dr, pris = q.dessin(objets, f), np.array(q.pris, bool)
        a, b = np.flatnonzero(~pris).tolist(), np.flatnonzero(pris).tolist()
        dr.reorder_strokes(new_indices=a + b if devant else b + a)
        q.pris = [False] * len(a) + [True] * len(b) if devant else [True] * len(b) + [False] * len(a)
        marque(dr, q.pris)
        dr.tag_positions_changed()
        q.crc = empreinte(dr)
    touche(p, objets)


def teinte(p, objets, f, trait, fond):
    """Donne ces couleurs aux traits et aux aplats pris ; None : on n'y touche pas"""
    for q in p.feuilles:
        dr = q.dessin(objets, f)
        for i in np.flatnonzero(q.pris).tolist():
            s = dr.strokes[i]
            if s.material_index == paint.FILL:
                if fond is not None:
                    s.fill_color = (*fond[:3], 1)
                    if bucket.D0 in dr.attributes:      # un dégradé devient une couleur unie
                        x, y, _t = dr.attributes[bucket.D0].data[i].vector
                        dr.attributes[bucket.D0].data[i].vector = x, y, 0
            elif trait is not None:
                for z in s.points:
                    z.vertex_color = (*trait[:3], 1)
        q.crc = empreinte(dr)
    touche(p, objets)


# ---------------------------------------------------------------- copier et coller
def _mesures(src, aller, k):
    """Ces traits, places et épaisseurs passées par « aller » et k"""
    out = {"sizes": list(src["sizes"]), "attrs": dict(src["attrs"])}
    for n, (kind, domain, v) in src["attrs"].items():
        if n in {"position", "handle_left", "handle_right"} or n in LIEUX:
            out["attrs"][n] = kind, domain, np.c_[aller(v[:, :2]), v[:, 2]].astype(np.float32)
        elif n == "radius":
            out["attrs"][n] = kind, domain, (v * k).astype(np.float32)
    return out


def taille(o):
    return max(abs(o.matrix_world.to_2x2().determinant()) ** .5, 1e-9)


def copie(scene, p, objets, f):
    """Les traits pris, en pixels de la compo : ils se collent à la même place, sur n'importe quel calque et n'importe quelle image. Le dessin copié ne change pas"""
    out = []
    for q in p.feuilles:
        x = objets[q.o]
        src = take(q.dessin(objets, f), np.flatnonzero(q.pris).tolist()) if q.L is None else _colonnes([t for t, d in zip(q.L, q.pris) if d])
        out.append((couleur.FLAG in x, _mesures(src, plane(x, scene)[0], taille(x))))
    return {"traits": sorted(out, key=lambda z: not z[0]), "zones": [plane(objets[p.o], scene)[0](z) for z in p.zones]}


def colle(scene, o, f, colis):
    """Pose une copie sur le dessin affiché → Prise de ce qui vient d'être collé"""
    c, neufs = next((x for x in calques(o) if x != o), None), {}
    cle_faite(o, cle(o, f))
    for est_couleur, src in colis["traits"]:
        x = c if est_couleur and c is not None and bucket.shown(c.data.layers[0], f) else o
        rang = next((i for i, l in enumerate(x.data.layers) if l == x.data.layers.active), 0)
        dr = bucket.shown(x.data.layers[rang], f)
        if dr is None:
            x.data.layers[rang].frames.new(f)
            dr = bucket.shown(x.data.layers[rang], f)
        rows = list(add(dr, _mesures(src, plane(x, scene)[1], 1 / taille(x))))
        trait_rempli.neufs(dr, rows)
        neufs.setdefault((x.name, rang), []).extend(rows)
    return tient(o, f, neufs, [plane(o, scene)[1](z) for z in colis["zones"]])


def tient(o, f, rows, zones):
    """Une prise faite de ces traits-là, déjà entiers. rows : {(calque, sous-calque): numéros}"""
    avant = Prise(o, cle(o, f))
    avant.zones = zones
    objets = {x.name: x for x in calques(o)}
    for (n, rang), R in rows.items():
        dr = bucket.shown(objets[n].data.layers[rang], f)
        q = Feuille(objets[n], rang, np.eye(3), dr)
        q.pris = [i in set(R) for i in range(len(dr.strokes))]
        avant.feuilles.append(q)
    p = prend(o, f, [], avant=avant)
    if p:
        pose(p, objets, f)
        touche(p, objets)
    return p
