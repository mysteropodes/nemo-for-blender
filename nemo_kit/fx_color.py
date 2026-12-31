"""Effets de couleur et flou d'image : une chaîne de nœuds entre la couleur du calque et sa matière."""
import bpy
from . import curves, fx_brule, fx_dedans, fx_dosage, fx_dosage_images, fx_edge, fx_encre, fx_flou, fx_flou_image, fx_lut, fx_motifs, fx_noir, fx_palette, fx_pluie, fx_plus, fx_remue, fx_shift, fx_tons, fx_trames, legeres, lettres_etirees, lettres_flou, plume_masque, text_noeuds, text_range      # noqa: F401 : chaque fx_ range ses calculs dans fx_plus
from .blending import apply_mode
from .comp import PX
from .fx_alpha import alpha_step, pct
from .fx_noeuds import BOX, TAG, attr, chained, clean, image_node, lookup, place, visible
from .fx_pile import aim, full, prop
from .fx_plus import simple
from .net import Net
from .net_boucle import menage
from .reperes import scenes


def touched(net, sorts, color, chain=False):
    """La couleur que donnent les effecteurs, là où ils touchent les copies"""
    from .fx_more import zoned
    from .fx_cloneur import TONE, shade
    for i in sorted(int(s[7:]) for s in sorts if s.startswith("cloneur")):
        hue = net("ShaderNodeMix", {0: shade(net, TONE), 6: attr(net, prop(i, "couleur"), True), 7: attr(net, prop(i, "couleur2"), True)}, data_type="RGBA").outputs[2]
        n = net("ShaderNodeMix", {0: net.math("MULTIPLY", pct(net, prop(i, "dose")), net.math("GREATER_THAN", attr(net, prop(i, "teinte")), .5)), 6: color, 7: hue}, data_type="RGBA")
        color = (chained(n, 6) if chain else n).outputs[2]
    for i in sorted(int(s[8:]) for s in sorts if s.startswith("effector")):
        k = net.math("MULTIPLY", zoned(net, i), pct(net, prop(i, "dose")))
        n = net("ShaderNodeMix", {0: k, 6: color, 7: attr(net, prop(i, "couleur"), True)}, data_type="RGBA")
        color = (chained(n, 6) if chain else n).outputs[2]
    return color


def cells(net, a, home, line=0.0):
    """Cases d'une grille posée au centre du calque → (coordonnées dans la case, numéro de colonne, numéro de rangée)"""
    g = net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeTexCoord", object=home).outputs["Object"]}).outputs
    x = net.math("DIVIDE", net.math("SUBTRACT", net.math("MULTIPLY", g[0], PX), a("x")), net.math("MAXIMUM", a("largeur"), 1.0))
    y = net.math("DIVIDE", net.math("ADD", net.math("MULTIPLY", g[1], PX), a("y")), net.math("MAXIMUM", a("hauteur"), 1.0))
    return x, y


COLORS = {"fill", "invert", "tint", "hue", "bright", "ramp", "curves", "levels", "fractal", "expo", "postcol", "seuil", "tri", "quatre", "grille", "damier", "grain", "lut", "couche"} | fx_plus.TONE | fx_plus.LIGHT


