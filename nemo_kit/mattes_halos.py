"""Une forme ou un texte qui sert de cache avec une ombre ou une lueur : ce halo ne montre qu'à la mesure de ce qu'on en voit, au lieu de compter comme un rectangle plein.
Seulement pour les caches posés depuis la 0.9.0 (la marque « halos ») : un cache d'avant garde son image"""
from .fx_geo import join, position
from .fx_pile import full, prop
from .nombres import N
from .text_noeuds import A, inputs

FORCE = {"shadow": "opacite", "glow": "force"}          # le réglage qui dit combien ce halo se voit
CASES = 48, 24                                          # le calque découpé se quadrille au plus en autant de cases : au rendu, puis dans la vue


def effets(x):
    """[(numéro, sorte, sa matière, qualité fine ?)] des ombres et des lueurs de ce calque"""
    out = []
    for i, k, actif, _chez in full(x):
        m = actif and k in FORCE and next((m for m in x.modifiers if m.type == "NODES" and m.node_group and m.name.endswith(f" {i}") and "Matière 2" in inputs(m)), None)
        if m and inputs(m)["Matière 2"].value:
            out.append((i, k, inputs(m)["Matière 2"].value, "Halo fin" in m.node_group.name))
    return out


def porte(q, x):
    """Ce cache compte-t-il les halos de ce calque pour ce qu'on en voit ?"""
    return bool(q.halos and effets(x))


def separe(net, x, mesh):
    """→ (la surface sans ses halos, [(effet, son halo)])"""
    out = []
    for e in effets(x):
        sien, mesh = net("GeometryNodeSeparateGeometry", {0: mesh, 1: net("GeometryNodeMaterialSelection", {0: e[2]}).outputs[0]}, domain="FACE").outputs[:2]
        out.append((e, sien))
    return mesh, out


def _suit(net, x, nom, j=None):
    """Un réglage de ce calque, relu à chaque image"""
    n = net("ShaderNodeValue")
    d = n.outputs[0].driver_add("default_value").driver
    d.type = "SUM"
    v = d.variables.new()
    v.targets[0].id, v.targets[0].data_path = x, f'["{nom}"]' + (f"[{j}]" if j is not None else "")
    return N(net, n.outputs[0])


def _lu(net, nom, sans=None, kind="FLOAT"):
    a = net("GeometryNodeInputNamedAttribute", {"Name": nom}, data_type=kind).outputs
    return a["Attribute"] if sans is None else net("GeometryNodeSwitch", {0: a["Exists"], 1: sans, 2: a["Attribute"]}, input_type="FLOAT").outputs[0]


def _voile(net, fin):
    """La transparence du halo, comme la calcule sa matière (fx_flou.veil)"""
    a = N(net, _lu(net, "ak_a", 1.0))
    if not fin:
        return a
    k, v = N(net, _lu(net, "ak_fini", 0.0)), N(net, _lu(net, "ak_doux", 0.0)).least(0).most(1)
    v = v * v * (3 - v * 2)
    v = v + (v ** 2.6 - v) * k.over(1.5)
    return a + (v - a) * k.over(.5)


def valeur(net, x, H, at, clair, sien):
    """Ce que montrent ces halos en ce point, celui de dessus d'abord. La lumière d'une lueur s'ajoute à l'ombre, comme à l'image. clair(net, couleur) : leur luminance, ou None ; sien : ce que ce calque laisse voir de lui à cause de ses propres caches"""
    out, reste = N(net, 0.0), N(net, 1.0)
    for (i, k, _mat, fin), geo in sorted(H, key=lambda h: h[0][1] != "glow"):
        champ = _voile(net, fin) * N(net, _lu(net, A, 1.0)) * sien
        tir = net("GeometryNodeRaycast", {"Target Geometry": geo, "Attribute": champ.v, "Source Position": net.vec("ADD", at, (0.0, 0.0, 10.0)), "Ray Direction": (0.0, 0.0, -1.0), "Ray Length": 20.0}, data_type="FLOAT").outputs
        a = (N(net, net.math("MULTIPLY", tir["Is Hit"], tir["Attribute"])) * _suit(net, x, prop(i, FORCE[k])) * .01).least(0).most(1)
        c = N(net, clair(net, [_suit(net, x, prop(i, "couleur"), j).v for j in range(3)])).most(1) if clair else 1.0
        out, reste = out + reste * a * c, reste if k == "glow" else reste * (1 - a)
    return out.most(1).v


def milieu(net, H, at, franc):
    """Où lire le calque lui-même : la surface est coupée le long de lui, chaque facette y est toute dedans ou toute dehors, sauf s'il a des bords doux"""
    if not H or not franc:
        return at
    return net.vec("MULTIPLY", net("GeometryNodeFieldOnDomain", {0: position(net)}, data_type="FLOAT_VECTOR", domain="FACE").outputs[0], (1.0, 1.0, 0.0))


def dessous(net, k, plein, v, halo):
    """Ce que montre le calque, avec son ombre là où il ne la cache pas"""
    return net.math("ADD", k, net.math("MULTIPLY", net.math("SUBTRACT", 1.0, plein), net.math("MULTIPLY", v, halo)))


def cases(net, H):
    """Des bandes dans les deux sens sur l'étendue de ces halos : le calque découpé en prend assez de points pour suivre leur dégradé"""
    out = []
    most = N(net, net("GeometryNodeSwitch", {0: net("GeometryNodeIsViewport").outputs[0], 1: float(CASES[0]), 2: float(CASES[1])}, input_type="FLOAT").outputs[0])
    for _e, geo in H:
        box = net("GeometryNodeBoundBox", {0: geo}).outputs
        lo, hi = ([N(net, v) for v in tuple(net("ShaderNodeSeparateXYZ", {0: box[n]}).outputs)[:2]] for n in ("Min", "Max"))
        L = [b - a for a, b in zip(lo, hi)]
        case = L[0].least(L[1]) / most
        for n in (0, 1):
            nb = N(net, net.math("CEIL", (L[n] / case.least(1e-6)).v)).least(2)
            large, k = L[n] / nb, 1 - n                 # une bande sur deux : le remplissage compte les autres comme le reste
            debut, pas = [0, 0], [0.0, 0.0]
            debut[n], debut[k], pas[n] = (lo[n] + large / 2).v, ((lo[k] + hi[k]) / 2).v, (large * 2).v
            ligne = net("GeometryNodeMeshLine", {"Count": net.math("CEIL", (nb / 2).v), "Start Location": net.xyz(*debut), "Offset": net.xyz(*pas)}).outputs[0]
            cote = [0, 0]
            cote[n], cote[k] = large.v, L[k].v
            bande = net("GeometryNodeCurvePrimitiveQuadrilateral", {"Width": cote[0], "Height": cote[1]}).outputs[0]
            out.append(net("GeometryNodeRealizeInstances", {0: net("GeometryNodeInstanceOnPoints", {0: ligne, 2: bande}).outputs[0]}).outputs[0])
    return join(net, *out)
