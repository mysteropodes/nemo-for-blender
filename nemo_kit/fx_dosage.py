"""Combien un effet dosé compte en chaque point : écrit une fois, pour la matière d'un calque, sa géométrie et le composite d'un calque d'effets.
Une place se compte en pixels depuis le centre, y vers le bas. Les réglages sont dans fx_dosage_lu.py."""
from .comp import PX
from .fx_dosage_lu import AUCUNE, CLES, DESSINEE, ELLIPSE, FORCE, RECTANGLE, cle, lue, marque, on, sorte      # noqa: F401 : lue et marque servent à fx_build
from .fx_noeuds import attr, chained
from .fx_plus import N, here


def part(net, v, zone, x, y, dessin=None):
    """Combien l'effet compte ici, de 0 à 1. v(réglage) → nombre ; x, y : la place ; zone : sorte() ; dessin : ce que vaut le masque dessiné"""
    k = (v(FORCE) * .01).least(0).most(1)
    g, tourne = zone
    if g == AUCUNE:
        return k
    if g == DESSINEE:
        z = dessin
    else:
        dx, dy, t = x - v("z_x"), y - v("z_y"), v("z_angle").rad()
        c, s = t.cos(), t.sin()
        u, w = dx * c + dy * s, dy * c - dx * s
        a, b = (v("z_l") * .5).least(.01), (v("z_h") * .5).least(.01)
        if g == ELLIPSE:                                # l'écart au bord, mesuré le long du rayon
            loin, r = (u * u + w * w).root(), ((u / a) ** 2 + (w / b) ** 2).root().least(1e-4)
            bord = loin / r * (1 - r)
        else:
            p, q = abs(u) - a, abs(w) - b
            dehors = (p.least(0) ** 2 + q.least(0) ** 2).root()
            bord = -(dehors + p.least(q).most(0))
        doux = v("z_doux").least(1)              # au moins un pixel : un bord net, sans escalier
        z = (bord / doux + .5).least(0).most(1)
        z = z * z * (3 - z * 2)
    return k * (1 - z if tourne else z)


def matiere(net, i, zone, home=None):
    """Dans une matière"""
    x, y = here(net, home) if zone[0] in (ELLIPSE, RECTANGLE) else (None, None)
    dessin = N(net, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=f"ak_mz{i}").outputs["Fac"]) if zone[0] == DESSINEE else None
    return part(net, lambda k: N(net, attr(net, cle(i, k))), zone, x, y, dessin)


def du_calque(net, o, i, home=None):
    """La part de l'effet i, là où le dossier ou le calque l'a posé ; None s'il n'est pas dosé"""
    return matiere(net, i, sorte(o, i), home) if on(o, i) else None


def mele(net, k, avant, apres, relue=False):
    """Une couleur entre les deux ; on sait revenir à celle d'avant (fx_noeuds.clean), par l'effet si elle est relue à part"""
    n = chained(net("ShaderNodeMix", data_type="RGBA"), 7 if relue else 6)
    for s, v in ((0, k.v), (6, avant), (7, apres)):
        net.put(n.inputs[s], v)
    return n.outputs[2]


def trou(net, k, h):
    """Ce qu'un effet laisse voir, quand il ne compte que pour k"""
    return (1 - k * (1 - N(net, h))).v


def melange(net, k, avant, apres, trous, relue=False):
    """→ (couleur, trous) d'un effet qui ne compte que pour k. Ce qu'il a creusé pèse moins dans la couleur"""
    trous = [h for h in trous if h is not None]
    pese = k
    if trous and apres != avant:
        reste = N(net, trous[0])
        for h in trous[1:]:
            reste = reste * N(net, h)
        pese = k * reste / (1 - k * (1 - reste)).least(1e-4)
    return mele(net, pese, avant, apres, relue) if apres != avant else avant, [trou(net, k, h) for h in trous]


# ---------------------------------------------------------------- la géométrie
ENTREES = tuple((k, f"Dosage {k}") for k in CLES)       # leurs prises dans un groupe de géométrie : des noms qui ne se traduisent pas


def moins(body, zone, deform):
    """La même déformation, dont chaque point ne fait qu'une partie du chemin"""
    def run(net, geo, I, how=None):
        vrai = how or deform

        def dose(net, geo, mat, offset):
            def chemin(p):
                g = net("ShaderNodeSeparateXYZ", {0: p}).outputs
                k = part(net, lambda n: N(net, I[f"Dosage {n}"]), zone, N(net, g[0]) * PX, N(net, g[1]) * -PX)
                return net.vec("MULTIPLY", offset(p), net.xyz(k.v, k.v, k.v))
            return vrai(net, geo, mat, chemin)
        if hasattr(vrai, "frame"):                      # le cadre du dossier d'où vient l'effet (fx_geo.from_home)
            dose.frame = vrai.frame
        return body(net, geo, I, dose)
    return run


# ---------------------------------------------------------------- le composite
def image(net, o, i, scene, avant, apres, lit):
    """L'image entière, entre avant et après l'effet. lit(nom) → un nombre qui suit ce réglage du calque"""
    return net.mix(ecran(net, o, i, scene, avant, lit), avant, apres) if on(o, i) else apres


def ecran(net, o, i, scene, avant, lit):
    """La part de l'effet i en chaque point de l'image « avant »"""
    zone, x, y = sorte(o, i), None, None
    if zone[0] in (ELLIPSE, RECTANGLE):
        g = net("ShaderNodeSeparateXYZ", {0: net("CompositorNodeImageCoordinates", {0: avant}).outputs["Normalized"]}).outputs
        x, y = (N(net, g[0]) - .5) * float(scene.render.resolution_x), (.5 - N(net, g[1])) * float(scene.render.resolution_y)
    return part(net, lambda n: N(net, lit(cle(i, n))), zone, x, y).v
