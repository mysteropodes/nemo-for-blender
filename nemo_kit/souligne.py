"""L'effet Soulignement, en nœuds : mesurer les mots, faire glisser un point sous chaque ligne pour trouver où un jambage gêne, garder les morceaux libres et les dessiner.
Un point est libre s'il est assez loin des jambages : la marge est donc la même tout autour d'eux, quelle que soit la lettre. Le trait voyage à part, comme une boîte."""
from . import souligne_table as t
from .boite import B0, B3, DEPTH, WHO, F, adrift, ends, note, placed, stamp, units, weld, when
from .fx_geo import join, position, split
from .fx_noeuds import attr
from .fx_path import flatten
from .fx_pieces import named
from .fx_pile import prop
from .fx_plus import N, xy
from .net_nid import nested
from .text_noeuds import A

SIZE = "Taille du texte"
SOCKETS = ((WHO, "String"), (SIZE, "Float"))
CAP = 13                                                # points d'un bout arrondi
FEW = .4                                                # moins de libre que cela sous une ligne : tout le trait passe sous les jambages
FAR = 1e5


def em(net, I, name):
    """Un réglage en parts de la taille du texte"""
    return N(net, I[name]) * .01 * N(net, I[SIZE])


def index(net):
    return N(net, net("GeometryNodeInputIndex").outputs[0])


def at(net, name, idx):
    """Ce que porte un autre point"""
    return N(net, net("GeometryNodeFieldAtIndex", {"Value": named(net, name), "Index": idx.v}, data_type="FLOAT", domain="POINT").outputs[0])


def most(net, geo, v):
    return N(net, net("GeometryNodeAttributeStatistic", {0: geo, 2: v.v}, data_type="FLOAT", domain="POINT").outputs["Max"])


def running(net, v, group=0):
    """→ (ce qui précède, total) dans le groupe"""
    out = net("GeometryNodeAccumulateField", {"Value": v.v, "Group ID": group}, data_type="FLOAT", domain="POINT").outputs
    return N(net, out["Trailing"]), N(net, out["Total"])


def drop(net, geo, on):
    return net("GeometryNodeDeleteGeometry", {0: geo, 1: on.over(.5).v}, domain="POINT").outputs[0]


def reach(net, I, C):
    """La moitié de l'épaisseur, et ce qu'un bout arrondi avance au-delà de son centre"""
    half = em(net, I, "Épaisseur").least(1e-4) * .5
    return half, half if C["style"] == t.POINTS else half * (N(net, I["Bouts arrondis"]) * .01).least(0).most(1)


# ---------------------------------------------------------------- où passe le trait
def words(net, solid, I, C):
    """Un point par suite de mots à souligner, avec sa place et sa ligne de base"""
    g = units(net, solid, I, {"par": 3 if C["par"] == 2 else 2, "mesure": C["mesure"], "haut": 0, "reunir": int(C["par"] != 1), "penche": 0})
    return note(net, g, {"ak_su": index(net)})


def tails(net, curves, I):
    """Ce qui descend sous la ligne de base, en points serrés"""
    n = net("GeometryNodeResampleCurve", {0: curves, "Length": (N(net, I[SIZE]) * .012).least(1e-4).v})
    n.inputs["Mode"].default_value = "Length"
    base = N(net, net("ShaderNodeSeparateXYZ", {0: named(net, B0, "FLOAT_VECTOR")}).outputs[2])
    lit = net("GeometryNodeInputNamedAttribute", {"Name": A}, data_type="FLOAT").outputs
    dark = when(net, lit["Exists"], 0.0, N(net, lit["Attribute"]).under(.01))
    deep = (em(net, I, "Écart avec le texte") * .5).least(N(net, I[SIZE]) * .03)
    g = net("GeometryNodeCurveToPoints", {0: n.outputs[0]}, mode="EVALUATED").outputs[0]
    g = drop(net, g, xy(net, position(net))[1].over(base - deep) + dark)
    lone = net("GeometryNodePoints", {"Count": 1, "Position": (FAR, FAR, 0.0)}).outputs[0]      # sans aucun jambage, il faut quand même un point à mesurer
    return join(net, g, lone)


