"""Ce que les effets de la 0.9 dessinent autour ou au-dessus d'une forme et d'un texte : lueur riche, néon, papier découpé, lampe, métal liquide, bords accordés au fond.
Une nappe de petits carreaux couvre le calque ; chaque point sait à quelle distance il est du bord, et sa matière en fait de la lumière, au pixel près."""
from . import fx_dedans, fx_flou, fx_plus
from .fx_dedans import within
from .fx_lumieres import behind, flicker, lampe, peak, tube
from .fx_matieres import chrome, feuille, tranche
from .fx_noeuds import attr
from .fx_pile import prop
from .fx_plus import N, grey, times, u, xy

PENTE, OMBRE = "ak_pente", "ak_loin"                    # sur la nappe : vers où penche la surface ; la distance au bord de l'ombre portée


def close(net, geo):
    """La nappe ne compte pas dans le cadre du calque"""
    geo = net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0]
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": "ak_halo", "Value": True}, data_type="BOOLEAN", domain="INSTANCE").outputs[0]


def nappe(reach, z, shadow=False, smooth=0.0):
    """Une nappe qui déborde du calque. reach(net, I) : de combien, en unités ; z : au-dessus ou au-dessous"""
    def body(net, geo, I, letters=False):
        from .fx_geo import join, letter, position
        from .fx_path import keep_depth, store
        main, solid, halos = fx_dedans.shape(net, geo, I["Matière"])
        far = reach(net, I).least(.02)
        grid, _cell = fx_flou.grid(net, solid, far, N(net, .028), (260000, 60000))
        depth = fx_dedans.edge(net, solid)
        d, _p = depth()
        if smooth:                                      # entre deux lettres, la distance fait un pli : il s'adoucit en s'éloignant du bord
            d = N(net, net("GeometryNodeBlurAttribute", {0: d.v, 1: 60, 2: ((d * -1 - smooth) / far * 3).least(0).most(1).v}, data_type="FLOAT").outputs[0])
        some = d.over(far * -1)
        if shadow:
            sx, sy = fx_dedans.way(net, I, "Direction de l'ombre")
            k = u(net, I, "Distance de l'ombre")
            q, _p = depth(net.vec("SUBTRACT", position(net), net.xyz((sx * k).v, (sy * k).v)))
            grid = store(net, grid, OMBRE, (q * 100 + 1000).v)
            some = some.least(q.over(far * -1))
        grid = store(net, keep_depth(net, grid, d.v), "ak_a", 1.0)
        grid = net("GeometryNodeSeparateGeometry", {0: grid, 1: some.v}, domain="FACE").outputs[0]
        if letters:
            grid = letter(net, grid, solid, 16)
        grid = net("GeometryNodeSetPosition", {0: grid, "Offset": (0.0, 0.0, z)}).outputs[0]
        grid = close(net, net("GeometryNodeSetMaterial", {"Geometry": grid, "Material": I["Matière 2"]}).outputs[0])
        return join(net, halos, grid, main) if z < 0 else join(net, main, grid, halos)
    return body


def voile(kind, label=None):
    """Un voile sur le calque seul. label : le nom du réglage qui dit sur quelle largeur il penche vers son bord"""
    def body(net, geo, I, letters=False):
        from .fx_geo import position
        from .fx_path import store
        from .fx_rough import sheet
        main, solid, halos = fx_dedans.shape(net, geo, I["Matière"])
        grid, cell = sheet(net, solid)
        cell, (d, at) = N(net, cell), fx_dedans.edge(net, solid)()
        grid = store(net, grid, "ak_a", 1.0)
        if label:
            wide = u(net, I, label).least(cell * 2)
            x, y = xy(net, net.vec("SUBTRACT", at, position(net)))
            r, t = (x * x + y * y).root().least(1e-5), (d / wide).least(0).most(1)
            k = (d.over(0) * 2 - 1) * (1 - t) / r
            slope = net.xyz((x * k).v, (y * k).v, (t * (2 - t)).v)
            turns = (wide / cell * .55 + 1).most(30).round()
            slope = net("GeometryNodeBlurAttribute", {0: slope, 1: turns.v}, data_type="FLOAT_VECTOR").outputs[0]
            grid = net("GeometryNodeStoreNamedAttribute", {0: grid, "Name": PENTE, "Value": slope}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
        return fx_dedans.finish(net, I, kind, grid, cell, d, letters, solid, main, halos)
    return body


def read(net, name):
    return N(net, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=name).outputs["Fac"])