def color_step(net, kind, i, src, home=None, size=(1, 1), owner=None):
    a = lambda k, color=False: attr(net, prop(i, k), color)
    p = lambda k: pct(net, prop(i, k))

    def blend(fac, new):
        n = chained(net("ShaderNodeMix", data_type="RGBA"), 6)
        for k, v in ((0, fac), (6, src), (7, new)):
            net.put(n.inputs[k], v)
        return n.outputs[2]
    if kind == "fill":
        return blend(p("opacite"), a("couleur", True))
    if kind == "lut":
        img = fx_lut.table(owner, i) if owner else None
        return blend(p("total"), fx_lut.shader(net, img, src)) if img else src
    if kind == "invert":
        inv = net("ShaderNodeInvert", {"Fac": 1.0, "Color": src})
        return blend(p("total"), inv.outputs[0])
    if kind == "tint":
        grey = net("ShaderNodeRGBToBW", {0: src}).outputs[0]
        return blend(p("total"), net.mix(grey, a("noir", True), a("blanc", True)))
    if kind == "hue":
        n = chained(net("ShaderNodeHueSaturation"), 4)
        for k, v in (("Hue", net.math("FRACT", net.math("ADD", net.math("DIVIDE", a("teinte"), 360.0), .5))), ("Saturation", net.math("ADD", p("sat"), 1.0)),
                     ("Value", net.math("ADD", p("lum"), 1.0)), ("Fac", 1.0), ("Color", src)):
            net.put(n.inputs[k], v)
        return n.outputs[0]
    if kind == "bright":
        n = net("ShaderNodeBrightContrast", {0: src, 1: p("lum"), 2: p("con")})
        return chained(n, 0).outputs[0]
    if kind == "ramp":
        g = net("ShaderNodeSeparateXYZ", {0: place(net, home, size)}).outputs
        t = net.math("RADIANS", a("angle"))
        y = net.math("ADD", net.math("MULTIPLY", g[0], net.math("SINE", t)), net.math("MULTIPLY", g[1], net.math("COSINE", t)))
        f = net("ShaderNodeClamp", {0: net.math("SUBTRACT", .5, y)}).outputs[0]
        return blend(net.math("SUBTRACT", 1.0, p("melange")), net.mix(f, a("a", True), a("b", True)))
    if kind == "curves":
        return blend(p("total"), curves.group(net, owner, i, src))
    if kind == "levels":
        return chained(*levels(net, src, a)).outputs[2]
    if kind == "fractal":
        at = net("ShaderNodeTexCoord", object=home).outputs["Object"]
        at = net.vec("MULTIPLY", at, (1, 1, 0)) if home and home.get(BOX) else at      # le rang du calque dans sa compo ne change pas les nuages
        t = net("ShaderNodeTexNoise", {"Vector": scaled(net, at, net.math("DIVIDE", 100.0, net.math("MAXIMUM", a("taille"), 1.0))), "W": net.math("DIVIDE", a("evolution"), 360.0),
                                       "Scale": 1.0, "Detail": net.math("SUBTRACT", a("detail"), 1.0), "Roughness": .6}, noise_dimensions="4D")
        g = net.math("ADD", net.math("MULTIPLY", net.math("SUBTRACT", t.outputs[0], .5), net.math("MULTIPLY", p("con"), 2.2)), net.math("ADD", p("lum"), .5))
        g = net.math("POWER", net("ShaderNodeClamp", {0: g}).outputs[0], 2.2)
        return blend(p("opacite"), net("ShaderNodeCombineColor", {0: g, 1: g, 2: g}).outputs[0])
    if kind in fx_plus.LIGHT:
        return blend(1.0, fx_plus.light(net, kind, src, a, lambda k: a(k, True), *fx_plus.here(net, home), fx_plus.opts(owner, i, kind)))
    if kind == "couche":
        return blend(1.0, fx_tons.couche(net, i, src, owner, a))
    if kind in {"expo", "postcol", "seuil", "tri"} | fx_plus.TONE:
        return blend(1.0, simple(net, kind, src, a, lambda k: a(k, True)))
    if kind == "quatre":
        g = net("ShaderNodeSeparateXYZ", {0: net.vec("ADD", place(net, home, size), (.5, .5, 0))}).outputs
        u, v = (net("ShaderNodeClamp", {0: x}).outputs[0] for x in (g[0], g[1]))
        c = net.mix(v, net.mix(u, visible(net, a("c", True)), visible(net, a("d", True))), net.mix(u, visible(net, a("a", True)), visible(net, a("b", True))))
        return blend(p("opacite"), visible(net, c, True))
    if kind == "grille":
        x, y = cells(net, a, home)
        near = lambda v, n: net.math("MULTIPLY", net.math("PINGPONG", v, .5), a(n))      # distance au trait le plus proche, en pixels
        on = net.math("LESS_THAN", net.math("MINIMUM", near(x, "largeur"), near(y, "hauteur")), net.math("MULTIPLY", a("bord"), .5))
        return blend(net.math("MULTIPLY", on, p("opacite")), a("couleur", True))
    if kind == "damier":
        x, y = cells(net, a, home)
        on = net.math("FLOORED_MODULO", net.math("ADD", net.math("FLOOR", x), net.math("FLOOR", y)), 2.0)
        return blend(net.math("MULTIPLY", on, p("opacite")), a("couleur", True))
    if kind == "grain":
        f = net("ShaderNodeValue")
        d = f.outputs[0].driver_add("default_value").driver
        d.type, d.expression = "SCRIPTED", "frame"
        w = net.vec("FLOOR", net.vec("MULTIPLY", net("ShaderNodeTexCoord", object=home).outputs["Object"], (PX / 1.5, PX / 1.5, 0.0)))
        n = net("ShaderNodeTexWhiteNoise", {"Vector": w, "W": net.math("MULTIPLY", f.outputs[0], 1.37)}, noise_dimensions="4D").outputs["Value"]
        k = net.math("MULTIPLY", net.math("SUBTRACT", n, .5), net.math("MULTIPLY", p("quantite"), 1.2))
        return blend(1.0, visible(net, net.vec("MAXIMUM", net.vec("ADD", visible(net, src), net.xyz(k, k, k)), (0, 0, 0)), True))
    if kind == "key":                                   # le vert (ou le bleu) renvoyé par le fond sur les bords s'enlève
        c, k = net("ShaderNodeSeparateColor", {0: src}).outputs, net("ShaderNodeSeparateColor", {0: a("couleur", True)}).outputs
        green = net.math("GREATER_THAN", k[1], net.math("MAXIMUM", k[0], k[2]))
        blue = net.math("GREATER_THAN", k[2], net.math("MAXIMUM", k[0], k[1]))
        less = lambda v, m, on: net.math("SUBTRACT", v, net.math("MULTIPLY", net.math("MAXIMUM", net.math("SUBTRACT", v, m), 0.0), net.math("MULTIPLY", on, p("bord"))))
        out = net("ShaderNodeCombineColor", {0: c[0], 1: less(c[1], net.math("MAXIMUM", c[0], c[2]), green), 2: less(c[2], net.math("MAXIMUM", c[0], c[1]), blue)}).outputs[0]
        return blend(1.0, out)
    return src


