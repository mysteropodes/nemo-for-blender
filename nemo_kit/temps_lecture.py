"""Le temps d'un dossier : lire quelle image de son contenu il montre. Ne change rien au projet ; le principe est dit dans folder_time.py"""
import math
import bpy
from . import dossier
from .reperes import T

KEY, PATH = "ak_remap", '["ak_remap"]'
NOW, CASE, ZERO, WAS = "ak_image", "ak_case", "ak_zero", "ak_avant"        # sur le contrôle : image lue, case lue (entière), image du temps 0, durée d'avant
FLAG = "ak_temps"                                       # sur la compo : au moins un dossier y est remappé
REEL = "ak_reelle"                                      # sur une scène de passage du rendu (fusion.py) : la compo dont elle montre une tranche
GP = "Temps du dossier"                                 # sans « AK » : fx_geo refait tous ceux qui commencent ainsi


# ---------------------------------------------------------------- lecture
def on_(k):
    """Ce contrôle de dossier est-il remappé ?"""
    return k is not None and KEY in k and dossier.is_ctl(k)


def ghost(d):
    """Pilote posé ici, à la place d'une courbe de clés"""
    v = d.driver.variables
    return d.driver.type == "SUM" and len(v) == 1 and v[0].name == NOW


def rate(scene, k=None):
    """Images par seconde de la compo ; pour une compo posée (comp_layer.py), celles de son origine"""
    if k is not None and "ak_cp_ips" in k:
        return k["ak_cp_ips"]
    return scene.render.fps / scene.render.fps_base


def image(k, f, scene=None):
    """Image du dossier lue quand on est à l'image f de ce qui le contient"""
    ad, v = k.animation_data, float(k[KEY])
    fc = next((d for d in ad.drivers if d.data_path == PATH and not ghost(d)), None) if ad else None
    fc = fc or next((c for c in T().curves_of(k) if c.data_path == PATH), None)
    if fc is not None and (len(fc.keyframe_points) or len(fc.modifiers)):
        v = fc.evaluate(f)
    x = v * rate(scene or bpy.context.scene, k) + k.get(ZERO, 1)
    return round(x) if abs(x - round(x)) < .002 else x


def neutral(k, scene):
    """Ce dossier lit-il chaque image au moment où elle passe ? Rien à piloter alors : une compo posée au début se règle comme si elle était ouverte"""
    ad, r, z = k.animation_data, rate(scene, k), k.get(ZERO, 1)
    if ad is None or any(d.data_path == PATH for d in ad.drivers):
        return False
    fc = next((c for c in T().curves_of(k) if c.data_path == PATH), None)
    P = fc.keyframe_points if fc is not None and not fc.modifiers and not fc.mute and fc.extrapolation == "LINEAR" else ()
    return len(P) > 1 and all(q.interpolation == "LINEAR" and abs(q.co.y * r + z - q.co.x) < .002 for q in P)


def _open(scene):
    """Dossiers qui montrent leur temps propre : celui qu'on a ouvert seul, et ceux qui le contiennent"""
    d = dossier.inside(scene)
    return set() if d is None else {d, *(c for c in scene.collection.children_recursive if d in c.children_recursive)}


def sources(scene):
    """{calque: contrôle dont il suit le temps}, pour les calques d'un dossier remappé"""
    out, free = {}, _open(scene)

    def walk(c, k):
        if k is not None:
            for o in c.objects:
                out[o] = k
        for q in c.children:
            x = dossier.ctl(q)
            walk(q, x if on_(x) and q not in free and not ("ak_cp" in x and neutral(x, scene)) else k)
    walk(scene.collection, None)
    return out


def used(scene):
    return FLAG in scene


def clock(scene, f):
    """Fonction calque → image de son dossier, quand la compo est à l'image f"""
    while scene.get(REEL):                              # une tranche tient ses calques en vrac : leurs dossiers se lisent dans la compo
        scene = scene[REEL]
    if FLAG not in scene:
        return lambda o: f
    out, free = {}, _open(scene)

    def walk(c, t):
        if t != f:
            for o in c.objects:
                out[o] = t
        for q in c.children:
            x = dossier.ctl(q)
            walk(q, image(x, t, scene) if on_(x) and q not in free else t)
    walk(scene.collection, f)
    return lambda o: out.get(o, f)


def chain(scene, o):
    """Dossiers remappés qui contiennent ce calque, du plus loin au plus proche"""
    if FLAG not in scene:
        return []
    free = _open(scene)

    def walk(c, ks):
        if o.name in c.objects and c.objects[o.name] == o:
            return ks
        for q in c.children:
            x = dossier.ctl(q)
            if (r := walk(q, [*ks, x] if on_(x) and q not in free else ks)) is not None:
                return r
    return walk(scene.collection, []) or []


