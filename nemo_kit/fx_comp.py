"""Calques d'effets : leurs effets passent sur ce qui est dessous.
Tout en haut de la pile, hors dossier, c'est toute l'image : le compositeur de la compo s'en charge, visible en direct dans la vue.
Plus bas, ou dans un dossier, fusion.py coupe la pile à leur hauteur et applique layer() à l'image de ce qui est dessous."""
import bpy
from . import fract_3d, fract_bruit, fract_cercles, fract_ensembles, fract_figures, fx_brule, fx_cassette, fx_dedans, fx_dosage, fx_echelle, fx_encre, fx_juste, fx_lentille, fx_lumieres, fx_matieres, fx_motifs, fx_optique, fx_palette, fx_papier, fx_passages, fx_pluie, fx_plis, fx_plus, fx_poussiere, fx_remue, fx_table_090, fx_tons, fx_touches, fx_trames, finesse, fx_verre, fx_volutes, tl_durees      # noqa: F401 : chacun range ses calculs dans fx_plus
from .fx_calques import CUT, NAME, adjusts, ours
from .fx_pile import prop, stack
from .net import Net
from .net_boucle import menage

SPREAD = {"blur", "glow", "aberration", "rblur", "dblur", "mosaic", "sharp", "shadow", *fx_plus.MOVED, "rvb", "vhs", "rays", "choke", "minmax", "aqua", "croise", "craie", *fx_table_090.VOISINS, "pluie"}       # ils mélangent des pixels voisins, transparence comprise
COMBIEN = "ak_calques"                                  # sur l'arbre : de combien de calques d'effets il a été fait
turn = 0                                                # change à chaque construction : les scènes d'effets de fusion.py savent qu'elles sont périmées


def value(net, o, name, k=1.0, plus=0.0):
    """Un nombre qui suit un réglage du calque"""
    n = net("ShaderNodeMath", {1: k, 2: plus}, operation="MULTIPLY_ADD")
    d = n.inputs[0].driver_add("default_value").driver
    d.type = "SUM"
    v = d.variables.new()
    v.targets[0].id, v.targets[0].data_path = o, f'["{name}"]'
    return n.outputs[0]


def present(net, o):
    """1 entre les points d'entrée et de sortie du calque, 0 ailleurs : suivi image par image, au rendu aussi"""
    tl_durees.ensure_span(o)
    n = net("ShaderNodeValue")
    d = n.outputs[0].driver_add("default_value").driver
    d.type = "SCRIPTED"
    for k, p in (("u", '["ak_duree"]'), ("a", '["ak_entree"]'), ("b", '["ak_sortie"]')):
        v = d.variables.new()
        v.name = k
        v.targets[0].id, v.targets[0].data_path = o, p
    d.expression = "1.0 if u < 0.5 or a-.5<=frame<=b+.5 else 0.0"
    return n.outputs[0]


def color(net, o, name):
    n = net("CompositorNodeCombineColor")
    for j in range(3):
        d = n.inputs[j].driver_add("default_value").driver
        d.type = "SUM"
        v = d.variables.new()
        v.targets[0].id, v.targets[0].data_path = o, f'["{name}"][{j}]'
    return n.outputs[0]


def halo(net, o, i, kind, img, v, size):
    """L'ombre ou la lueur d'une compo filmée, dessous, d'après sa silhouette"""
    low, r = img, size(v("lissage" if kind == "shadow" else "rayon"))
    if kind == "shadow":
        t, d = net.math("RADIANS", v("direction")), size(v("distance"))
        low = net("CompositorNodeTranslate", {"Image": img, "X": net.math("MULTIPLY", net.math("SINE", t), d), "Y": net.math("MULTIPLY", net.math("COSINE", t), d)}).outputs[0]
    low = net("CompositorNodeBlur", {"Image": low, "Size": net.xyz(r, r)}).outputs[0]
    a = net.math("MULTIPLY", net("CompositorNodeSeparateColor", {0: low}).outputs["Alpha"], v("opacite" if kind == "shadow" else "force", .01))
    low = net("CompositorNodeSetAlpha", {"Image": color(net, o, prop(i, "couleur")), "Alpha": net.math("MINIMUM", a, 1.0), "Type": "Apply Mask"}).outputs[0]
    return net("CompositorNodeAlphaOver", {"Background": low, "Foreground": img}).outputs[0]


