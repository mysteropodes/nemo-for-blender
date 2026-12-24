"""L'effet Boîte, en nœuds : mesurer le texte, ses lignes, ses mots ou ses lettres, choisir lesquels, placer une boîte derrière chacun et la dessiner.
Les boîtes voyagent à part, marquées comme une ombre : les autres effets du calque les laissent passer. La découpe du texte est dans boite_coupe.py"""
from . import boite_forme as forme, boite_table as t
from .boite_forme import luck
from .fx_geo import join, position, soft, split
from .fx_noeuds import attr
from .fx_path import EPS, band, dashes, either, greater, union
from .fx_pieces import named, store
from .fx_pile import prop
from .fx_plus import N, u, xy
from .net_nid import nested
from .text_noeuds import A, _store

WHO = "Lesquelles"
SOCKETS = ((WHO, "String"),)                            # une lettre par boîte possible, « 1 » : on la garde ; vide : toutes
UNIT = {1: "ak_l2", 2: "ak_l1", 3: "ak_l0"}             # ligne, mot, lettre : leur numéro sur chaque lettre (text_noeuds)
B0, B1, B2, B3 = "ak_b0", "ak_b1", "ak_b2", "ak_b3"     # le repos de chaque lettre, relevé par « AK Repères » (text_range)
ROUNDED = (t.ROND, t.ELLIPSE, t.ECLAT, t.NUAGE)
CUTTER, PART, OWN = "ak_decoupe", "ak_bk", "ak_bn"      # la découpe cachée d'une boîte ; fond 0, trait 1, ombre 2, découpe 3, place du texte 4 ; numéro de la boîte
FAR, DEPTH = 1e6, .0045


def F(net, name):
    return N(net, named(net, name))


def note(net, geo, values, domain="POINT"):
    for name, v in values.items():
        geo = store(net, geo, name, v.v if isinstance(v, N) else v, domain=domain)
    return geo


def when(net, on, a, b, kind="FLOAT"):
    """b si on, sinon a"""
    v = lambda q: q.v if isinstance(q, N) else q
    s = net("GeometryNodeSwitch", {0: v(on), 1: v(a), 2: v(b)}, input_type=kind).outputs[0]
    return N(net, s) if kind == "FLOAT" else s


def ends(net, v, group, kind="FLOAT"):
    return net("GeometryNodeFieldMinAndMax", {0: v.v if isinstance(v, N) else v, 1: group}, data_type=kind, domain="POINT").outputs