def scaled(net, v, k):
    n = net("ShaderNodeVectorMath", {0: v}, operation="SCALE")
    net.put(n.inputs["Scale"], k)
    return n.outputs[0]


def levels(net, src, val):
    """Niveaux, calculés sur l'image telle qu'on la voit (0 à 255), comme dans After → (premier nœud…, entrée d'origine)"""
    v = lambda k: net.math("DIVIDE", val(k), 255.0)
    ib, iw, ob, ow = v("ib"), v("iw"), v("ob"), v("ow")
    c = net("ShaderNodeGamma", {0: src, 1: 1 / 2.2}).outputs[0]
    grey = lambda x: net.xyz(x, x, x)
    c = net.vec("DIVIDE", net.vec("SUBTRACT", c, grey(ib)), grey(net.math("MAXIMUM", net.math("SUBTRACT", iw, ib), .001)))
    c = net.vec("MINIMUM", net.vec("MAXIMUM", c, (0, 0, 0)), (1, 1, 1))
    c = net("ShaderNodeGamma", {0: c, 1: net.math("DIVIDE", 1.0, net.math("MAXIMUM", val("gamma"), .01))}).outputs[0]
    c = net.vec("ADD", grey(ob), net.vec("MULTIPLY", c, grey(net.math("SUBTRACT", ow, ob))))
    n = net("ShaderNodeMix", {0: 1.0, 6: src, 7: net("ShaderNodeGamma", {0: c, 1: 2.2}).outputs[0]}, data_type="RGBA")
    return n, 6