def step(net, o, i, kind, img, scene, px=None):
    """px : pixels de l'image par pixel de la compo"""
    v = lambda k, *a: value(net, o, prop(i, k), *a)
    size = lambda x: x if px is None else net.math("MULTIPLY", x, px)
    big = max(scene.render.resolution_x, scene.render.resolution_y)
    if kind == "blur":
        r = size(v("rayon"))
        return net("CompositorNodeBlur", {"Image": img, "Size": net.xyz(r, r)}).outputs[0]
    if kind in {"shadow", "glow"} and "ak_ctl" in o:
        return halo(net, o, i, kind, img, v, size)
    if kind == "fill":
        return net.mix(v("opacite", .01), img, color(net, o, prop(i, "couleur")))
    if kind == "glow":
        n = net("CompositorNodeGlare", {"Image": img, "Threshold": v("seuil", .01), "Strength": v("force", .01), "Size": net.math("MINIMUM", v("rayon", 4.0 / big), 1.0)})
        n.inputs["Type"].default_value = "Bloom"
        return n.outputs[0]
    if kind == "curves":
        from . import curves
        return net.mix(v("total", .01), img, curves.group(net, o, i, img))
    if kind == "levels":
        from .fx_color import levels
        return levels(net, img, v)[0].outputs[2]
    if kind in ("expo", "postcol", "seuil", "tri"):
        from .fx_plus import simple
        return simple(net, kind, img, v, lambda k: color(net, o, prop(i, k)))
    if kind in fx_plus.TONE | fx_plus.LIGHT | fx_plus.MOVED | fx_plus.ONLY:
        return fx_plus.step(net, o, i, kind, img, scene, v, lambda k: color(net, o, prop(i, k)), size)
    if kind == "choke":
        from .fx_edge import step as edge
        return edge(net, img, v, size, scene)
    if kind == "lut":
        from . import fx_lut
        pic = fx_lut.table(o, i)
        return net.mix(v("total", .01), img, fx_lut.comp(net, pic, img)) if pic else img
    if kind == "sharp":
        n = net("CompositorNodeFilter", {"Image": img, "Fac": v("total", .01)})
        n.inputs["Type"].default_value = "Diamond Sharpen"
        return n.outputs[0]
    if kind == "rblur":
        w, h = scene.render.resolution_x, scene.render.resolution_y
        c = net("ShaderNodeCombineXYZ", {0: v("x", 1 / w, .5), 1: v("y", -1 / h, .5)}).outputs[0]
        half = [net("CompositorNodeDBlur", {"Image": img, "Samples": 32, "Center": c, "Scale": v("zoom", .01, 1.0), "Rotation": v("rot", k * .0174533), "Amount": 0.0}).outputs[0] for k in (.5, -.5)]     # autant d'un côté que de l'autre
        return net("CompositorNodeAlphaOver", {"Background": img, "Foreground": net.mix(.5, *half)}).outputs[0]
    if kind == "mosaic":
        n = net("CompositorNodePixelate", {0: img})
        net.put(n.inputs[1], net.math("MAXIMUM", net.math("ADD", size(net.math("DIVIDE", float(scene.render.resolution_x), net.math("MAXIMUM", v("h"), 1.0))), .01), 1.0))      # 15,9999 tomberait à 15
        return n.outputs[0]
    if kind == "dblur":
        n = net("CompositorNodeDBlur", {"Image": img, "Samples": 32, "Scale": 1.0, "Rotation": 0.0, "Amount": v("rayon", 1 / scene.render.resolution_x), "Direction": net.math("RADIANS", v("angle", -1.0, 90.0))})
        return net("CompositorNodeAlphaOver", {"Background": img, "Foreground": n.outputs[0]}).outputs[0]     # au bord du cadre, le flou va chercher du vide
    if kind == "hue":
        return net("CompositorNodeHueSat", {"Image": img, "Hue": net.math("FRACT", v("teinte", 1 / 360, .5)), "Saturation": v("sat", .01, 1.0), "Value": v("lum", .01, 1.0)}).outputs[0]
    if kind == "bright" and fx_juste.est(o, i):
        return fx_juste.contraste(net, img, v("lum", .01), v("con", .01))
    if kind == "bright":
        return net("CompositorNodeBrightContrast", {"Image": img, "Brightness": v("lum", .01), "Contrast": v("con", .01)}).outputs[0]
    if kind == "tint":
        grey = net("CompositorNodeRGBToBW", {0: img}).outputs[0]
        return net.mix(v("total", .01), img, net.mix(grey, color(net, o, prop(i, "noir")), color(net, o, prop(i, "blanc"))))
    if kind == "invert":
        return net.mix(v("total", .01), img, net("CompositorNodeInvert", {"Color": img}).outputs[0])
    if kind == "aberration":
        return net("CompositorNodeLensdist", {"Image": img, "Dispersion": v("quantite", .002)}).outputs[0]
    uv = net("CompositorNodeImageCoordinates", {0: img}).outputs
    if kind == "vignette":
        d = net.vec("LENGTH", net.vec("SUBTRACT", uv["Normalized"], (.5, .5, 0)))
        edge = v("taille", .01)
        dark = net("ShaderNodeMapRange", {0: d, 1: net.math("MULTIPLY", edge, net.math("SUBTRACT", 1.0, v("douceur", .0095))), 2: edge}, interpolation_type="SMOOTHSTEP").outputs[0]
        return net.mix(net.math("MULTIPLY", dark, v("quantite", .01)), img, (0, 0, 0, 1))
    if kind == "grain":
        t = net.math("MULTIPLY", net("CompositorNodeSceneTime").outputs["Frame"], 1.37)
        n = net("ShaderNodeTexWhiteNoise", {"Vector": uv["Pixel"], "W": t}, noise_dimensions="4D").outputs["Value"]
        g = net.math("MULTIPLY", net.math("SUBTRACT", n, .5), v("quantite", .003))
        c = net("CompositorNodeCombineColor", {0: g, 1: g, 2: g}).outputs[0]
        return net.mix(1.0, img, c, "ADD")
    return img


