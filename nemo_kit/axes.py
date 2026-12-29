"""Les axes réglables d'un texte écrit avec une police variable : graisse, largeur, inclinaison… Chacun est un réglage du calque, avec sa ligne et ses clés dans la timeline.
Les polices fixes dont les nœuds font le mélange sont rangées dans le projet : il se rend sans le kit."""
import hashlib
import json
import os
import tempfile
import bpy
from . import axes_noeuds, police_variable

CLE, TETE, ZONE, FAMILLE = "ak_axes", "ak_axe_", "ak_zone", "ak_graisses"      # sur le calque : la police et les axes réglés ; un réglage par axe. Sur une police fixe : de quel mélange elle est ; sur celle de départ : les graisses de sa famille
_lus = {}


def _octets(f):
    if f is None or f.filepath == "<builtin>":
        return b""
    if f.packed_file:
        return bytes(f.packed_file.data)
    try:
        with open(bpy.path.abspath(f.filepath, library=f.library), "rb") as q:
            return q.read()
    except OSError:
        return b""


def lus(f):
    """Les axes d'une police, ou une liste vide"""
    if f and FAMILLE in f:
        return [("wght", police_variable.MOTS["wght"], *json.loads(f[FAMILLE])[1])]
    k = (f.name, f.filepath, f.packed_file.size if f.packed_file else 0) if f else None
    if k not in _lus:
        _lus[k] = police_variable.axes(_octets(f))
    return _lus[k]


def choix(o):
    """Les axes réglés sur ce calque, tant qu'il écrit avec la même police"""
    if o.type != "FONT" or CLE not in o:                # un objet nul n'a pas de données
        return []
    try:
        police, L = json.loads(o[CLE])
    except ValueError:
        return []
    return L if o.data.font and o.data.font.name == police else []


def montres(o):
    return [f'["{TETE}{t}"]' for t in choix(o) if TETE + t in o]


def nom(p):
    """Le nom affiché d'un axe, depuis son chemin"""
    t = p[2 + len(TETE):-2]
    return police_variable.MOTS.get(t) or next((a[1] for L in _lus.values() for a in L if a[0] == t), t)


# ---------------------------------------------------------------- les polices du mélange
def _fixes(f, tags):
    """(numéro du mélange, les axes, leurs coudes, [(zone, police fixe)]), fabriqués une fois par projet"""
    if FAMILLE in f:
        num, _bornes, places = json.loads(f[FAMILLE])
        T, la = police_variable.tentes([0, *places]), {q.get(ZONE): q for q in bpy.data.fonts}
        L = [(T[x], la.get(f"{num}.{n}")) for n, x in enumerate(places)]
        if any(q is None for _z, q in L):
            raise police_variable.Refus("Une graisse de cette police n'est plus dans le projet")
        return num, lus(f), [[(-1.0, -1.0), (0.0, 0.0), (1.0, 1.0)]], L
    b = _octets(f)
    num = hashlib.sha1(b + ",".join(tags).encode()).hexdigest()[:10]
    v = police_variable.Variable(b, tags)
    out = []
    for n, z in enumerate(v.zones()):
        k = f"{num}.{n}"
        g = next((q for q in bpy.data.fonts if q.get(ZONE) == k and q.library is None), None)
        out.append((z, g or _range(f, k, n, v.police(z))))
    return num, v.axes, v.avar, out


def _range(f, k, n, b):
    """Une police fixe de plus dans le projet, faite de ces octets"""
    d = tempfile.mkdtemp()
    p = os.path.join(d, f"{k}.ttf")
    try:
        with open(p, "wb") as q:
            q.write(b)
        g = bpy.data.fonts.load(p)
        g.pack()
    finally:
        os.remove(p)
        os.rmdir(d)
    g.name, g[ZONE] = f"{f.name} · {n + 1}", k
    return g


def famille(f, ici, autres):
    """Fait d'une police fixe et des autres graisses de sa famille, {graisse: octets}, une police dont la graisse se règle. ici : sa graisse à elle"""
    b = _octets(f)
    if not autres or not police_variable.semblables([b, *autres.values()]):
        raise police_variable.Refus("Les graisses de cette police ne sont pas faites des mêmes points : elles ne se mélangent pas")
    lo, hi = min(ici, *autres), max(ici, *autres)
    num, places = hashlib.sha1(b + repr(sorted(autres)).encode()).hexdigest()[:10], []
    for n, g in enumerate(sorted(autres)):
        places.append((g - ici) / (hi - ici if g > ici else ici - lo))
        if not any(q.get(ZONE) == f"{num}.{n}" for q in bpy.data.fonts):
            _range(f, f"{num}.{n}", n, police_variable.meme_cadre(b, autres[g]))
    f[FAMILLE] = json.dumps([num, [lo, ici, hi], places])


def arbre(o):
    """Les nœuds de ce calque ; ils portent le numéro du mélange, et servent tant que la police et les axes n'ont pas changé"""
    f, tags = o.data.font, choix(o)
    k = f"{f.name}|{f.get(FAMILLE, '')}|{','.join(tags)}|{axes_noeuds.V}"
    g = next((q for q in bpy.data.node_groups if q.get(CLE) == k and q.library is None), None)
    if g is None:
        num, A, avar, L = _fixes(f, tags)
        g = axes_noeuds.arbre(num, A, avar, L, f)
        g[CLE] = k
    return g


def ajoute(o, tag):
    """Cet axe, en plus de ceux qu'on règle déjà → vrai si c'est nouveau"""
    if tag not in choix(o) and tag in {a[0] for a in lus(o.data.font)}:
        regle(o, [*choix(o), tag])
        return True
    return False


def regle(o, tags):
    """Choisit les axes qu'on règle sur ce texte ; à refaire ensuite avec fx.rebuild. Lève Refus quand la police ne s'y prête pas"""
    f, A = o.data.font, {a[0]: a for a in lus(o.data.font)}
    tags = [t for t in A if t in tags]
    if tags:
        _fixes(f, tags)                                 # refuse avant d'avoir rien touché
    for k in [k for k in o.keys() if k.startswith(TETE) and k[len(TETE):] not in tags]:
        from .courbes import _drop
        if o.animation_data and o.animation_data.action:
            _drop(o, f'["{k}"]')
        del o[k]
    o.pop(CLE, None)
    if tags:
        o[CLE] = json.dumps([f.name, tags])
    for t in tags:
        _t, mot, lo, mid, hi = A[t]
        if TETE + t not in o:
            o[TETE + t] = float(mid)
        o.id_properties_ui(TETE + t).update(min=lo, max=hi, soft_min=lo, soft_max=hi, default=mid, precision=0 if hi - lo > 20 else 2, description=mot)