# ---------------------------------------------------------------- mesurer
def rest(net, geo, I):
    """Sur chaque lettre, avant que rien ne la bouge : son cadre, sa ligne de base et les hauteurs de sa police"""
    b = net("GeometryNodeInputInstanceBounds", {"Use Radius": False}).outputs      # sans l'épaisseur que Blender prête à un tracé
    at, size = position(net), N(net, net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputInstanceScale").outputs[0]}).outputs[0])
    x, y = xy(net, at)
    (ax, ay), (bx, by) = xy(net, b["Min"]), xy(net, b["Max"])

    def tall(word):
        s = net("GeometryNodeStringToCurves", {"String": word, "Font": I["Police"], "Size": I["Taille"]})
        q = net("GeometryNodeBoundBox", {0: net("GeometryNodeRealizeInstances", {0: s.outputs[0]}).outputs[0], "Use Radius": False}).outputs
        return xy(net, q["Min"])[1], xy(net, q["Max"])[1]
    (low, up), cap, mean = tall("ÉÀgjpqy"), tall("H")[1], tall("x")[1]
    for name, v in ((B0, (x + ax * size, y + ay * size, y)), (B1, (x + bx * size, y + by * size, size)), (B2, (cap * size, mean * size, up * size)), (B3, (low * size,))):
        geo = _store(net, geo, name, net.xyz(*(q.v for q in v)), "FLOAT_VECTOR")
    return geo


def stance(net, geo, _I):
    """Sur chaque lettre, une fois tout en place : son angle, son point de départ et son échelle"""
    part = lambda s: net("ShaderNodeSeparateXYZ", {0: s}).outputs
    turn = part(net("FunctionNodeRotationToEuler", {0: net("GeometryNodeInputInstanceRotation").outputs[0]}).outputs[0])[2]
    at, size = part(position(net)), part(net("GeometryNodeInputInstanceScale").outputs[0])[1]
    return _store(net, _store(net, geo, "ak_ip", net.xyz(at[0], at[1], size), "FLOAT_VECTOR"), "ak_ia", turn, "FLOAT")


def slanted(net, C, who):
    """Comme spans, dans le repère penché de chaque mot ou lettre : entre l'angle de sa première lettre et celui de la dernière → (angle, x0, y0, x1, y1)"""
    a, n, vec = F(net, "ak_ia"), N(net, named(net, UNIT[3], "INT")), lambda k: [N(net, s) for s in net("ShaderNodeSeparateXYZ", {0: named(net, k, "FLOAT_VECTOR")}).outputs]
    lim = ends(net, n, who)
    side = [abs(n - N(net, lim[k])).under(.5) for k in ("Min", "Max")]
    c, s = (sum((N(net, ends(net, v * k - (1 - k) * 9, who)["Max"]) for k in side), 0) for v in (a.cos(), a.sin()))
    turn = s.op("ARCTAN2", c)
    c, s, (x, y), (px, py, size) = turn.cos(), turn.sin(), xy(net, position(net)), vec("ak_ip")
    x, y, base, k = x * c + y * s, y * c - x * s, py * c - px * s, size / vec(B1)[2].least(1e-4)
    (cap, mean, up), low = vec(B2), vec(B3)[0]
    lo, hi = {0: (0, cap), 1: (0, mean), 2: (low, up), 3: (None, None)}[C["haut"]]
    return (turn, x, y, x, y) if hi is None else (turn, x, base + k * lo, x, base + k * hi)


def spans(net, C):
    """Pour chaque point du texte : le cadre que prend sa lettre → x0, y0, x1, y1"""
    vec = lambda n: [N(net, s) for s in net("ShaderNodeSeparateXYZ", {0: named(net, n, "FLOAT_VECTOR")}).outputs]
    x, y = xy(net, position(net))
    if C["mesure"] == 2:
        return x, y, x, y
    has = net("GeometryNodeInputNamedAttribute", {"Name": B1}, data_type="FLOAT_VECTOR").outputs["Exists"]       # pendant l'écriture, le texte arrive nu
    (ax, ay, base), (bx, by, _s), (cap, mean, up), (low, _a, _b) = vec(B0), vec(B1), vec(B2), vec(B3)
    lo, hi = {0: (base, base + cap), 1: (base, base + mean), 2: (base + low, base + up), 3: (ay, by)}[C["haut"]]
    return tuple(when(net, has, a, b) for a, b in ((x, ax), (y, lo), (x, bx), (y, hi)))


def units(net, solid, I, C):
    """Un point par boîte, avec la place du texte qu'elle entoure"""
    par, who = C["par"], None
    who = named(net, UNIT[par], "INT") if par else 0
    turn, x0, y0, x1, y1 = slanted(net, C, who) if C["penche"] else (N(net, 0.0), *spans(net, C))
    if C["mesure"]:                                     # une lettre qu'on ne voit pas encore ne compte pas
        lit = net("GeometryNodeInputNamedAttribute", {"Name": A}, data_type="FLOAT").outputs
        dark = when(net, lit["Exists"], 0.0, 1 - N(net, lit["Attribute"]).over(.01))
        if C["mesure"] == 1:                            # ni une lettre réduite à rien
            tall = ends(net, xy(net, position(net))[1], named(net, UNIT[3], "INT"))
            dark = dark + (N(net, tall["Max"]) - N(net, tall["Min"])).under((y1 - y0) * .04)
        dark = dark.over(.5) * FAR
        x0, y0, x1, y1 = x0 + dark, y0 + dark, x1 - dark, y1 - dark
    idx = net("GeometryNodeInputIndex").outputs[0]
    first = net("FunctionNodeCompare", {"A": idx, "B": ends(net, idx, who, "INT")["Min"]}, data_type="INT", operation="EQUAL").outputs[0]
    lo, hi = (lambda v: N(net, ends(net, v, who)["Min"])), (lambda v: N(net, ends(net, v, who)["Max"]))
    kept = net("GeometryNodeSwitch", {0: first, 1: 0.0, 2: 1.0}, input_type="FLOAT").outputs[0]
    g = note(net, solid, {"ak_x0": lo(x0), "ak_y0": lo(y0), "ak_x1": hi(x1), "ak_y1": hi(y1), "ak_un": net.math("ADD", who, 0.0) if par else 0.0, "ak_li": named(net, "ak_l2", "INT"), "ak_1er": kept, "ak_an": turn})
    g = net("GeometryNodeMeshToPoints", {0: g, 1: F(net, "ak_1er").over(.5).v}, mode="VERTICES").outputs[0]
    gone = F(net, "ak_x0").over(F(net, "ak_x1")).over(.5)
    if par:
        ch = net("FunctionNodeSliceString", {"String": I[WHO], "Position": F(net, "ak_un").round().v, "Length": 1}).outputs[0]
        ch = N(net, net("FunctionNodeStringToValue", {"String": ch}, data_type="INT").outputs[0])
        some = N(net, net("FunctionNodeStringLength", {0: I[WHO]}).outputs[0]).over(.5)
        gone = gone + some * (1 - ch)
    g = net("GeometryNodeDeleteGeometry", {0: g, 1: gone.over(.5).v}, domain="POINT").outputs[0]
    return together(net, g) if par > 1 and C["reunir"] and not C["penche"] else g


def together(net, g):
    """Les voisins d'une même ligne partagent une seule boîte"""
    idx = N(net, net("GeometryNodeInputIndex").outputs[0])
    before = lambda name: N(net, net("GeometryNodeFieldAtIndex", {"Value": named(net, name), "Index": (idx - 1).least(0).v}, data_type="FLOAT", domain="POINT").outputs[0])
    start = (idx.under(.5) + abs(F(net, "ak_un") - before("ak_un") - 1).over(.1) + abs(F(net, "ak_li") - before("ak_li")).over(.1)).over(.5)
    g = note(net, g, {"ak_1er": start})
    run = net("GeometryNodeAccumulateField", {"Value": named(net, "ak_1er")}, data_type="FLOAT", domain="POINT").outputs["Leading"]
    g = note(net, g, {"ak_run": run})
    run = net.math("ROUND", named(net, "ak_run"))
    g = note(net, g, {f"ak_n{n}": N(net, ends(net, F(net, f"ak_{n}"), run)["Min" if n[1] == "0" else "Max"]) for n in ("x0", "y0", "x1", "y1")})
    g = note(net, g, {f"ak_{n}": F(net, f"ak_n{n}") for n in ("x0", "y0", "x1", "y1")})
    return net("GeometryNodeDeleteGeometry", {0: g, 1: F(net, "ak_1er").under(.5).v}, domain="POINT").outputs[0]


def sized(net, g, I, C):
    """Marges, hauteur couverte, largeurs : le rectangle de chaque boîte ouverte. La place du texte est gardée à part"""
    x0, y0, x1, y1 = (F(net, f"ak_{n}") for n in ("x0", "y0", "x1", "y1"))
    g = note(net, g, {f"ak_t{n}": F(net, f"ak_{n}") for n in ("x0", "y0", "x1", "y1")})
    mx, my = u(net, I, "Marge X"), u(net, I, "Marge Y")
    x0, y0, x1, y1 = x0 - mx, y0 - my, x1 + mx, y1 + my
    part = (y1 - y0) * N(net, I["Hauteur couverte"]) * .01
    y0, y1 = ((y0, y0 + part), ((y0 + y1) * .5 - part * .5, (y0 + y1) * .5 + part * .5), (y1 - part, y1))[C["cale"]]
    xm, w = (x0 + x1) * .5, (x1 - x0).least(u(net, I, "Largeur minimale")).least(1e-4)
    if C["forme"] in ROUNDED:        # une forme ronde prend plus de place autour du même texte
        k = 1.0 if C["forme"] == t.ROND else 1.14
        h = (y1 - y0).least(1e-4)
        ym, h = (y0 + y1) * .5, (h.least(w) if C["forme"] == t.ROND else h * (k + .08))
        w = h if C["forme"] == t.ROND else w * k
        y0, y1 = ym - h * .5, ym + h * .5
    g = note(net, g, {"ak_x0": xm - w * .5, "ak_y0": y0, "ak_x1": xm + w * .5, "ak_y1": y1.least(y0 + 1e-4)})
    if C["par"] and C["egal"]:
        x0, x1 = F(net, "ak_x0"), F(net, "ak_x1")
        lo, hi = N(net, ends(net, x0, 0)["Min"]), N(net, ends(net, x1, 0)["Max"])
        half = N(net, ends(net, x1 - x0, 0)["Max"]) * .5
        a, b = (lo, hi) if C["par"] == 1 else ((x0 + x1) * .5 - half, (x0 + x1) * .5 + half)
        g = note(net, note(net, g, {"ak_nx0": a, "ak_nx1": b}), {"ak_x0": F(net, "ak_nx0"), "ak_x1": F(net, "ak_nx1")})
    elif C["par"] == 1 and C["mesure"] < 2:              # des lignes presque au même bord : au même bord. Un T et un U ne commencent pas au même endroit
        x0, x1 = F(net, "ak_x0"), F(net, "ak_x1")
        lo, hi, near = N(net, ends(net, x0, 0)["Min"]), N(net, ends(net, x1, 0)["Max"]), (F(net, "ak_ty1") - F(net, "ak_ty0")) * .16
        g = note(net, g, {"ak_nx0": x0 + (lo - x0) * (x0 - lo).under(near), "ak_nx1": x1 + (hi - x1) * (hi - x1).under(near)})
        g = note(net, g, {"ak_x0": F(net, "ak_nx0"), "ak_x1": F(net, "ak_nx1")})
    who, seed = F(net, "ak_un") + 1, N(net, I["Hasard"]).round()
    dx, dy, far = u(net, I, "Décalage X"), u(net, I, "Décalage Y") * -1, u(net, I, "Place au hasard")
    dx, dy = dx + luck(net, who, seed + 11, -1.0) * far, dy + luck(net, who, seed + 12, -1.0) * far
    turn = (N(net, I["Rotation"]) + luck(net, who, seed + 13, -1.0) * N(net, I["Rotation au hasard"])) * -1
    x0, y0, x1, y1 = (F(net, f"ak_{n}") for n in ("x0", "y0", "x1", "y1"))
    return note(net, g, {"ak_cx": (x0 + x1) * .5 + dx, "ak_cy": (y0 + y1) * .5 + dy, "ak_tour": turn.rad(), "ak_x0": x0 + dx, "ak_x1": x1 + dx, "ak_y0": y0 + dy, "ak_y1": y1 + dy})


# ---------------------------------------------------------------- bouger
def turn_of(net, C, n, seed):
    """Le tour de chaque boîte dans la cascade, de 0 à n - 1"""
    k = N(net, net("GeometryNodeInputIndex").outputs[0])
    if C["ordre"] == 4:
        return luck(net, F(net, "ak_un") + 1, seed + 14) * (n - 1)
    mid = abs(k - (n - 1) * .5) * 2
    return (k, n - 1 - k, mid, n - 1 - mid)[C["ordre"]]


def eased(p, I, bounce):
    """Une course de 0 à 1 qui part franchement et se pose ; bounce : elle dépasse un peu avant de revenir"""
    net, q = p.net, p - 1
    soft_ = N(net, I["Douceur"]) * .01
    v = p + soft_ * (1 + q * q * q - p)
    return v + q * q * p * N(net, I["Dépassement"]) * .03 if bounce else v


def ways(way, e, leaving, C):
    """Ce que fait une façon d'arriver à e (de 0 à 1), ou de partir : les bords gardés (de 0 à 1), l'échelle, l'opacité, celle du fond seul, le tour, la montée, le trait dessiné"""
    off = 1 - e if leaving else e                       # ce qui reste ouvert
    L = {"xa": None, "xb": None, "ya": None, "yb": None, "s": None, "al": None, "af": None, "tour": None, "dy": None, "d0": None, "d1": None}
    if way in (0, 1):
        L["xa" if (way == 0) == leaving else "xb"] = e if way == 0 else 1 - e
    elif way in (3, 4):
        L["ya" if (way == 3) == leaving else "yb"] = e if way == 3 else 1 - e
    elif way in (2, 5):
        a, b = ("xa", "xb") if way == 2 else ("ya", "yb")
        L[a], L[b] = .5 - off * .5, .5 + off * .5
    elif way == 6:
        L["s"] = off
    elif way == 7:
        L["al"] = off
    elif way == 8:
        L["d0" if leaving else "d1"], L["af"] = e, ((off - .55) / .45).least(0).most(1)
    elif way == 9:
        L["s"], L["tour"] = off, (1 - off) * (-1.2 if leaving else .9)
    else:
        L["dy"], L["al"] = (1 - off) * (.7 if leaving else -.7), off.least(0).most(1)
    return L


def moved(net, g, I, C):
    """Où en est chaque boîte : ouverture, fermeture, cascade"""
    n = N(net, net("GeometryNodeAttributeDomainSize", {0: g}, component="POINTCLOUD").outputs["Point Count"]).least(1)
    seed = N(net, I["Hasard"]).round()
    wait = turn_of(net, C, n, seed)
    casc = N(net, I["L'une après l'autre"]) * .01
    slot = 1 / (1 + (n - 1) * casc)

    def local(name):
        p = N(net, I[name]) * .01
        return ((p - wait * casc * slot) / slot).least(0).most(1) if C["par"] else p.least(0).most(1)
    a, f = local("Ouverture"), local("Fermeture")
    g = note(net, g, {"ak_pa": a, "ak_pf": f, "ak_rang": net("GeometryNodeInputIndex").outputs[0]})
    a, f = F(net, "ak_pa"), F(net, "ak_pf")
    come = ways(C["entree"], eased(a, I, C["entree"] in (0, 1, 2, 3, 4, 5, 6, 9)), False, C)
    q = 1 - f
    go = ways(C["sortie"], f + N(net, I["Douceur"]) * .01 * ((f * f * (3 - f * 2)) - f), True, C)
    x0, y0, x1, y1 = (F(net, f"ak_{k}") for k in ("x0", "y0", "x1", "y1"))
    w, h, new = x1 - x0, y1 - y0, {}

    def both(k, plain, mix):
        """Ce que laissent l'arrivée et le départ, quand les deux touchent à la même chose"""
        v = [m[k] for m in (come, go) if m[k] is not None]
        return mix(*v) if len(v) == 2 else v[0] if v else plain
    for k, name, o, size, mix in (("xa", "ak_x0", x0, w, N.least), ("xb", "ak_x1", x0, w, N.most), ("ya", "ak_y0", y0, h, N.least), ("yb", "ak_y1", y0, h, N.most)):
        v = both(k, None, mix)
        if v is not None:
            new[name] = o + v * size
    mul, add = (lambda x, y: x * y), (lambda x, y: x + y)
    new |= {"ak_ech": both("s", 1.0, mul), "ak_al": both("al", 1.0, mul), "ak_af": both("af", 1.0, mul), "ak_d0": both("d0", 0.0, add), "ak_d1": both("d1", 1.0, mul)}
    dy, spin = both("dy", None, add), both("tour", None, add)
    if dy is not None:
        new["ak_dy"] = dy * h
    if spin is not None:
        new["ak_tour"] = F(net, "ak_tour") + spin
    g = note(net, g, {k + "n": v for k, v in new.items()})
    g = note(net, g, {k: F(net, k + "n") for k in new})
    if dy is not None:
        g = note(net, g, {k: F(net, k) + F(net, "ak_dy") for k in ("ak_y0", "ak_y1", "ak_cy")})
    shut = a.under(EPS) + q.under(EPS) + (F(net, "ak_x1") - F(net, "ak_x0")).under(1e-4) + (F(net, "ak_y1") - F(net, "ak_y0")).under(1e-4) + F(net, "ak_ech").under(1e-3)
    g = note(net, g, {OWN: F(net, "ak_un"), "ak_teinte": tint_of(net, C, n, seed), "ak_shut": shut.over(.5)})
    return g


def tint_of(net, C, n, seed):
    """La place de la boîte entre les deux couleurs, quand elle est d'une seule teinte"""
    k = F(net, "ak_rang")
    return {2: k / (n - 1).least(1), 3: k.round() % 2, 4: luck(net, F(net, "ak_un") + 1, seed + 15)}.get(C["grad"], 0.0)


# ---------------------------------------------------------------- dessiner
def stamp(net, pts, mesh):
    """Le même gabarit pour chaque boîte ; ses points savent de quelle boîte ils sont"""
    return net("GeometryNodeRealizeInstances", {0: net("GeometryNodeInstanceOnPoints", {"Points": pts, "Instance": mesh}).outputs[0]}).outputs[0]


def placed(net, g, x, y, z=0.0):
    return net("GeometryNodeSetPosition", {0: g, "Position": net.xyz(x.v, y.v, z)}).outputs[0]


def box_of(net, I, C, grow=None):
    """La boîte à dessiner ; grow : son contour, écarté d'autant"""
    x0, y0, x1, y1 = (F(net, f"ak_{k}") for k in ("x0", "y0", "x1", "y1"))
    r = u(net, I, "Arrondi")
    if C["forme"] == t.PILULE:
        r = r * 0 + 1e3
    elif C["forme"] in (t.COUPE, t.CREUX):              # sans réglage, un angle coupé se voit quand même
        r = when(net, r.under(1e-4), r, (y1 - y0).most(x1 - x0) * .28)
    if grow is not None:
        x0, y0, x1, y1, r = x0 - grow, y0 - grow, x1 + grow, y1 + grow, (r + grow * r.over(1e-4)).least(0)
    return forme.Box(net, C, x0, y0, x1, y1, r, u(net, I, "Taille de la pointe").least(0), (N(net, I["Place de la pointe"]) * .01).least(0).most(1), F(net, OWN) + 1, N(net, I["Hasard"]).round())


def laid(net, I, C, x, y):
    """D'une boîte droite à sa vraie place : tremblé, inclinaison, échelle, rotation"""
    if C["main"]:
        far, clock = u(net, I, "Taille du tremblé").least(.02), N(net, net("GeometryNodeInputSceneTime").outputs["Seconds"])
        beat = (clock * N(net, I["Dessins par seconde"]) + 1e-3).floor()
        n = net("ShaderNodeTexNoise", {"Vector": net.xyz((x / far).v, (y / far).v, (F(net, OWN) * 5.3 + N(net, I["Hasard"])).v), "W": (beat * 2.37).v, "Scale": 1.0, "Detail": 1.0}, noise_dimensions="4D").outputs["Color"]
        (a, b), k = xy(net, n), u(net, I, "Tremblé") * 4
        x, y = x + (a - .5) * k, y + (b - .5) * k
    cx, cy, s, turn = (F(net, k) for k in ("ak_cx", "ak_cy", "ak_ech", "ak_tour"))
    x, y = (x - cx) * s, (y - cy) * s
    x = x + y * N(net, I["Inclinaison"]).rad().op("TANGENT")
    c, z = turn.cos(), turn.sin()
    return leant(net, C, cx + x * c - y * z, cy + x * z + y * c)


def leant(net, C, x, y):
    """Du repère penché d'un mot ou d'une lettre à celui du calque"""
    if not C["penche"]:
        return x, y
    c, z = F(net, "ak_an").cos(), F(net, "ak_an").sin()
    return x * c - y * z, x * z + y * c


def gradient(net, I, C, x, y):
    if C["grad"] != 1:
        return F(net, "ak_teinte")
    x0, y0, x1, y1 = (F(net, f"ak_{k}") for k in ("x0", "y0", "x1", "y1"))
    a = N(net, I["Angle du dégradé"]).rad()
    dx, dy, w, h = a.sin(), a.cos() * -1, (x1 - x0).least(1e-4), (y1 - y0).least(1e-4)
    return (((x - (x0 + x1) * .5) * dx + (y - (y0 + y1) * .5) * dy) / (abs(dx) * w + abs(dy) * h) + .5).least(0).most(1)


def weld(net, g):
    """Un angle vif, ce sont plusieurs points au même endroit : un seul suffit"""
    n = net("GeometryNodeMergeByDistance", {0: g, "Distance": 1e-5})
    n.inputs["Mode"].default_value = "Connected"
    return n.outputs[0]


def loops(net, pts, I, C, filled, grow=None):
    """Le contour fermé de chaque boîte, plein ou non"""
    many, fine = forme.count(C["forme"], C), 6 if C["main"] else 1      # à la main, un bord droit a besoin de points pour onduler
    g = stamp(net, pts, net("GeometryNodeMeshCircle", {"Vertices": many * fine, "Radius": 1.0}, fill_type="NGON" if filled else "NONE").outputs[0])
    k, b = N(net, net("GeometryNodeInputIndex").outputs[0]) % (many * fine), box_of(net, I, C, grow)
    if fine > 1:
        c = (k / fine + 1e-4).floor()
        (ax, ay), (bx, by), s = forme.outline(b, c), forme.outline(b, (c + 1) % many), k / fine - c
        x, y = ax + (bx - ax) * s, ay + (by - ay) * s
    else:
        x, y = forme.outline(b, k)
    g = note(net, g, {"ak_px": x, "ak_py": y})
    x, y = F(net, "ak_px"), F(net, "ak_py")
    g = note(net, g, {"ak_gr": gradient(net, I, C, x, y)}) if filled else g
    return weld(net, placed(net, g, *laid(net, I, C, x, y)))


def partial(net, pts, I, C, grow):
    """Un trait qui ne fait pas le tour : en dessous, sur les côtés, dans les coins…"""
    out, b, fine = [], box_of(net, I, C, grow), 14 if C["main"] else 1
    for line in forme.strokes(b, C["tou"], u(net, I, "Longueur des bouts").least(0)):
        many = (len(line) - 1) * fine + 1
        g = stamp(net, pts, net("GeometryNodeMeshLine", {"Count": many, "Offset": (.01, 0, 0)}).outputs[0])
        x, y = forme.along(b, N(net, net("GeometryNodeInputIndex").outputs[0]) % many, line, fine)
        out.append(placed(net, g, *laid(net, I, C, x, y)))
    return join(net, *out)


def borrow(net, geo, src, *names):
    """Chaque point reprend ce que portait le point le plus proche de src"""
    at = net("GeometryNodeSampleNearest", {0: src}, domain="POINT").outputs[0]
    for n in names:
        geo = store(net, geo, n, net("GeometryNodeSampleIndex", {0: src, 1: named(net, n), 2: at}, data_type="FLOAT", domain="POINT").outputs[0], domain="POINT")
    return geo


def trait(net, pts, I, C):
    """Le trait de chaque boîte : entier ou en partie, plein ou en tirets, dessiné du début à la fin"""
    grow = u(net, I, "Écart avec la boîte")
    wire = partial(net, pts, I, C, grow) if C["tou"] else loops(net, pts, I, C, False, grow)
    line = net("GeometryNodeMeshToCurve", {0: wire}).outputs[0]
    a, b = N(net, I["Début du trait"]) * .01, N(net, I["Fin du trait"]) * .01
    line = note(net, line, {"ak_ta": a + F(net, "ak_d0") * (b - a), "ak_tb": a + F(net, "ak_d1") * (b - a)})
    low = net("GeometryNodeAttributeStatistic", {0: line, 2: (F(net, "ak_tb") - F(net, "ak_ta")).v}, data_type="FLOAT", domain="POINT").outputs["Min"]
    cut_ = net("GeometryNodeTrimCurve", {0: line, 2: F(net, "ak_ta").v, 3: F(net, "ak_tb").v}).outputs[0]
    cut_ = net("GeometryNodeDeleteGeometry", {0: cut_, 1: (F(net, "ak_tb") - F(net, "ak_ta")).under(1e-4).v}, domain="CURVE").outputs[0]
    line = either(net, greater(net, low, .99999), cut_, line)
    line = note(net, line, {"ak_ef": 1.0, "ak_gr": 0.0})
    line = either(net, greater(net, I["Tirets"], .01), line, dashes(net, line, I))
    half, flat = net.math("MULTIPLY", I["Épaisseur du trait"], .005), float(C["tbout"])
    sort = {**I, "Extrémités": 2.0 if flat and C["tou"] >= 6 else flat, "Angles": flat}
    tied = band(net, line, half, sort)
    one, _good = union(net, tied, line, half, False if not C["main"] else True)
    return borrow(net, one, tied, "ak_al", OWN)


def shade(net, fond, I, _C):
    """L'ombre dure ou douce des boîtes : leur fond, décalé"""
    blur = u(net, I, "Flou de l'ombre")
    fuzzy = soft(net, fond, blur.least(.005).v, 0.0)
    fuzzy = borrow(net, fuzzy, fond, "ak_al", "ak_af", OWN)
    g = either(net, blur.over(.005).over(.5).v, note(net, fond, {"ak_a": 1.0}), fuzzy)
    g = net("GeometryNodeSetPosition", {0: g, "Offset": net.xyz(u(net, I, "Ombre X").v, (u(net, I, "Ombre Y") * -1).v, 0.0)}).outputs[0]
    return either(net, greater(net, I["Opacité de l'ombre"], .01), None, g)


def adrift(net, geo, z, *marks):
    """En instance marquée comme une ombre : le cadre du calque ne la compte pas, les autres effets la laissent passer, Blender la trie à sa hauteur"""
    g = net("GeometryNodeTranslateInstances", {0: net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0], "Translation": (0.0, 0.0, z), "Local Space": False}).outputs[0]
    for n in ("ak_halo", *marks):
        g = net("GeometryNodeStoreNamedAttribute", {0: g, "Name": n, "Value": True}, data_type="BOOLEAN", domain="INSTANCE").outputs[0]
    return g


