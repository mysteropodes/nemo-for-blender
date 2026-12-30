"""Le flou de chaque lettre, donné par les animateurs de texte. Les lettres le portent jusqu'au bout de la pile ; là, chaque lettre floue devient une petite grille à la vraie cloche (fx_flou)"""
from . import caches, fx_flou, fx_pile, lettres_etirees
from .fx_geo import join, split
from .fx_noeuds import drive
from .fx_plus import N
from .langue import fr
from .mattes_lettres import FLOUE
from .text_lu import KIND, SPEC, used
from .text_noeuds import A, COL, _named, _store, _tree, inputs

KEY = "t_flou"
RAYON, NOM = "ak_fl", "AK Flou des lettres"
MOST = 14000, 2500                                      # points de la grille d'une lettre, au plus : au rendu, puis dans la vue


def _part(net, geo, I):
    """Juste après l'animateur : le poids de la lettre est encore noté dessus"""
    r = net.math("MULTIPLY", net.math("ABSOLUTE", _named(net, "ak_w", "FLOAT")), net.math("MULTIPLY", I[fr(SPEC[KEY][1])], .01))
    return _store(net, geo, RAYON, net.math("ADD", _named(net, RAYON, "FLOAT"), r), "FLOAT")


def _fond_etire(net, geo, I):
    return _fond(net, geo, I, True)


def _fond_cache(net, geo, I):
    return _fond(net, geo, I, False, True)


def _fond_etire_cache(net, geo, I):
    return _fond(net, geo, I, True, True)


def _fond(net, geo, I, etire=False, cache=False):
    """Les lettres nettes telles quelles ; les floues, une par une, chacune sur sa grille"""
    lit = lambda n, k: net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type=k).outputs["Attribute"]
    pose = lambda g, n, v, k="FLOAT": net("GeometryNodeStoreNamedAttribute", {0: g, "Name": n, "Value": v}, data_type=k, domain="POINT").outputs[0]
    _m, geo, _t, halos = split(net, geo, I["Matière"])                                     # boîtes, ombres et lueurs restent des instances : Blender les trie à leur hauteur
    moi = net("GeometryNodeMaterialSelection", {0: I["Matière"]}).outputs[0]
    q = net("GeometryNodeSeparateGeometry", {0: geo, 1: moi}, domain="FACE").outputs
    corps, reste = q[0], q[1]
    q = net("GeometryNodeSeparateGeometry", {0: corps, 1: net.math("GREATER_THAN", lit(RAYON, "FLOAT"), .002)}, domain="FACE").outputs
    floues, nettes = q[0], pose(q[1], "ak_a", 1.0)
    combien = net("GeometryNodeAttributeStatistic", {0: floues, 2: lit("ak_l0", "INT")}, data_type="FLOAT", domain="POINT").outputs["Max"]
    vide = net("GeometryNodeAttributeDomainSize", {0: floues}).outputs["Face Count"]
    tous = net("GeometryNodePoints", {"Count": net("GeometryNodeSwitch", {0: net.math("GREATER_THAN", vide, 0), 1: 0, 2: net.math("ADD", combien, 1.0)}, input_type="INT").outputs[0]}).outputs[0]
    zone, bout = net("GeometryNodeForeachGeometryElementInput"), net("GeometryNodeForeachGeometryElementOutput")
    zone.pair_with_output(bout)
    bout.domain = "POINT"
    net.tree.links.new(tous, zone.inputs["Geometry"])
    ici = net("FunctionNodeCompare", {"A": lit("ak_l0", "INT"), "B": zone.outputs["Index"]}, data_type="INT", operation="EQUAL").outputs[0]
    une = net("GeometryNodeSeparateGeometry", {0: floues, 1: ici}, domain="FACE").outputs[0]
    sien = lambda n, k: net("GeometryNodeSampleIndex", {0: une, 1: lit(n, k), 2: 0}, data_type=k, domain="POINT").outputs[0]
    g = fx_flou.soft(net, une, sien(RAYON, "FLOAT"), 0.0, 0.0, most=MOST)
    g = pose(pose(g, A, sien(A, "FLOAT")), COL, sien(COL, "FLOAT_COLOR"), "FLOAT_COLOR")
    if etire:                                              # la traînée s'efface aussi dans le flou
        ou = net("GeometryNodeInputPosition").outputs[0]
        voile = net("GeometryNodeSampleNearestSurface", {"Mesh": une, "Value": lit(lettres_etirees.RESTE, "FLOAT"), "Sample Position": ou}, data_type="FLOAT").outputs[0]
        g = pose(g, lettres_etirees.RESTE, voile)
    g = pose(g, "ak_l0", zone.outputs["Index"], "INT")
    if cache:                                              # sous un cache, la découpe doit reconnaître ces grilles
        g = pose(g, FLOUE, True, "BOOLEAN")
    g = net("GeometryNodeSetMaterial", {"Geometry": g, "Material": I["Matière"]}).outputs[0]
    g = net("GeometryNodeSwitch", {0: net.math("GREATER_THAN", net("GeometryNodeAttributeDomainSize", {0: une}).outputs["Face Count"], 0), 2: g}, input_type="GEOMETRY").outputs[0]            # une lettre nette ou une espace
    net.tree.links.new(g, [s for s in bout.inputs if s.type == "GEOMETRY"][-1])                   # son nom suit la langue de Blender
    faites = [s for s in bout.outputs if s.type == "GEOMETRY"][-1]
    return join(net, halos, reste, nettes, faites)


def on(o):
    """Un flou posé sur tout le calque passe avant : il a déjà refait les lettres"""
    L = [(i, k) for i, k, act in fx_pile.stack(o) if act]
    return any(k == KIND and KEY in used(o, i) for i, k in L) and not any(k in ("blur", "feather") for _i, k in L)


def apres(o, add, i):
    if KEY in used(o, i):
        m, ids = add(f"AK Part de flou {i}", _tree("Part de flou", [(fr(SPEC[KEY][1]), "Float")], _part))
        drive(o, m, ids[fr(SPEC[KEY][1])], fx_pile.prop(i, KEY))


def fin(o, mat):
    """Tout au bout de la pile"""
    if on(o):
        m = o.modifiers.new(NOM, "NODES")
        etire, cache = lettres_etirees.on(o), bool(caches.live(o))
        body = (_fond_etire_cache if cache else _fond_etire) if etire else _fond_cache if cache else _fond
        m.node_group, m.show_in_editmode = _tree("Flou des lettres" + " étirées" * etire + " sous un cache" * cache, [("Matière", "Material")], body), False
        inputs(m)["Matière"].value = mat