def blocks(net, node, i):
    """Mosaïque : tout un bloc lit la couleur de son centre"""
    old = lookup(net, node)
    n = net.xyz(net.math("MAXIMUM", net.math("ROUND", attr(net, prop(i, "h"))), 1.0), net.math("MAXIMUM", net.math("ROUND", attr(net, prop(i, "v"))), 1.0), 1.0)
    big = chained(net("ShaderNodeVectorMath", {0: old, 1: n}, operation="MULTIPLY"), 0)
    mid = net.vec("DIVIDE", net.vec("ADD", net.vec("FLOOR", big.outputs[0]), (.5, .5, 0)), n)
    last = chained(net("ShaderNodeMix", {4: old, 5: mid}, data_type="VECTOR"), 4)
    last.inputs[0].default_value = 1.0
    net.put(node.inputs[0], last.outputs[1])


def smear(net, node, i):
    """Flou directionnel : chaque échantillon lit l'image un peu plus loin sur une ligne"""
    old = lookup(net, node)
    w, h = legeres.taille(node.image) if node.image else (0, 0)
    u = net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", net("ShaderNodeTexCoord").outputs["Window"], (6353.0, 7477.0, 1.0))}, noise_dimensions="3D").outputs["Value"]
    r = net.math("MULTIPLY", net.math("SUBTRACT", u, .5), net.math("MULTIPLY", attr(net, prop(i, "rayon")), 2.0))
    t = net.math("RADIANS", attr(net, prop(i, "angle")))
    d = net.xyz(net.math("DIVIDE", net.math("MULTIPLY", r, net.math("SINE", t)), float(w or 1920)), net.math("DIVIDE", net.math("MULTIPLY", r, net.math("COSINE", t)), float(h or 1080)))
    net.put(node.inputs[0], chained(net("ShaderNodeVectorMath", {0: old, 1: d}, operation="ADD"), 0).outputs[0])


def tiles(net, node, i):
    """Mosaïque de mouvement : le rectangle a la taille de la sortie, l'image s'y répète"""
    a, old = (lambda k: attr(net, prop(i, k))), lookup(net, node)
    m, d, s = (lambda x, y: net.math("MULTIPLY", x, y)), (lambda x, y: net.math("DIVIDE", x, y)), (lambda x, y: net.math("SUBTRACT", x, y))
    w, h = legeres.taille(node.image) if node.image else (0, 0)
    first = chained(net("ShaderNodeVectorMath", {0: old, 1: (.5, .5, 0)}, operation="SUBTRACT"), 0)
    g = net("ShaderNodeSeparateXYZ", {0: first.outputs[0]}).outputs
    x = d(s(m(g[0], pct(net, prop(i, "sl"))), d(a("x"), float(w or 1920))), net.math("MAXIMUM", pct(net, prop(i, "l")), .01))
    y = d(net.math("ADD", m(g[1], pct(net, prop(i, "sh"))), d(a("y"), float(h or 1080))), net.math("MAXIMUM", pct(net, prop(i, "h")), .01))
    row = net.math("FLOOR", net.math("ADD", y, .5))
    x = s(x, m(net.math("FRACT", d(a("phase"), 360.0)), net.math("ROUND", net.math("FLOORED_MODULO", row, 2.0))))
    flip = net.math("GREATER_THAN", a("miroir"), 50.0)

    def one(v):
        n = net.math("FLOOR", net.math("ADD", v, .5))
        turn = s(1.0, m(m(net.math("ROUND", net.math("FLOORED_MODULO", n, 2.0)), flip), 2.0))
        return net.math("ADD", m(s(v, n), turn), .5)
    last = chained(net("ShaderNodeMix", {4: old, 5: net.xyz(one(x), one(y))}, data_type="VECTOR"), 4)
    last.inputs[0].default_value = 1.0
    net.put(node.inputs[0], last.outputs[1])
    node["ak_bords"], node.extension = node.get("ak_bords", node.extension), "EXTEND"


