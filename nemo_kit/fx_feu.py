"""L'effet Feu dans un calque : une surface grande comme la compo, qui montre l'image du feu calculé pour ce moment, et les braises.
Le feu reste à sa place dans la compo quand le calque bouge : la fumée et les flammes traînent derrière lui. Tout est natif, donc le rendu marche sans Nemo Kit."""
import bpy
from .comp import PX
from .fx_feu_fluide import HAUT
from .fx_feu_image import CHAUD, VOILE, bas
from .fx_feu_releve import HEURE, MARQUE, MONTRE
from .fx_feu_table import CONTOUR, DERRIERE, KIND, SEUL, START
from .fx_geo import join, split
from .fx_noeuds import attr
from .fx_pieces import named, store
from .fx_pile import prop
from .fx_plus import N

MORE = {KIND: (MONTRE, "Quantité de braises", "Grosseur des braises")}
SOCKETS = ("Repère",)                                   # le repère de la compo posée où se trouve ce calque
COIN, AGE = "ak_feu_uv", "ak_feu_age"                   # où l'on est dans l'image du feu, ou dans une braise ; l'âge d'une braise, -1 pour le feu lui-même
ZERO = 10000                                            # Blender borne le compteur d'images : on part de loin, comme pour une vidéo (temps_video.py)


def garde(o, i):
    """L'objet caché qui garde un feu calculé : ses braises, son image et sa taille ; None tant que rien n'est calculé"""
    h = o.get(f"ak_feu{i}")
    return h if isinstance(h, bpy.types.Object) and isinstance(h.get("image"), bpy.types.Image) else None


def oublie(o, i):
    """L'effet s'en va : ce calque ne tient plus à son feu. Ses images restent sur le disque, pour qu'on puisse annuler"""
    o.pop(f"ak_feu{i}", None)


def debut(o, i):
    """Un texte brûle par son contour ; le reste, par un foyer"""
    if o.type == "FONT":
        o[prop(i, "source")] = float(CONTOUR)


# ---------------------------------------------------------------- la géométrie
def _nappe(net, w, h):
    """Le cadre du feu : la compo, et un quart de plus en haut"""
    g = net("GeometryNodeMeshGrid", {0: w, 1: h * (1 + HAUT), 2: 2, 3: 2})
    p = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeInputPosition").outputs[0]}).outputs
    uv = net.xyz((N(net, p[0]) / w + .5).v, (N(net, p[1]) / (h * (1 + HAUT)) + .5).v)
    g = store(net, store(net, g.outputs[0], COIN, uv, "FLOAT_VECTOR", domain="POINT"), AGE, -1.0, domain="POINT")
    return net("GeometryNodeSetPosition", {0: g, "Offset": (0.0, h * HAUT / 2, 0.0)}).outputs[0]


def _braises(net, I, h):
    """Un petit carré par braise encore chaude ; la matière l'arrondit"""
    geo = net("GeometryNodeObjectInfo", {0: I["Dossier"]}, transform_space="ORIGINAL").outputs["Geometry"]
    size = N(net, net("GeometryNodeAttributeDomainSize", {0: geo}, component="MESH").outputs["Point Count"])
    at = lambda k: N(net, net("GeometryNodeSampleIndex", {0: geo, 1: named(net, "f_image"), 2: k}, data_type="FLOAT", domain="POINT").outputs[0])
    now = (N(net, net("GeometryNodeInputSceneTime").outputs["Frame"]) + .001).floor().least(at(0)).most(at((size - 1).least(0).v))
    pts = net("GeometryNodeMeshToPoints", {0: geo}, mode="VERTICES").outputs[0]
    away = abs(N(net, named(net, "f_image")) - now).over(.5) + N(net, named(net, "f_qui")).over(N(net, I["Quantité de braises"]) * .01)
    pts = net("GeometryNodeDeleteGeometry", {0: pts, 1: away.over(.5).v}, domain="POINT").outputs[0]
    age = N(net, named(net, "f_age"))
    one = net("GeometryNodeMeshGrid", {0: 2.0, 1: 2.0, 2: 2, 3: 2}).outputs[0]
    one = store(net, one, COIN, net("GeometryNodeInputPosition").outputs[0], "FLOAT_VECTOR", domain="POINT")
    big = (N(net, named(net, "f_graine")) * .0012 + .0011) * (1 - age * .5) * N(net, I["Grosseur des braises"]) * (.01 * 1.6 * h)
    inst = net("GeometryNodeInstanceOnPoints", {"Points": store(net, pts, AGE, age.v, domain="POINT"), "Instance": one, "Scale": net.xyz(big.v, big.v, 1.0)}).outputs[0]
    return net("GeometryNodeRealizeInstances", {0: inst}).outputs[0]


