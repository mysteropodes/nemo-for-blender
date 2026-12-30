"""Réglages exposés : ce qu'une compo laisse régler de l'extérieur, exemplaire par exemplaire (docs/REGLAGES_EXPOSES.md).
La liste est rangée dans la compo d'origine : un nom, un numéro qui ne resservira pas, et les calques commandés. Ici : lire et écrire une valeur, dans les unités de Blender ou dans celles qu'on affiche ; exposer, retirer, ranger.
Ce qu'en fait chaque exemplaire est dans expose_habit.py."""
import math
import bpy
from bpy.props import BoolProperty, CollectionProperty, FloatProperty, IntProperty, PointerProperty, StringProperty
from . import aplats, expr_notes, fx_noeuds, fx_pile, fx_table, fx_unites, jeu, liens_lus, parents_lus, rive_options, source_text, temps_lecture, temps_video, traj_cles
from .comp import PX
from .comp_lien import source
from .comp_lu import comp_of
from .reperes import OPA, ROT, T, comps, fr, scenes

HEAD = fx_pile.EXPO                                     # sur un exemplaire : ses valeurs, « ak_rg1 », « ak_rg2 »…
COL, TXT, IMG, POL = "COL", "TXT", "IMG", "POL"        # la couleur, le texte, l'image et la police d'un calque : pas de chemin fixe, on les retrouve à chaque fois
NUS = (TXT, IMG, POL)                                   # ni courbe ni pilote : une valeur, et c'est tout
FLAT = {"TXT", "IMG", "POL", "MENU"}                          # ce qui n'a pas de clés


class AK_ExposeCible(bpy.types.PropertyGroup):
    calque: PointerProperty(type=bpy.types.Object)
    chemin: StringProperty()
    axes: StringProperty()                              # « 01 » : X et Y ; vide : tout


class AK_Expose(bpy.types.PropertyGroup):
    num: IntProperty()
    nom: StringProperty(name="Nom", description="Le nom montré sur chaque exemplaire")
    genre: StringProperty()                             # NUM, VEC, COL, TXT, IMG, POL, CASE ou MENU
    groupe: StringProperty(name="Groupe", description="Les réglages d'un même groupe se rangent ensemble. Vide : hors groupe")
    unite: StringProperty()                             # x pixels, p pourcentage, a angle
    borne: BoolProperty(name="Limites", description="Empêche de dépasser ces deux valeurs")
    bas: FloatProperty(name="Au moins")
    haut: FloatProperty(name="Au plus", default=100)
    remplir: BoolProperty(name="Remplir la place", description="L'image de remplacement couvre toute la place de l'ancienne, quitte à perdre ses bords. Sinon, elle y tient tout entière")
    cibles: CollectionProperty(type=AK_ExposeCible)


# ---------------------------------------------------------------- un calque, dans les unités de Blender
def block(o, p):
    """(bloc de données, chemin) où cette valeur est vraiment rangée, ou None"""
    if p == COL:
        n = aplats.color_source(o)
        return (n.id_data, f'nodes["{n.name}"].outputs[0].default_value') if n and n.type == "RGB" else None
    return o, p


def _axes(axes):
    return [int(i) for i in axes]


def raw(o, p, axes=""):
    """La valeur telle que Blender la tient, None si elle n'existe pas (plus)"""
    if p == TXT:
        return o.data.body if o.type == "FONT" else None
    if p == POL:
        return o.data.font if o.type == "FONT" else None
    if p == IMG:
        n = fx_noeuds.image_node(o)
        return n.image if n else None
    if p == OPA:
        return float(o.get("ak_opacite", 100.0))
    q = block(o, p)
    if q is None:
        return None
    try:
        v = q[0].path_resolve(q[1])
    except (ValueError, TypeError):
        return None
    if hasattr(v, "__len__") and not isinstance(v, str):
        v = [float(x) for x in v]
        return [v[i] for i in _axes(axes)] if axes else v
    return v


def same(a, b):
    """Deux valeurs égales, à la précision de Blender près"""
    if hasattr(a, "__len__") and not isinstance(a, str):
        return hasattr(b, "__len__") and len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))
    return a == b