def pushed(net, node, i, far):
    """Déplacement par carte : le rouge pousse en largeur, le vert en hauteur, le gris moyen ne bouge rien"""
    from .mattes_image import image_at
    old = lookup(net, node)
    w, h = legeres.taille(node.image) if node.image else (0, 0)
    t = image_at(net, far)
    c = net("ShaderNodeSeparateColor", {0: visible(net, t.outputs["Color"])}).outputs
    one = lambda v, k, n: net.math("MULTIPLY", net.math("MULTIPLY", net.math("SUBTRACT", v, .5), t.outputs["Alpha"]), net.math("MULTIPLY", attr(net, prop(i, k)), n))
    d_ = net.xyz(one(c[0], "x", -2.0 / (w or 1920)), one(c[1], "y", 2.0 / (h or 1080)))
    net.put(node.inputs[0], chained(net("ShaderNodeVectorMath", {0: old, 1: d_}, operation="ADD"), 0).outputs[0])


def spin(net, node, i):
    """Flou radial : chaque échantillon lit l'image un peu plus loin du centre, ou un peu tourné autour"""
    old, a = lookup(net, node), lambda k: attr(net, prop(i, k))
    w, h = legeres.taille(node.image) if node.image else (0, 0)
    w, h = float(w or 1920), float(h or 1080)
    u = net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", net("ShaderNodeTexCoord").outputs["Window"], (5381.0, 8219.0, 1.0))}, noise_dimensions="3D").outputs["Value"]
    r = net.math("SUBTRACT", u, .5)
    c = net.xyz(net.math("ADD", net.math("DIVIDE", a("x"), w), .5), net.math("SUBTRACT", .5, net.math("DIVIDE", a("y"), h)))
    first = chained(net("ShaderNodeVectorMath", {0: old, 1: c}, operation="SUBTRACT"), 0)
    v = net.vec("MULTIPLY", first.outputs[0], (w, h, 0.0))
    v = net("ShaderNodeVectorRotate", {"Vector": v, "Angle": net.math("MULTIPLY", r, net.math("RADIANS", a("rot")))}, rotation_type="Z_AXIS").outputs[0]
    v = scaled(net, v, net.math("ADD", 1.0, net.math("MULTIPLY", r, net.math("MULTIPLY", a("zoom"), .01))))
    v = net.vec("ADD", net.vec("DIVIDE", v, (w, h, 1.0)), c)
    last = chained(net("ShaderNodeMix", {4: old, 5: v}, data_type="VECTOR"), 4)
    last.inputs[0].default_value = 1.0
    net.put(node.inputs[0], last.outputs[1])


def jitter(net, node, i):
    """Flou d'image : chaque échantillon lit l'image un peu à côté, selon une cloche ; la moyenne fait le flou."""
    old = node.inputs[0].links[0].from_socket if node.inputs[0].is_linked else net("ShaderNodeTexCoord").outputs["UV"]
    w, h = legeres.taille(node.image) if node.image else (0, 0)
    noise = net("ShaderNodeTexWhiteNoise", {0: net.vec("MULTIPLY", net("ShaderNodeTexCoord").outputs["Window"], (7919.0, 6271.0, 1.0))}, noise_dimensions="3D")
    u = net("ShaderNodeSeparateColor", {0: noise.outputs["Color"]}).outputs
    r = net.math("SQRT", net.math("MULTIPLY", net.math("LOGARITHM", net.math("MAXIMUM", u[0], 1e-5), 2.718281828), -2.0))
    r = net.math("MULTIPLY", r, net.math("MULTIPLY", attr(net, prop(i, "rayon")), .5))
    t = net.math("MULTIPLY", u[1], 6.2831853)
    d = net.xyz(net.math("DIVIDE", net.math("MULTIPLY", r, net.math("COSINE", t)), float(w or 1920)), net.math("DIVIDE", net.math("MULTIPLY", r, net.math("SINE", t)), float(h or 1080)))
    add = chained(net("ShaderNodeVectorMath", {0: old, 1: d}, operation="ADD"), 0)
    net.put(node.inputs[0], add.outputs[0])
    if node.extension == "REPEAT":
        node.extension = "EXTEND"