def body(taille, derriere):
    """taille : celle de la compo, en unités, quand le feu a été calculé ; None : rien de calculé"""
    def make(net, geo, I):
        main, _solid, _curves, halos = split(net, geo, I["Matière"])
        if taille is None:
            return join(net, main, halos)
        w, h = taille
        fire = join(net, _nappe(net, w, h), net("GeometryNodeSetPosition", {0: _braises(net, I, h), "Offset": (0.0, 0.0, .0002)}).outputs[0])
        fire = net("GeometryNodeSetMaterial", {"Geometry": store(net, fire, MARQUE, 1.0, domain="POINT"), "Material": I["Matière 2"]}).outputs[0]
        home = net("GeometryNodeObjectInfo", {0: I["Repère"]}, transform_space="ORIGINAL").outputs["Transform"]
        fire = net("GeometryNodeTransform", {0: fire, "Mode": "Matrix", "Transform": home}).outputs[0]
        # posé dans la compo, puis ramené dans le repère du calque, à sa profondeur
        me = net("GeometryNodeObjectInfo", {0: net("GeometryNodeSelfObject").outputs[0]}, transform_space="ORIGINAL").outputs
        z, was = (N(net, net("ShaderNodeSeparateXYZ", {0: q["Location"]}).outputs[2]) for q in (me, net("GeometryNodeObjectInfo", {0: I["Repère"]}, transform_space="ORIGINAL").outputs))
        fire = net("GeometryNodeSetPosition", {0: fire, "Offset": net.xyz(0.0, 0.0, (z - was + (-.0006 if derriere else .0006)).v)}).outputs[0]
        fire = net("GeometryNodeTransform", {0: fire, "Mode": "Matrix", "Transform": net("FunctionNodeInvertMatrix", {0: me["Transform"]}).outputs[0]}).outputs[0]
        main = net("GeometryNodeSwitch", {0: N(net, I[MONTRE]).over(.5).v, 2: main}, input_type="GEOMETRY").outputs[0]
        return join(net, *((halos, fire, main) if derriere else (halos, main, fire)))
    return make


def recipe(o, i, _kind, name, _letters):
    h = garde(o, i)
    derriere = int(o.get(prop(i, "couche"), START["couche"])) == DERRIERE
    if h is None:
        return body(None, False), name + " (à calculer)"
    w, hh = (v / PX for v in h["taille"])
    return body((w, hh), derriere), f"{name} ({w:g}×{hh:g}{', derrière' if derriere else ''})"


def clock(o, m, sid, name, i, _scene):
    """Les entrées qui ne sont pas du temps, mais que le modificateur lit d'une façon à part"""
    from .fx_noeuds import drive
    if name == MONTRE:
        getattr(m.properties.inputs, sid).value = float(int(o.get(prop(i, "couche"), START["couche"])) != SEUL)
    else:
        drive(o, m, sid, prop(i, "braises" if name.startswith("Quantité") else "btaille"))


def given(o, i):
    """Les objets que lit le groupe"""
    from .comp_lu import frames
    L = frames(o)
    return {"Dossier": garde(o, i), "Repère": L[0][1] if L else None}


# ---------------------------------------------------------------- la matière
def _heure(o):
    """L'image de la compo, tenue sur le calque : dans un dossier remappé, le kit la remplace par celle du dossier (temps_contenu.py)"""
    if o.animation_data and any(d.data_path == f'["{HEURE}"]' for d in o.animation_data.drivers):
        return
    o[HEURE] = 1.0
    c = o.driver_add(f'["{HEURE}"]')
    for k in list(c.modifiers):
        c.modifiers.remove(k)
    c.driver.type, c.driver.expression = "SCRIPTED", "frame"


def _lit(net, o, h, uv):
    """L'image du feu à cette heure"""
    n = net("ShaderNodeTexImage", {0: uv}, interpolation="Linear", extension="EXTEND")
    n.name, n.image = "AK_fx_cache_feu", h["image"]
    u = n.image_user
    u.frame_start, u.frame_duration, u.use_cyclic, u.use_auto_refresh = -ZERO, 10 ** 6, False, True
    d = u.driver_add("frame_offset").driver
    d.type = "SCRIPTED"
    v = d.variables.new()
    v.name, v.targets[0].id, v.targets[0].data_path = "i", o, f'["{HEURE}"]'
    d.expression = f"1+min(max(floor(i+.001)-{int(h['debut'])},0),{int(h['images']) - 1})-frame-{ZERO + 1}"
    return net("ShaderNodeSeparateColor", {0: n.outputs[0]}).outputs


