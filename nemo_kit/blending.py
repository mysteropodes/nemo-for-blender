"""Modes de fusion et caches, directement dans la matière du calque (visibles en direct dans la vue)."""
from .fusion_modes import TABLE
from .fx_noeuds import image_node

TAG = "AK_fusion"
KEY = "ak_fusion"                                       # sur une matière ou un dossier : fondu comme dans After, par fusion.py. Sans elle, l'ancien calcul reste
OLD = {"NORMAL": 0, "MULTIPLY": 1, "SCREEN": 2, "ADD": 3}                 # numéros enregistrés dans les anciens projets : ne jamais les changer
TIPS = {"MULTIPLY": "Assombrit : le blanc disparaît", "SCREEN": "Éclaircit : le noir disparaît", "ADD": "Lumière, lueurs, flammes"}
MODES = [(q[0], q[1], TIPS.get(q[0], "")) for q in TABLE if q]
_new = iter(range(4, 100))
ITEMS = [q and (q[0], q[1], TIPS.get(q[0], ""), "NONE", OLD[q[0]] if q[0] in OLD else next(_new)) for q in TABLE]       # None : un trait dans le menu


def _find(nt, kind):
    return next((n for n in nt.nodes if n.type == kind and not n.name.startswith("AK_fx_cache")), None)


def apply_mode(m):
    if "ak_modele3d" in m:                              # celle d'un modèle 3D n'est pas faite par le kit : seul le calcul d'After la fond
        return
    nt = m.node_tree
    b, out = _find(nt, "BSDF_PRINCIPLED"), _find(nt, "OUTPUT_MATERIAL")
    if not b or not out:
        return
    for n in [n for n in nt.nodes if n.name.startswith(TAG)]:
        nt.nodes.remove(n)

    def node(t, i):
        n = nt.nodes.new(t)
        n.name, n.location = TAG, (b.location.x + 180 * i, b.location.y - 700)
        return n

    def feed(src, dst):
        """Recopie dans dst ce qui alimente src (lien ou valeur)"""
        if src.is_linked:
            nt.links.new(src.links[0].from_socket, dst)
        else:
            dst.default_value = src.default_value
    if m.ak_mode == "NORMAL" or KEY in m:
        nt.links.new(b.outputs[0], out.inputs["Surface"])
        return
    mix = node("ShaderNodeMix", 0)          # couleur dosée par l'opacité
    mix.data_type = "RGBA"
    neutral = 1.0 if m.ak_mode == "MULTIPLY" else 0.0
    feed(b.inputs["Alpha"], mix.inputs[0])
    mix.inputs[6].default_value = (neutral, neutral, neutral, 1)
    feed(b.inputs["Emission Color"], mix.inputs[7])
    clear = node("ShaderNodeBsdfTransparent", 2)
    clear.inputs[0].default_value = (1, 1, 1, 1)
    if m.ak_mode == "MULTIPLY":
        nt.links.new(mix.outputs[2], clear.inputs[0])
        nt.links.new(clear.outputs[0], out.inputs["Surface"])
        return
    if m.ak_mode == "SCREEN":
        inv = node("ShaderNodeInvert", 1)
        nt.links.new(mix.outputs[2], inv.inputs["Color"])
        nt.links.new(inv.outputs[0], clear.inputs[0])
    em, add = node("ShaderNodeEmission", 1), node("ShaderNodeAddShader", 3)
    nt.links.new(mix.outputs[2], em.inputs["Color"])
    nt.links.new(em.outputs[0], add.inputs[0])
    nt.links.new(clear.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Surface"])