def put(o, p, axes, v):
    """Écrit la valeur, sans rien toucher si elle y est déjà → a-t-elle changé ?"""
    if same(raw(o, p, axes), v):
        return False
    if p == TXT:
        o.data.body = v
        return True
    if p == POL:
        o.data.font = v
        o.update_tag()
        return True
    if p == OPA:
        T().prepare_opacity(o)
    q = block(o, p)
    if p.startswith('["') and isinstance(v, (bool, int, float)):
        o[p[2:-2]] = type(o[p[2:-2]])(v)
        s = fx_pile.spec(o, p)
        if s and any((s[1], x[0]) in fx_table.CHOICE for x in fx_table.FX[s[1]][3]):      # une liste change le montage de l'effet
            from . import fx
            fx.rebuild(o)
    else:
        t = q[0].path_resolve(q[1])
        for k, i in enumerate(_axes(axes) if axes else range(len(v))):
            t[i] = v[k]
    q[0].update_tag()
    o.update_tag()
    return True


def tracks(o, p):
    """Les courbes de clés de cette propriété"""
    q = block(o, p) if p not in NUS else None
    return [c for c in T().curves_of(q[0]) if c.data_path == q[1] and len(c.keyframe_points)] if q else []


def pilots(o, p):
    """Ses pilotes, sauf ceux qui ne font que lire ses clés à l'heure d'un dossier"""
    q = block(o, p) if p not in NUS else None
    ad = q[0].animation_data if q else None
    return [d for d in ad.drivers if d.data_path == q[1] and not temps_lecture.ghost(d)] if ad else []


def moving(o, p):
    """Cette valeur change-t-elle dans le temps ? Un texte, par ses clés de texte"""
    return source_text.KEY in o if p == TXT else bool(tracks(o, p) or pilots(o, p))


def still(o, p, axes=""):
    """Une valeur de l'original qui ne dépend pas de l'image où l'on est : celle de sa première clé. None si un autre exemplaire la commande"""
    v = raw(o, p, axes)
    if p in NUS or v is None:
        return v
    if pilots(o, p):
        return None
    for c in tracks(o, p):
        x = c.keyframe_points[0].co.y
        if not isinstance(v, list):
            return type(v)(x)
        i = _axes(axes).index(c.array_index) if axes and str(c.array_index) in axes else None if axes else c.array_index
        if i is not None:
            v[i] = x
    return v


# ---------------------------------------------------------------- les unités affichées
def deep(o):
    """Le calque d'où vient ce reflet, au bout de la chaîne"""
    for _ in range(12):
        s = source(o)
        if s is None:
            break
        o = s
    return o


def coef(o, p, i, unit=""):
    """(a, b) : valeur de Blender = a × valeur affichée + b. La position se compte dans la compo du calque, depuis son coin haut gauche"""
    if p == "location":
        o = deep(o)
        r, up = next(iter(scenes(o)), bpy.context.scene).render, parents_lus.up(o)
        return (1 / PX, 0.0 if up else -r.resolution_x / 2 / PX) if i == 0 else (-1 / PX, 0.0 if up or i == 2 else r.resolution_y / 2 / PX)
    if p == "scale":
        return .01, 0.0
    if p == ROT:
        return (1.0 if i == 0 else -1.0), 0.0
    return (180 / math.pi if unit == "a" else 1.0), 0.0


def to_view(e, o, p, axes, v):
    """De Blender à l'exemplaire"""
    if e.genre == "NUM":
        i = int(axes[0]) if axes else 0
        a, b = coef(o, p, i, e.unite)
        return ((v[0] if isinstance(v, list) else v) - b) / a
    if e.genre == "VEC":
        return [(x - b) / a for x, i in zip(v, _axes(axes)) for a, b in [coef(o, p, i, e.unite)]]
    return bool(v) if e.genre == "CASE" else int(v) if e.genre == "MENU" else v


def from_view(e, o, p, axes, v):
    """De l'exemplaire à Blender"""
    if e.genre == "NUM":
        L = [a * v + b for i in (_axes(axes) or [0]) for a, b in [coef(o, p, i, e.unite)]]
        return L if axes else L[0]
    if e.genre == "VEC":
        return [a * x + b for x, i in zip(v, _axes(axes)) for a, b in [coef(o, p, i, e.unite)]]
    if e.genre == "CASE":
        return float(v)
    return [float(x) for x in v] if e.genre == "COL" else v


# ---------------------------------------------------------------- la liste d'une compo
def key(e):
    return f"ak_rg{e.num}"


def path(e):
    return f'{HEAD}{e.num}"]'


def live(s, e):
    """Les cibles dont le calque est toujours dans la compo"""
    here = s.objects
    return [c for c in e.cibles if c.calque is not None and c.calque.name in here and raw(c.calque, c.chemin, c.axes) is not None]


def listed(s):
    """Les réglages qui commandent encore quelque chose"""
    return [e for e in s.ak_expose if live(s, e)]


def value(s, e):
    """La valeur de l'original, dans les unités affichées"""
    c = next(iter(live(s, e)), None)
    v = still(c.calque, c.chemin, c.axes) if c else None
    return None if v is None else to_view(e, c.calque, c.chemin, c.axes, v)