def moves(net, lues, kind, i, home, o, out, k, past, holes):
    """Un effet qui fait lire l'image ailleurs, ou plusieurs fois → la couleur, si c'est elle qu'il change. lues : les lectures de l'image ; k : la part d'un effet dosé ; past : les effets posés avant lui ; holes : reçoit ce qu'il creuse"""
    from .fx_pile import carte
    way = {"mosaic": blocks, "dblur": smear, "tile": tiles, "rblur": spin, "blur": jitter}.get(kind)
    step = (lambda node: way(net, node, i)) if way else (lambda node: fx_plus.unfold(net, node, i, kind, o)) if kind in fx_plus.UV else None
    if kind == "choke":
        step = lambda node: fx_edge.image(net, node, i, o, [(n, q, h) for n, q, _a, h in past if q in fx_edge.KEYED])
    if kind == "disp" and carte(o, i):
        step = lambda node: pushed(net, node, i, carte(o, i))
    if step:
        holes.append(lues.passe(step, k))
    return fx_dedans.image(net, lues.node, kind, i, home or o, o, out) if kind in fx_dedans.IMAGE else out


def veiled(net, o, fx):
    """Le flou fin d'une forme, entier ou dosé"""
    i, home = next(((i, home) for i, kind, _on, home in fx if kind == "blur"), (0, None))
    k = fx_dosage.du_calque(net, o, i, home) if i and fx_flou.fine(o, i, home) else None
    kinds = {s[1] for s in fx}
    return fx_flou.veil(net) if k is None else fx_flou.partial(net, attr(net, prop(i, "rayon")), k, "stroke" in kinds and "tube" not in kinds)


def before(net, fx, img, size, o):
    """Les effets de couleur déjà posés, à refaire sur un autre point de l'image → fonction (couleur, transparence) → les deux"""
    def redone(c, a):
        for i, kind, _on, home in fx:
            if kind in COLORS | fx_edge.KEYED and aim(o, i, kind) != 2:
                k = alpha_step(net, kind, i, c, img, home, size, home or o)
                c, a = color_step(net, kind, i, c, home, size, home or o), a if k is None else a * fx_plus.N(net, k)
        return c, a
    return redone