def _pas(net, a, b, x):
    return N(net, net("ShaderNodeMapRange", {0: x.v, 1: a, 2: b}, interpolation_type="SMOOTHSTEP").outputs[0])


def _fois(net, c, k):
    return net.vec("MULTIPLY", c, net.xyz(k.v, k.v, k.v))


def shade(net, i, al, o):
    """La lumière du feu s'ajoute à ce qu'il y a derrière, comme un écran : jamais plus blanc que blanc. Son cœur et sa fumée cachent un peu le fond"""
    clear = lambda c=(1, 1, 1, 1): net("ShaderNodeBsdfTransparent", {0: c}).outputs[0]
    h = o and garde(o, i)
    if not h:
        return clear()
    _heure(o)
    geo = lambda n: net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=n).outputs
    val = lambda k, m=.01: N(net, attr(net, prop(i, k))) * m
    H, W = h["grille"]
    part = bas(H) / (H + bas(H))                        # la bande du halo, en bas de l'image
    g = net("ShaderNodeSeparateXYZ", {0: geo(COIN)["Vector"]}).outputs
    x, y = N(net, g[0]), N(net, g[1])
    demi = .5 / (H + bas(H))
    r, s, b = (N(net, c) for c in _lit(net, o, h, net.xyz(x.v, (y * (1 - part) + part).least(part + demi).v))[:3])
    q = N(net, _lit(net, o, h, net.xyz((x * .25).most(.25 - 2 / W).v, (y * part).most(part - demi * 3).v))[0])
    t, relief = r * r * CHAUD, b * .75 + .65
    fumee = (s * s * VOILE * val("fumee")).most(.95) * (1 - _pas(net, .08, .24, t))
    teinte = lambda k, m: _fois(net, attr(net, prop(i, k), True), N(net, m))
    fond, orange, coeur, blanc = teinte("couleur", 1.0), teinte("couleur2", 1.15), teinte("couleur3", 2.0), teinte("couleur4", 4.6)
    c = net.mix(_pas(net, .05, .16, t).v, _fois(net, fond, N(net, .55)), fond)
    for u, v, plus in ((.12, .34, orange), (.32, .62, coeur), (.56, .98, blanc)):
        c = net.mix(_pas(net, u, v, t).v, c, plus)
    a = _pas(net, .045, .15, t) * (_pas(net, .2, .5, t) * .22 + .75)
    cache = a * _pas(net, .30, .80, t) * .55
    lueur = net.vec("ADD", _fois(net, attr(net, prop(i, "cfumee"), True), fumee * (1 - cache)), _fois(net, c, a * relief))
    lueur = net.vec("ADD", lueur, _fois(net, attr(net, prop(i, "couleur2"), True), q * q * val("halo") * .42))
    plein = fumee * (1 - cache) + cache
    # une braise : un point qui s'éteint en vieillissant
    age = N(net, geo(AGE)["Fac"])
    rond = 1 - _pas(net, .35, 1.0, (x * x + y * y).root())
    feu = age.under(-.5)
    lueur = net.mix(feu.v, _fois(net, attr(net, prop(i, "cbraise"), True), rond * 3.4 * (1 - age).least(0)), lueur)
    plein = plein * feu
    # la lumière forte sature vers le blanc au lieu d'être coupée
    lum = _fois(net, lueur, val("eclat") * -1.2)
    lum = net.vec("SUBTRACT", (1.0, 1.0, 1.0), net("ShaderNodeCombineXYZ", {n: net.math("EXPONENT", v) for n, v in enumerate(net("ShaderNodeSeparateXYZ", {0: lum}).outputs)}).outputs[0])
    k = N(net, al) * val("opacite")
    lum, plein = _fois(net, lum, k), plein * k
    derriere = _fois(net, net.vec("SUBTRACT", (1.0, 1.0, 1.0), lum), 1 - plein)
    return net("ShaderNodeAddShader", {0: clear(derriere), 1: net("ShaderNodeEmission", {0: lum, 1: 1.0}).outputs[0]}).outputs[0]