def layer(net, o, fx, img, scene, apart=False, px=None, fond=False):
    """L'image, passée par les effets d'un calque : son opacité, son œil, son entrée et sa sortie. apart : l'image a des trous, un effet de couleur ne doit pas les remplir ; fond : celui de la compo y est déjà peint"""
    before, net.apart, net.scene = img, apart and not fond, scene
    if px is None and any(k in SPREAD for _i, k, _on in fx):
        px = fx_echelle.pixels(net, img, scene)
    for i, kind, _on in fx:
        avant = img
        if (apart or kind == "bright" and fx_juste.est(o, i)) and kind not in SPREAD:
            a = net("CompositorNodeSeparateColor", {0: img}).outputs["Alpha"]
            full = net("CompositorNodeSetAlpha", {"Image": net("CompositorNodePremulKey", {"Image": img, "Type": "To Straight"}).outputs[0], "Alpha": 1.0, "Type": "Replace Alpha"}).outputs[0]
            img = net("CompositorNodeSetAlpha", {"Image": step(net, o, i, kind, full, scene, px), "Alpha": a, "Type": "Apply Mask"}).outputs[0]
        else:
            img = step(net, o, i, kind, img, scene, px)
        img = fx_dosage.image(net, o, i, scene, avant, img, lambda name: value(net, o, name))
    if "ak_ctl" in o:                                   # un bloc : son opacité vient après, sur l'image entière
        return img
    shown = value(net, o, "ak_vis")
    if hasattr(o, "ak_duree"):
        shown = net.math("MULTIPLY", shown, present(net, o))
    return net.mix(net.math("MULTIPLY", shown, value(net, o, "ak_opacite", .01)), before, img)