def far(net):
    """Distance au bord, en pixels : positive dedans"""
    from .fx_path import DEEP, ZERO
    return read(net, DEEP) - ZERO


def slopes(net):
    q = fx_plus.rgb(net, net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=PENTE).outputs["Vector"])
    return q[0], q[1] * -1, q[2]                        # y vers le bas


def matiere(f):
    """f(réseau, réglage, couleur, x, y, calque, numéro) → (couleur, transparence)"""
    def paint(net, i, o, al):
        v, col = lambda k: N(net, attr(net, prop(i, k))), lambda k: attr(net, prop(i, k), True)
        c, a = f(net, v, col, *fx_plus.here(net, None), o, i)
        return (N(net, al) * a.least(0).most(1)).v, c
    return paint


def light(net, c):
    """Une lumière seule → (couleur, transparence)"""
    a = peak(net, c).most(1)
    return times(net, c, 1 / a.least(1e-3)), a


def lueur(net, v, col, _x, _y, _o, _i):
    d, r = (far(net) * -1).least(0), v("rayon").least(1)
    k = .62 / (1 + (d / r * 9) ** 1.35) + .5 / (1 + (d / r * 2.6) ** 2)
    k = k * (1 - (d / (r * 1.5)).most(1)) ** 1.6 * v("force") * .01
    loin = net.vec("POWER", net.vec("MAXIMUM", col("couleur"), (.001, .001, .001)), grey(net, .5 + (d / r).most(1.2) * 3.2))      # claire au ras du bord, plus chaude au loin
    return loin, k


def neon(net, v, col, x, y, _o, _i):
    return light(net, times(net, tube(net, v, col, abs(far(net)), x, y), flicker(net, v)))


def papier(net, v, col, x, y, _o, _i):
    rel, hand, duvet, _now = feuille(net, v, x, y)
    wide = v("marge").least(0)
    d = far(net) + wide * (1 + hand * .62)
    sheet = d.span(-.7, .7) * wide.over(.1)
    soft, dark = v("lissage").least(.5), v("ombre") * .01
    shade = (read(net, OMBRE) - 1000 + wide).span(soft * -1, soft * .6, True) * dark
    shade = 1 - (1 - shade) * (1 - d.span(-5, 0, True) * .5 * dark)      # l'ombre serrée, là où la feuille touche
    a = sheet + shade * (1 - sheet)
    white = net.vec("MULTIPLY", col("couleur"), grey(net, rel * tranche(net, v, d, wide, duvet)))
    return net.mix((sheet / a.least(1e-3)).v, (0, 0, 0, 1), white), a


def eclaire(net, v, col, x, y, _o, _i):
    nx, ny, _h = slopes(net)
    k = v("relief") * .012
    lit = lampe(net, v, col, x, y, nx * k, ny * k)
    whole = net.vec("ADD", col("ambiance"), times(net, col("couleur"), lit))
    dark = 1 - peak(net, whole).most(1)
    plus = times(net, col("couleur"), (lit - .55).least(0) * .55)
    a = dark.least(peak(net, plus).most(1))
    return times(net, plus, 1 / a.least(1e-3)), a * within(net)


def metal(net, v, col, x, y, _o, _i):
    nx, ny, _h = slopes(net)
    return chrome(net, v, col, x, y, nx * 1.25, ny * 1.25), within(net) * (1 - v("melange") * .01)


def bord(net, v, col, _x, _y, o, i):
    c, seen = behind(net, o, i, col, v("rayon") * 1.5)
    d = far(net).least(0) / v("rayon").least(.5)
    return c, ((1 - d).least(0) ** 2 * v("force") * .01 * seen).most(1) * within(net)


px = lambda label, k: lambda net, I: u(net, I, label) * k
CORPS = {"lueur": nappe(px("Rayon", 1.5), -.0032, smooth=.03), "neon": nappe(px("Portée du halo", 1.6), .0014, smooth=.1), "eclaire": voile("eclaire", "Largeur du relief"), "metal": voile("metal", "Bord bombé"), "bord": voile("bord"),
         "papier": nappe(lambda net, I: u(net, I, "Marge de papier") * 1.9 + u(net, I, "Lissage de l'ombre") + .05, -.0034, True)}
fx_dedans.BODY.update(CORPS)
fx_dedans.PAINT.update({k: matiere(f) for k, f in dict(lueur=lueur, neon=neon, papier=papier, eclaire=eclaire, metal=metal, bord=bord).items()})
fx_dedans.LEVEL.update(eclaire=.0012, metal=.0012, bord=.0013)