def walk(net, pts, solid, down, I, C):
    """Un point tous les centièmes de lettre le long de chaque ligne : ak_f dit de combien il est libre"""
    half, r = reach(net, I, C)
    size, out = N(net, I[SIZE]), em(net, I, "Dépasse de chaque côté")
    a, b = F(net, "ak_x0") - out + r, F(net, "ak_x1") + out - r
    mid = (a + b) * .5
    low = N(net, net("GeometryNodeSampleIndex", {0: solid, 1: net("ShaderNodeSeparateXYZ", {0: named(net, B3, "FLOAT_VECTOR")}).outputs[0], 2: 0}, data_type="FLOAT", domain="POINT").outputs[0])
    y = F(net, "ak_y0") - em(net, I, "Écart avec le texte") - half
    if C["style"] == t.VAGUE:
        y = y - em(net, I, "Creux des vagues") * .5
    g = note(net, pts, {"ak_sa": a.most(mid), "ak_sb": b.least(mid), "ak_sy": y + low if C["jamb"] == t.DESSOUS else y, "ak_sl": y + low, "ak_sr": r})
    if C["jamb"] != t.CONTOURNE:
        return note(net, g, {"ak_xa": F(net, "ak_sa"), "ak_xb": F(net, "ak_sb")})
    count = (most(net, g, F(net, "ak_sb") - F(net, "ak_sa")) / (size * .015).least(1e-4) + 2).round().least(2).most(4000)
    g = stamp(net, g, net("GeometryNodeMeshLine", {"Count": count.v, "Offset": (.01, 0, 0)}).outputs[0])
    k = index(net) % count
    g = note(net, g, {"ak_sk": k})
    g = placed(net, g, F(net, "ak_sa") + (F(net, "ak_sb") - F(net, "ak_sa")) * F(net, "ak_sk") / (count - 1), F(net, "ak_sy"))
    near = N(net, net("GeometryNodeProximity", {0: down}, target_element="POINTS").outputs["Distance"])
    inside = N(net, net("GeometryNodeProximity", {0: flatten(net, solid)}, target_element="FACES").outputs["Distance"]).under(1e-4)
    g = note(net, g, {"ak_f": near - F(net, "ak_sr") - em(net, I, "Marge autour") - inside * FAR})
    who = net.math("ROUND", named(net, "ak_su"))
    few = (running(net, F(net, "ak_f").over(0), who)[1] / count).under(FEW)                # « jpg » : il ne resterait que des miettes
    g = note(net, g, {"ak_low": few})
    g = note(net, g, {"ak_f": F(net, "ak_f") + F(net, "ak_low") * FAR * 3, "ak_sy": F(net, "ak_sy") * (1 - F(net, "ak_low")) + F(net, "ak_sl") * F(net, "ak_low")})
    return pieces(net, g, count, I)


def pieces(net, g, count, I):
    """Des points libres qui se suivent → un seul point par morceau, de ak_xa à ak_xb, coupé juste à la marge"""
    idx, x, k, f = index(net), xy(net, position(net))[0], F(net, "ak_sk").round(), F(net, "ak_f")
    step = (F(net, "ak_sb") - F(net, "ak_sa")) / (count - 1)
    near = {}
    for way, edge in ((-1, k.over(.5)), (1, k.under(count - 1.5))):
        f2 = at(net, "ak_f", (idx + way).least(0))
        cut = edge * f2.under(0)                        # le voisin est pris : le bord est entre les deux
        near[way] = x + cut * step * way * (f / (f - f2).least(1e-6)).least(0).most(1), (cut + (1 - edge)).over(.5)
    g = note(net, g, {"ak_xa": near[-1][0], "ak_xb": near[1][0], "ak_deb": near[-1][1]})
    g = drop(net, g, F(net, "ak_f").under(0))
    n = net("GeometryNodeAccumulateField", {"Value": named(net, "ak_deb")}, data_type="FLOAT", domain="POINT").outputs["Leading"]
    g = note(net, g, {"ak_mo": n})
    who = net.math("ROUND", named(net, "ak_mo"))
    g = note(net, g, {"ak_xc": N(net, ends(net, F(net, "ak_xb"), who)["Max"])})
    g = net("GeometryNodeMeshToPoints", {0: g, 1: F(net, "ak_deb").over(.5).v}, mode="VERTICES").outputs[0]
    g = note(net, g, {"ak_xb": F(net, "ak_xc").least(F(net, "ak_xa"))})
    return drop(net, g, (F(net, "ak_xb") - F(net, "ak_xa") + F(net, "ak_sr") * 2).under(em(net, I, "Plus petit morceau")))