def when(scene, o, f):
    """Image de la compo, parfois entre deux, où ce calque est à son image f. None : il n'y passe jamais"""
    ks, last = chain(scene, o), None

    def own(g):
        for k in ks:
            g = image(k, g, scene)
        return g
    if not ks:
        return f
    for g in range(scene.frame_start, scene.frame_end + 1):
        v = own(g)
        if abs(v - f) < .01:
            return g
        if last is not None and (last - f) * (v - f) < 0:
            return g - 1 + (f - last) / (v - last)
        last = v
    return None


def case(x):
    """La case qui contient cette image : 12,7 est encore dans la 12"""
    return math.floor(x + .002)


def sealed(scene):
    """Calques qui ne bougent pas quand leur dossier se déplace dans la timeline : le dossier remappé les lit où qu'il soit"""
    return {o for c in scene.collection.children_recursive if on_(dossier.ctl(c)) for o in c.all_objects} if FLAG in scene else set()


BAR = "\x00BAR"


def lags(scene):
    """{identité: images à ajouter à son temps pour l'écrire à celui de la timeline}, pour ce que contient une compo posée plus tôt ou plus tard, à vitesse normale. La clé (identité,) est celle d'une barre : posée dans son dossier, elle n'est pas à l'heure de ce qu'elle contient.
    Ailleurs (dossier remappé, vitesse changée, image figée), les calques restent écrits à leur propre temps, avec une seconde tête de lecture"""
    if FLAG not in scene or scene.ak_2d:
        return {}
    out, free = {}, _open(scene)

    def shift(x, d):
        a, b = T().span_of(x, scene)
        D = [image(x, f, scene) - f for f in {a, (a + b) // 2, b}]
        return d - round(D[0]) if max(D) - min(D) < .01 and abs(D[0] - round(D[0])) < .01 else None

    def walk(c, d):
        for o in c.objects:
            out[o.session_uid] = d or 0
        for q in c.children:
            x, n = dossier.ctl(q), d
            out[q.session_uid] = d or 0
            if x:
                out[x.session_uid,] = d or 0
                if d is not None and on_(x) and q not in free:
                    n = shift(x, d) if "ak_cp" in x else None
            walk(q, n)
    walk(scene.collection, 0)
    return out


def steady(k, scene):
    """Cette compo posée joue-t-elle d'un bout à l'autre à sa vitesse normale ?"""
    a, b = T().span_of(k, scene)
    D = [image(k, f, scene) - f for f in {a, (a + b) // 2, b}]
    return "ak_cp" in k and on_(k) and max(D) - min(D) < .01


def slide(o, scene, chain):
    """Décalage à retirer à un son pour l'entendre au bon moment : [(décalage, dossier)] du plus proche au plus loin. None si le temps est étiré, retourné ou figé"""
    out, free = [], _open(scene)
    for c in chain:
        k, d = dossier.ctl(c), 0
        if on_(k) and c not in free:
            a, b = T().span_of(k, scene)
            D = [image(k, f, scene) - f for f in {a, (a + b) // 2, b}]
            if max(D) - min(D) > .51:
                return None
            d = round(D[0])
        out.append((d, k))
    return out


def heads(context, p, X, rows, subs, seen, u, color):
    """Dans un dossier remappé, une seconde tête de lecture montre l'image que ses calques sont en train de jouer"""
    s = context.scene
    if FLAG not in s:
        return
    f = s.frame_current
    at, where = clock(s, f), {}
    for o, y0, y1 in [(o, y0, y1) for _i, o, y0, y1 in rows] + [(o, y0, y1) for o, q, y0, y1, _c in subs if isinstance(o, bpy.types.Object) and not (dossier.is_ctl(o) and q == PATH)]:
        if seen(y0, y1):
            g = at(o)
            if g != f and not T().late(o):              # une compo simplement décalée s'écrit au temps de la timeline
                a, b = where.get(g, (y0, y1))
                where[g] = min(a, y0), max(b, y1)
    for g, (y0, y1) in where.items():
        x = X(g)
        p.rect(x - u(.75), y0, x + u(.75), y1, color)
        p.dot(x, y1 - u(3), u(3), color)


# ---------------------------------------------------------------- le contrôle
def _var(d, name, ident, path, kind="OBJECT"):
    v = d.variables.new()
    v.name = name
    if kind != "OBJECT":
        v.targets[0].id_type = kind
    v.targets[0].id, v.targets[0].data_path = ident, path


def _driver(who, path, i=None):
    fc = who.driver_add(path) if i is None else who.driver_add(path, i)
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    return fc