def of(k, p):
    """Le réglage derrière une propriété d'un exemplaire, ou None"""
    s = comp_of(k) if isinstance(k, bpy.types.Object) and p.startswith(HEAD) else None
    return next((e for e in s.ak_expose if path(e) == p), None) if s else None


def named(k, p):
    e = of(k, p)
    return e.nom if e else ""


def flat(e):
    """Un réglage sans clés sur l'exemplaire. Le numéro d'un jeu de dessins vient d'un menu, mais c'est un vrai nombre : il en prend"""
    return e.genre in FLAT and not (e.genre == "MENU" and any(c.calque is not None and jeu.lu(c.calque) and jeu.chemin(c.calque) == c.chemin for c in e.cibles))


def paths(k):
    """Les réglages d'un exemplaire qui ont leur ligne dans la timeline"""
    s = comp_of(k)
    return [path(e) for e in listed(s) if not flat(e) and key(e) in k] if s and len(s.ak_expose) else []


def words(k, p):
    """[(axe, texte)] d'un réglage d'exemplaire, pour la timeline"""
    e = of(k, p)
    if e is None or e.genre == "COL" or key(e) not in k:
        return []
    v, u = k[key(e)], {"p": " %", "a": "°"}.get(e.unite, "")
    if e.genre == "CASE":
        return [(None, "Oui" if v else "Non")]
    if e.genre == "MENU":
        return [(None, dict(choices(comp_of(k), e)).get(v, str(v)))]
    f = (lambda x: fr(math.degrees(x)) + u) if e.unite == "a" else (lambda x: fr(x) + u)
    return [(i, f(x)) for i, x in enumerate(v)] if e.genre == "VEC" else [(None, f(v))]


def number(k, p, i):
    """Un nombre à tirer dans la timeline ; un angle, en degrés"""
    e, v = of(k, p), k.get(p[2:-2], 0)
    v = v[i or 0] if hasattr(v, "__len__") else v
    return math.degrees(v) if e and e.unite == "a" else float(v)


def set_number(k, p, i, v):
    e = of(k, p)
    if e is not None and e.genre == "MENU" and not flat(e):
        k[key(e)] = max(1, min(len(choices(comp_of(k), e)), round(v)))
        k.update_tag()
    if e is None or e.genre not in ("NUM", "VEC"):
        return
    v = max(e.bas, min(e.haut, v)) if e.borne else v
    v = math.radians(v) if e.unite == "a" else v
    if e.genre == "VEC":
        k[key(e)][i or 0] = v
    else:
        k[key(e)] = v
    k.update_tag()


def choices(s, e):
    """[(valeur, texte)] d'un menu"""
    c = next(iter(live(s, e)), None)
    q = fx_pile.spec(c.calque, c.chemin) if c else None
    if q is None:
        return []
    L = fx_table.CHOICE.get((q[1], q[2][0]))
    return list(enumerate(L)) if L else list(enumerate(fx_pile.items(c.calque, q[0]), 1))


def find(s, o, p, axes=None):
    """Le réglage qui commande déjà cette propriété"""
    return next((e for e in s.ak_expose for c in e.cibles if c.calque == o and c.chemin == p and (axes is None or not axes or not c.axes or set(axes) & set(c.axes))), None)


# ---------------------------------------------------------------- exposer
def shape(o, p, ci=None):
    """(genre, unité, axes, limites) d'une propriété, ou None"""
    if p == COL or p in NUS:
        return p, "", "", None
    if p == OPA:
        return "NUM", "p", "", (0, 100)
    if p in ("location", "scale", ROT):
        L = comps(o, p) if ci is None else [ci]
        axes = "".join(map(str, L))
        one = len(L) == 1 or p == "scale" and not o.ak_scale_free and len({round(o.scale[i], 5) for i in L}) == 1
        return "NUM" if one else "VEC", {"location": "x", "scale": "p", ROT: "a"}[p], axes, None
    s = fx_pile.spec(o, p)
    if s is None:
        return None
    _i, kind, q = s
    if (kind, q[0]) in fx_table.CHOICE or (kind, q[0]) == ("menu", "choix"):
        return "MENU", "", "", None
    if (kind, q[0]) == ("check", "case"):
        return "CASE", "", "", None
    if q[2] == fx_table.C:
        return "COL", "", "", None
    f, lim = fx_unites.family(kind, q), (q[4], q[5]) if len(q) > 5 else (None, None)
    return "NUM", "a" if f == "a" else "x" if f == "x" else "p" if f else "", "", lim if None not in lim and f != "a" else None