def shared(net, pts, I, C):
    """Points et tirets : autant qu'il en tient, répartis jusqu'aux deux bouts, jamais un demi"""
    a, b, r = F(net, "ak_xa"), F(net, "ak_xb"), F(net, "ak_sr")
    gap = em(net, I, "Intervalle").least(1e-3)
    if C["style"] == t.POINTS:
        n = ((b - a) / (r * 2 + gap)).round() + 1
    else:
        n = ((b - a + r * 2 + gap) / (em(net, I, "Longueur des tirets").least(1e-3) + gap)).round().least(1)
    g = note(net, pts, {"ak_nb": n.most(2000)})
    dup = net("GeometryNodeDuplicateElements", {0: g, "Amount": net.math("ROUND", named(net, "ak_nb"))}, domain="POINT").outputs
    j, n = N(net, dup["Duplicate Index"]), F(net, "ak_nb")
    if C["style"] == t.POINTS:
        x = a + (b - a) * when(net, n.over(1.5), .5, j / (n - 1).least(1))
        new = x, x
    else:
        every = (b - a + r * 2 + gap) / n
        x = a + j * every
        new = x, x + (every - gap - r * 2).least(0)
    g = note(net, dup["Geometry"], {"ak_ya": new[0], "ak_yb": new[1]})
    return note(net, g, {"ak_xa": F(net, "ak_ya"), "ak_xb": F(net, "ak_yb")})


# ---------------------------------------------------------------- dessiner
def grown(net, g, I, C):
    """Où en est le tracé de chaque morceau : ak_a0, ak_b0, les centres de ses bouts, et ak_q, sa grosseur"""
    r, a, b = F(net, "ak_sr"), F(net, "ak_xa"), F(net, "ak_xb")
    long_ = b - a + r * 2
    who = (0, net.math("ROUND", named(net, "ak_li")), net("GeometryNodeInputIndex").outputs[0])[C["suite"]]
    before, whole = running(net, long_, who)
    part = lambda name: (whole * N(net, I[name]) * .01 - before).least(0).most(long_)
    g = note(net, g, {"ak_p0": part("Effacé jusqu'à"), "ak_p1": part("Tracé jusqu'à")})
    p0, wide = F(net, "ak_p0"), F(net, "ak_p1") - F(net, "ak_p0")
    q = (wide / (r * 2).least(1e-6)).least(0).most(1)
    first = a - r + p0 + r * q
    last = first + (wide - r * q * 2).least(0)
    if C["style"] == t.POINTS:                          # un point grossit sur place
        first, last = a, a
    g = note(net, g, {"ak_q": q, "ak_a0": first, "ak_b0": last})
    return drop(net, g, wide.under(1e-5))


def arc(net, I, wide, part):
    """Une bosse de la vague est un arc de cercle, plus rond qu'une sinusoïde. part : où l'on est sur elle, de 0 à 1 → (hauteur, pente vers le bas)"""
    c = wide * .5
    up = (em(net, I, "Creux des vagues") * .5).least(1e-5).most(c * .98)
    ray, u = (c * c + up * up) / (up * 2), (part * 2 - 1) * c
    tall = (ray * ray - u * u).least(1e-12).root()
    return tall - ray + up, u / tall


