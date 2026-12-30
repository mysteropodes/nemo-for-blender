"""Les transitions du mode Edit, justes au rendu : un effet du kit, animé au début du plan qui arrive, pendant que le plan d'avant continue dessous.
Le débordement du plan d'avant est retiré avant chaque geste (denoue) et remis après (renoue) : entre les deux, chaque plan finit où il doit."""
from . import edit_clips as ec, fx, fx_pile, son_fondu
from .comp import pixels
from .courbes import _drop
from .fx_table import FX
from .reperes import T

SUR = "ak_passage_fait"                                 # sur l'objet : ce qui est écrit dans ses clés. g : le genre ; a, n : première image et longueur ; i : numéro de l'effet, 0 sans effet
ANIME = {"fondu": ("transfo", "opacite"), "volet": ("wipe", "fin"), "iris": ("iris", "rayon"), "lames": ("stores", "fin"), "eventail": ("radial", "fin"), "paves": ("blocks", "fin"), "pousse": ("transfo", "px")}


def lit(c):
    """(genre, secondes) de la transition de ce plan, ou None"""
    return (str(c.passage["g"]), float(c.passage["d"])) if c.passage else None


def note(k, genre, secondes):
    """Demande cette transition au début du plan ; renoue la fabrique"""
    if genre == "coupe":
        k.pop(ec.PASSAGE, None)
    else:
        k[ec.PASSAGE] = {"g": genre, "d": float(secondes)}


def sans_effet(k, i):
    """Retire l'effet numéro i : d'abord ce qui lit ses réglages, puis ses réglages"""
    L = fx_pile.stack(k)
    if any(q[0] == i for q in L):
        fx.save(k, [q for q in L if q[0] != i])
        fx.drop(k, i)


def _defait(k):
    q = k.get(SUR)
    if q is None:
        return
    i = int(q["i"])
    if i:
        p = fx_pile.path(i, ANIME[q["g"]][1])
        if T().curves_for(k, p):
            _drop(k, p)
        sans_effet(k, i)
    son_fondu.met(k, son_fondu.DEBUT, 0)
    del k[SUR]


def _valeurs(scene, genre):
    """(réglages fixes, valeur au départ, valeur à l'arrivée) de l'effet"""
    w, h = pixels(scene)
    if genre == "fondu":
        return {}, 0.0, 100.0
    if genre == "iris":
        return {"sens": 1.0, "points": 64.0}, 0.0, (w * w + h * h) ** .5 / 2 + 4
    if genre == "pousse":
        return {}, float(w), 0.0
    return {"doux": 0.0, **({"largeur": w / 10} if genre == "lames" else {"largeur": w / 16, "hauteur": w / 16} if genre == "paves" else {})}, 100.0, 0.0


def _fait(context, scene, c, genre, n):
    """Écrit la transition dans le plan : son effet et ses deux clés"""
    k = c.k
    q = k.get(SUR)
    if q is not None and (q["g"], q["a"], q["n"]) == (genre, c.a, n):
        return
    _defait(k)
    if c.son:
        son_fondu.met(k, son_fondu.DEBUT, n)
        k[SUR] = {"g": genre, "a": c.a, "n": n, "i": 0}
        return
    kind, cle = ANIME[genre]
    if not fx_pile.fits(k, kind):
        k[SUR] = {"g": genre, "a": c.a, "n": n, "i": 0}
        return
    i = fx.add(context, k, kind)
    if i is None:
        k[SUR] = {"g": genre, "a": c.a, "n": n, "i": 0}
        return
    Q = {q[0]: q for q in FX[kind][3]}
    fixes, a, b = _valeurs(scene, genre)
    for nom, v in fixes.items():
        fx.set_param(k, i, Q[nom], v)
    p = fx_pile.path(i, cle)
    for f, v in ((c.a, a), (c.a + n, b)):
        k[fx_pile.prop(i, cle)] = v
        k.keyframe_insert(p, frame=f)
    for fc in T().curves_for(k, p):
        for q in fc.keyframe_points:
            q.interpolation = "SINE" if genre == "pousse" else "LINEAR"
            q.easing = "EASE_IN_OUT"
        fc.update()
    k[SUR] = {"g": genre, "a": c.a, "n": n, "i": i}


def denoue(scene):
    """Chaque plan reprend sa vraie fin"""
    ec.sale(scene)
    for c in ec.lis(scene).clips:
        if c.k and c.k.get(ec.QUEUE):
            q = int(c.k[ec.QUEUE])
            del c.k[ec.QUEUE]
            a, b = T().span_of(c.k, scene)
            T().set_span(c.k, a, b - q)
            son_fondu.met(c.k, son_fondu.FIN, 0)
    ec.sale(scene)


def renoue(context, scene):
    """Refait les transitions là où sont maintenant les plans"""
    ec.sale(scene)
    m = ec.lis(scene)
    for c in m.clips:
        if c.k is None:
            continue
        t = lit(c)
        if t is None or t[0] not in ANIME:
            _defait(c.k)
            continue
        n = max(1, min(round(t[1] * m.ips), (c.b - c.a + 1) // 2))
        _fait(context, scene, c, t[0], n)
        p = next((q for q in m.clips if q.son == c.son and q.piste == c.piste and q.b == c.a - 1 and q.k), None)
        if p:
            ec.borne(scene, p, p.a, p.b + n)
            p.k[ec.QUEUE] = n
            if c.son:
                son_fondu.met(p.k, son_fondu.FIN, n)
    ec.sale(scene)


class geste:
    """« with geste(context, scene): » autour de toute retouche d'un montage"""

    def __init__(self, context, scene):
        self.context, self.scene = context, scene

    def __enter__(self):
        denoue(self.scene)
        return self

    def __exit__(self, *_a):
        ec.accorde(self.scene)
        renoue(self.context, self.scene)
        ec.accorde(self.scene)
        return False