def why_not(o, p):
    """Pourquoi ce réglage ne s'expose pas, ou une phrase vide"""
    s = fx_pile.spec(o, p)
    if s and rive_options.CLE in o:
        return "Un calque Rive calcule ses images une fois pour tous les exemplaires : dupliquer plutôt la compo"
    if s and (s[2][2] in fx_table.FREE or (s[1], s[2][0]) in fx_table.STILL):
        return "Ce réglage reconstruit l'effet : il reste le même sur tous les exemplaires"
    if p == TXT and expr_notes.rec(o, expr_notes.TEXT) or p != COL and p not in NUS and (expr_notes.on(o, p) or liens_lus.drivers(o, p)):
        return "Une expression commande ce réglage : exposer plutôt ce qu'elle lit"
    if p == "location" and traj_cles.on(o):
        return "Cette position suit une trajectoire courbe : le chemin et la valeur se contrediraient"
    v = raw(o, p)
    if p == IMG and v is not None and (temps_video.BAS in o or v.source not in {"FILE", "GENERATED", "MOVIE", "SEQUENCE"}):
        return "Cette vidéo passe par des images de ralenti calculées pour elle : retirer le ralenti fluide, puis l'exposer"
    return "" if v is not None and shape(o, p) else "Ce réglage ne s'expose pas"


def default_name(o, p, ci=None):
    from .comp_lien import title
    n = title(o)
    return n if p in (TXT, IMG) else f"{n} : {'Police' if p == POL else 'Couleur' if p == COL else fx_pile.label(o, p, ci)}"


def add(s, targets, name=""):
    """Expose un réglage : targets, [(calque, propriété, axe ou None)] qui prendront tous la même valeur → (réglage, ou None ; pourquoi)"""
    bad = next((w for o, p, _i in targets for w in [why_not(o, p)] if w), "")
    if bad:
        return None, bad
    o, p, ci = targets[0]
    genre, unit, axes, lim = shape(o, p, ci)
    old = find(s, o, p, axes)
    if old is not None:
        return old, "Déjà exposé"
    s["ak_expose_n"] = n = max([s.get("ak_expose_n", 0), *(e.num for e in s.ak_expose)]) + 1
    e = s.ak_expose.add()
    e.num, e.nom, e.genre, e.unite = n, name or default_name(o, p, ci), genre, unit
    if lim:
        e.borne, e.bas, e.haut = True, *lim
    for o, p, i in targets:
        c = e.cibles.add()
        c.calque, c.chemin, c.axes = o, p, shape(o, p, i)[2]
    return e, ""


def drop(s, e):
    s.ak_expose.remove(next(i for i, q in enumerate(s.ak_expose) if q.num == e.num))


def groups(s):
    """[(groupe, [réglages])], comme on les montre : un groupe se place d'après son premier réglage"""
    out = {}
    for e in listed(s):
        out.setdefault(e.groupe.strip(), []).append(e)
    return list(out.items())


def move(s, e, d):
    """Monte ou descend d'un cran dans son groupe ; au bout, c'est le groupe entier qui bouge"""
    G = [[q.num for q in L] for _n, L in groups(s)]
    g = next(L for L in G if e.num in L)
    i, j = g.index(e.num), G.index(g)
    if 0 <= i + d < len(g):
        g[i], g[i + d] = g[i + d], g[i]
    elif 0 <= j + d < len(G):
        G[j], G[j + d] = G[j + d], G[j]
    else:
        return False
    for to, n in enumerate(n for L in G for n in L):
        s.ak_expose.move(next(i for i, q in enumerate(s.ak_expose) if q.num == n), to)
    return True


def home(o):
    """(calque d'origine, compo) où exposer un réglage de ce calque : pour le reflet d'une compo posée, chez son original"""
    x = source(o)
    if x is not None:
        return x, next(iter(scenes(x)), None)
    return o, next(iter(scenes(o)), None)


def handed(k, p):
    """Un réglage d'exemplaire exposé à son tour : les calques qu'il commande ici, dans la compo qui contient cet exemplaire"""
    from .comp_lien import links, scan
    s, e = comp_of(k), of(k, p)
    where = next(iter(scenes(k)), None)
    if e is None or where is None:
        return []
    back = {x: m for m, x in links(s, scan(where, k)).items()}
    return [(back[c.calque], c.chemin, int(c.axes) if len(c.axes) == 1 else None) for c in live(s, e) if c.calque in back]


classes = (AK_ExposeCible, AK_Expose)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_expose = CollectionProperty(type=AK_Expose)


def unregister():
    del bpy.types.Scene.ak_expose
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