def drawn_line(net, pts, I, C):
    """Le contour de chaque morceau : le dessus, un bout, le dessous, l'autre bout"""
    wavy = C["style"] == t.VAGUE
    a0, b0, a, b = (F(net, k) for k in ("ak_a0", "ak_b0", "ak_xa", "ak_xb"))
    half, r = reach(net, I, C)
    many = N(net, 2.0)
    if wavy:                                            # un nombre entier de demi-vagues par morceau : il part et finit toujours à la même hauteur
        pts = note(net, pts, {"ak_nb": ((b - a) / (em(net, I, "Largeur des vagues") * .5).least(1e-3)).round().least(1)})
        many = (most(net, pts, F(net, "ak_nb")) * 14 + 1).round().most(1500)
    total = (many + CAP) * 2
    g = stamp(net, pts, net("GeometryNodeMeshCircle", {"Vertices": total.v, "Radius": 1.0}, fill_type="NGON").outputs[0])
    k = index(net) % total
    back = k.over(many + CAP - .5)                      # la deuxième moitié du tour revient par le dessous
    k = k - back * (many + CAP)
    end = k.over(many - .5)
    go = (k / (many - 1)).most(1)
    go = go + back * (1 - go * 2)
    turn = 1.5707963 - (end * (k - many) / (CAP - 1) + back) * 3.14159265
    c, s, q = turn.cos() * end, turn.sin(), F(net, "ak_q")
    side = s.over(-1e-4) * 2 - 1
    k1 = r / half
    tall = half * (1 - k1 + k1 * q)
    ex, ey = c * r * q, (tall - r * q) * side + s * r * q
    x, y = a0 + (b0 - a0) * go, F(net, "ak_sy")
    if wavy:
        half_wave = ((b - a) / F(net, "ak_nb")).least(1e-5)
        s = ((x - a) / half_wave).least(0).most(F(net, "ak_nb") - 1e-4)
        rank = s.floor()
        bump, far = arc(net, I, half_wave, s - rank)
        way = 1 - (rank % 2).round() * 2                # une bosse, un creux
        slope = far * way * -1
        n = (slope * slope + 1).root()
        y, tx, ty = y + bump * way, 1 / n, slope / n
        x, y = x + ex * tx - ey * ty, y + ex * ty + ey * tx
    else:
        x, y = x + ex, y + ey
    return weld(net, placed(net, g, x, y))


def drawn(C, i):
    """→ corps du groupe : le texte tel quel, et son trait à part"""
    pick = lambda keys: {k: C[k] for k in keys.split()}

    def body(net, geo, I):
        main, solid, curves, halos = split(net, geo, I["Matière"])
        pts = nested(net, "Soulignement : mots", (solid,), I, pick("par mesure"), words)
        down = nested(net, "Soulignement : jambages", (curves,), I, {}, lambda n, g, J, _D: tails(n, g, J))
        g = nested(net, "Soulignement : place", (pts, solid, down), I, pick("style jamb"), walk)
        if C["style"] in (t.POINTS, t.TIRETS):
            g = nested(net, "Soulignement : partage", (g,), I, pick("style"), shared)
        g = nested(net, "Soulignement : avancée", (g,), I, pick("style suite"), grown)
        g = nested(net, "Soulignement : dessin", (g,), I, pick("style"), drawn_line)
        g = net("GeometryNodeSetMaterial", {"Geometry": note(net, g, {"ak_a": 1.0}), "Material": I["Matière 2"]}).outputs[0]
        return join(net, halos, adrift(net, g, (DEPTH if C["plan"] else -DEPTH) + i * 5e-5), main)
    return body


def paint(net, i, al):
    """Dans la matière : l'opacité du trait"""
    return net.math("MULTIPLY", al, net.math("MULTIPLY", attr(net, prop(i, "opacite")), .01))