def build(o):
    from .comp import size_units
    from .fx_rough import image as rough
    from .fx_reste import leftover
    from .fx_pile import carte
    from . import eclairage
    fx, size = [s for s in full(o) if s[2]], size_units(next(iter(scenes(o)), bpy.context.scene))
    img = image_node(o)
    for slot in getattr(o, "material_slots", ()):
        m = slot.material
        nt = m.node_tree if m else None
        b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) if nt else None
        if b is None:
            continue
        clean(nt, b)
        net = Net(nt, TAG, (b.location.x - 2400, b.location.y + 900))
        e = b.inputs["Emission Color"]
        src = e.links[0].from_socket if e.is_linked else None
        if src is None:                                 # couleur posée à la main dans la matière
            rgb = net("ShaderNodeRGB")
            rgb.name = "Couleur"
            rgb.outputs[0].default_value = e.default_value
            src = rgb.outputs[0]
        out, holes = src, []
        if text_range.active(o):                        # texte animé : opacité et couleur de chaque lettre
            q = net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=text_noeuds.COL).outputs
            n = chained(net("ShaderNodeMix", {0: q["Alpha"], 6: src, 7: (0, 0, 0, 1)}, data_type="RGBA"), 6)
            out = chained(net("ShaderNodeMix", {0: 1.0, 6: n.outputs[2], 7: q["Color"]}, data_type="RGBA", blend_type="ADD"), 6).outputs[2]
            holes.append(net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=text_noeuds.A).outputs["Fac"])
            if lettres_etirees.on(o):
                holes.append(net("ShaderNodeClamp", {0: net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=lettres_etirees.RESTE).outputs["Fac"]}).outputs[0])
            if lettres_flou.on(o):
                holes.append(fx_flou.veil(net))
        pic = img if img and img.id_data == nt else None
        fine = fx_flou_image.wanted(fx, o) if pic else 0      # ces effets-là passent dans la lecture fine de l'image
        lues, net.apres = fx_dosage_images.Lectures(net, o, pic), lambda i, *a: fx_flou_image.apres(net, o, fx, i, *a)
        for rank, (i, kind, _on, home) in enumerate(fx):
            if rank < fine and (kind in fx_edge.KEYED | COLORS or fx_flou_image.soft(o, i, kind, home)):
                continue
            if kind == fx_pluie.KIND:
                out = fx_pluie.surface(net, pic, i, home, out, rank < fine, lues, fx_dosage.du_calque(net, o, i, home))
                continue
            if home is None and aim(o, i, kind) == 2:   # réservé au contour
                continue
            k, n = fx_dosage.du_calque(net, o, i, home), len(holes)
            avant, whole = lues.avant(kind, out, k, fx[rank + 1:])
            if kind in fx_plus.SURFACES:
                net.avant = before(net, fx[:rank], bool(img), size, o)
                out, left = fx_plus.SURFACES[kind](net, pic, kind, i, home, o, out)
                holes.append(left)
            else:
                holes.append(alpha_step(net, kind, i, out, bool(img), home, size, home or o))
                if kind == "rough" and pic:
                    holes.append(rough(net, pic, i, home, home or o))
                out = color_step(net, kind, i, out, home, size, home or o)
                if pic:
                    out = moves(net, lues, kind, i, home, o, out, None if whole else k, fx[:rank], holes)
            if k is not None:
                out, holes[n:] = fx_dosage.melange(net, k, avant, out, holes[n:], whole)
        moved = {f"{s[1]}{s[0]}" for s in fx if s[1] in ("effector", "cloneur")} | {f"{s[1]}{s[0]}" for s in fx if s[1] in fx_plus.FOLD and not img}
        out = touched(net, moved, out, True)
        nt.links.new(out, e)
        if any(s[1] in ("blur", "mask") for s in fx) and not img:         # les bords du flou viennent de la géométrie
            smooth = any(kind in ("blur", "mask") and fx_flou.fine(o, i, home) for i, kind, _on, home in fx)
            if smooth:
                fx_flou.seated(net)
            far = veiled(net, o, fx) if smooth else net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="ak_a").outputs["Fac"]
            holes.append(net("ShaderNodeClamp", {0: far}).outputs[0] if plume_masque.used(o) else far)
        holes += leftover(net, {s[1] for s in fx if s[1] == "echo" or s[1] == "tile" and not img} | moved)
        from .mattes_image import shade
        from .caches import live
        if live(o):
            holes.append(shade(net, o))
        from .comp_lu import holes as frame
        holes += frame(net, o)                          # une compo posée est rognée à son cadre
        if not fine:
            lues.pose()
        for soft in (h for h in holes if h is not None):
            al = b.inputs["Alpha"]
            mul = chained(net("ShaderNodeMath", {1: soft}, operation="MULTIPLY"), 0)
            net.put(mul.inputs[0], al.links[0].from_socket if al.is_linked else al.default_value)
            nt.links.new(mul.outputs[0], al)
        for i, kind, _on, _home in fx:                  # en dernier : il remplace l'image à la source, pour tous les effets d'avant
            if kind == "shift" and img and img.id_data == nt:
                fx_shift.shader(net, img, i, o)
        if fine:
            fx_flou_image.shader(net, lues, o, fx[:fine], size, color_step, COLORS)
        apply_mode(m)
    menage()
    eclairage.branche(o)