def drawn(C, i, cutter):
    """→ corps du groupe : le texte tel quel, ses boîtes à part, et leur découpe si le texte en dépend. cutter : ce qui la dessine, dans boite_coupe.py"""
    pick = lambda keys, **plain: {k: C[k] for k in keys.split()} | plain
    look = "coins cote main penche"

    def body(net, geo, I):
        main, solid, _curves, halos = split(net, geo, I["Matière"])
        pts = nested(net, "Boîte : mesurer", (solid,), I, pick("par mesure haut reunir penche"), units)
        pts = nested(net, "Boîte : tailler", (pts,), I, pick("par mesure cale egal", forme=C["forme"] if C["forme"] in ROUNDED else 0), sized)
        pts = nested(net, "Boîte : bouger", (pts,), I, pick("par entree sortie ordre grad"), moved)
        open_ = net("GeometryNodeDeleteGeometry", {0: pts, 1: F(net, "ak_shut").over(.5).v}, domain="POINT").outputs[0]
        fond = nested(net, "Boîte : fond", (open_,), I, pick("forme " + look, grad=int(C["grad"] == 1)), lambda n, g, J, D: loops(n, g, J, D, True))
        line = nested(net, "Boîte : trait", (open_,), I, pick("forme tou tbout " + look), trait)
        layers = []
        for part, g in ((2, nested(net, "Boîte : ombre", (fond,), I, {}, shade)), (0, either(net, greater(net, I["Opacité du fond"], .01), None, note(net, fond, {"ak_a": 1.0}))),
                        (1, either(net, greater(net, I["Épaisseur du trait"], .01), None, note(net, line, {"ak_a": 1.0})))):
            seen = F(net, "ak_a") * F(net, "ak_al")
            layers.append(note(net, g, {"ak_a": seen if part == 1 else seen * F(net, "ak_af"), PART: float(part)}))
        box = net("GeometryNodeSetMaterial", {"Geometry": join(net, *layers), "Material": I["Matière 2"]}).outputs[0]
        box = adrift(net, box, (DEPTH if C["plan"] else -DEPTH) + i * 5e-5, f"ak_boite{i}")
        hidden = adrift(net, nested(net, "Boîte : découpe", (pts, fond), I, pick("cache sortie penche"), cutter), 0.0, CUTTER + str(i)) if C["cache"] else None
        return join(net, *(g for g in (halos, hidden, box, main) if g is not None))
    return body


def paint(net, i, al):
    """Dans la matière : la couleur et l'opacité du fond, du trait ou de l'ombre"""
    read = lambda n: net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=n).outputs["Fac"]
    mix = lambda k, a, b: net("ShaderNodeMix", {0: k, 6: a, 7: b}, data_type="RGBA").outputs[2]
    hue, share, part = (lambda k: attr(net, prop(i, k), True)), (lambda k: net.math("MULTIPLY", attr(net, prop(i, k)), .01)), read(PART)
    line, shadow = net.math("COMPARE", part, 1.0, .5), net.math("GREATER_THAN", part, 1.5)
    color = mix(shadow, mix(line, mix(read("ak_gr"), hue("couleur"), hue("couleur2")), hue("tcouleur")), hue("ocouleur"))
    pick2 = lambda k, a, b: net("ShaderNodeMix", {0: k, 2: a, 3: b}).outputs[0]
    k = pick2(shadow, pick2(line, share("opacite"), share("topa")), share("oopa"))
    return net.math("MULTIPLY", al, k), color