def late(scene):
    """Un calque d'effets est-il passé sous un autre, ou remonté, depuis la dernière construction ?"""
    from . import fusion_ordre
    return perdu(scene) or scene.get(CUT, "") != "\n".join(o.name for o in fusion_ordre.cuts(scene))


def _compte(scene, away):
    return sum(any(s[2] for s in stack(o)) for o in adjusts(scene) if o.name not in away)


def perdu(scene):
    """Un calque d'effets a-t-il été supprimé depuis ? Ses nœuds ne lisent plus que des zéros, et certains changent alors l'image"""
    g = scene.compositing_node_group
    return g is not None and g.get(COMBIEN, 0) > _compte(scene, scene.get(CUT, "").split("\n"))


def build(scene, apart=None):
    """apart : laisser à fusion.py les calques d'effets qui coupent la pile. La vue de Blender 5.2 ne sait pas le faire"""
    if scene.compositing_node_group and not ours(scene):
        return False                                    # composite fait à la main : on n'y touche pas
    global turn
    from . import fusion_ordre
    turn += 1
    apart = fusion_ordre.LIVE if apart is None else apart
    away = fusion_ordre.cuts(scene) if apart else []          # ceux-là, fusion.py s'en occupe
    if away or CUT in scene:
        scene[CUT] = "\n".join(o.name for o in away)
    layers = [(o, [s for s in stack(o) if s[2]]) for o in adjusts(scene) if o not in away]
    if not any(s for _o, s in layers):
        if ours(scene):
            g = scene.compositing_node_group
            scene.compositing_node_group = None
            bpy.data.node_groups.remove(g)
            menage()
        return True
    g = scene.compositing_node_group
    if g is None:
        g = bpy.data.node_groups.new(NAME, "CompositorNodeTree")
        g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        scene.compositing_node_group = g
    g[COMBIEN] = sum(bool(s) for _o, s in layers)
    if g.animation_data:
        g.animation_data_clear()
    g.nodes.clear()
    net, juste = Net(g), finesse.juste(scene)           # juste : sur un fond transparent, la transparence ne compte qu'une fois
    rl = net("CompositorNodeRLayers")
    if hasattr(rl, "scene"):
        rl.scene = scene
    img = rl.outputs["Image"]
    alpha = rl.outputs["Alpha"]
    for o, fx in layers:
        if not fx:
            continue
        img = layer(net, o, fx, img, scene, juste, fond=True)
    keep = any(k in {"blur", "glow", "aberration", "rblur", "rays", "choke", "minmax", "rvb", "vhs", "croise", "craie", "pluie", *fx_table_090.VOISINS, *fx_plus.MOVED} for _o, f in layers for _i, k, _n in f)
    if not keep:                                        # couleur seule : la transparence d'origine reste intacte
        img = net("CompositorNodeSetAlpha", {"Image": img, "Alpha": alpha, "Type": "Replace Alpha" if juste else "Apply Mask"}).outputs[0]
    net("NodeGroupOutput", {0: img})
    menage()
    scene.render.use_compositing = True
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D" and w.scene == scene:
                a.spaces.active.shading.use_compositor = "CAMERA"
                from . import vue_tournee
                w.screen.pop(vue_tournee.HIDDEN, None)
                vue_tournee.settle(a, scene)
    return True


def visibility(o, on):
    """Un calque d'effets masqué, ou hors de ses points d'entrée et de sortie, n'agit plus."""
    v = 1.0 if on else 0.0
    if o.get("ak_vis") != v:
        o["ak_vis"] = v
        o.update_tag()
