"""La transparence d'un média, corrigée par quelques nœuds juste après son image, avant tous les effets. Le réglage (media_lu.py) est noté sur l'image"""
import os
from types import SimpleNamespace
import bpy
from . import legeres

CLE, NOM = "ak_alpha", "AK_media "                      # sur l'image : comment lire sa transparence ; le début du nom de nos nœuds


def image(node):
    """Le nœud de l'image, derrière un des nôtres"""
    return node.id_data.nodes.get(node["ak_de"], node) if node and node.name.startswith(NOM) else node


def freres(img):
    """Ce média et ses copies : la même vidéo est ouverte plusieurs fois dès que deux calques n'en lisent pas le même moment"""
    ou = lambda i: os.path.normpath(bpy.path.abspath(legeres.chemin(i), library=i.library))
    if not img.filepath or img.packed_file:
        return {img}
    return {img} | {i for i in bpy.data.images if i.library is None and i.filepath and not i.packed_file and i.source == img.source and ou(i) == ou(img)}


def comme(img):
    """Un média tout juste ouvert se lit comme ses copies déjà dans le projet"""
    x = next((i for i in freres(img) if i != img and CLE in i), None)
    if x and CLE not in img:
        img[CLE], img.colorspace_settings.name = x[CLE], x.colorspace_settings.name


def sorties(node):
    """→ (couleur, transparence) de l'image d'un calque, corrigées"""
    nous = {n.name[len(NOM):].partition(".")[0]: n.outputs[0] for n in node.id_data.nodes if n.name.startswith(NOM) and n.get("ak_de") == node.name}
    return nous.get("couleur", node.outputs["Color"]), nous.get("alpha", node.outputs["Alpha"])


def lue(net, t):
    """Le même média, relu par un effet ou un cache : ce qui s'emploie comme son nœud, une fois corrigé"""
    quoi, c, a = t.image.get(CLE, "DIRECTE") if t.image else "DIRECTE", t.outputs["Color"], t.outputs["Alpha"]
    if quoi == "DIRECTE":
        return t
    if quoi == "NOIR":
        k = net.math("POWER", net.math("MAXIMUM", a, .004), -2.2)
        c = net.vec("MULTIPLY", c, net.xyz(k, k, k))
    else:
        a = net.math("SUBTRACT", 1.0, a) if quoi == "INVERSE" else net.math("MULTIPLY_ADD", a, 0.0, 1.0)
    return SimpleNamespace(outputs={"Color": c, "Alpha": a})


def _enleve(nt, node):
    for n in [n for n in nt.nodes if n.name.startswith(NOM) and n.get("ak_de") == node.name]:
        for l in list(n.outputs[0].links):
            if not l.to_node.name.startswith(NOM):
                nt.links.new(node.outputs["Color" if l.from_node.bl_idname == "ShaderNodeVectorMath" else "Alpha"], l.to_socket)
        nt.nodes.remove(n)


def _met(nt, node, quoi):
    def neuf(sorte, nom, **k):
        n = nt.nodes.new(sorte)
        n.name, n["ak_de"], n.location = NOM + nom, node.name, (node.location.x + 200, node.location.y - 200)
        for a, v in k.items():
            setattr(n, a, v)
        return n
    lus = {s: [l.to_socket for l in node.outputs[s].links] for s in ("Color", "Alpha")}
    if quoi == "NOIR":                                  # fondue comme on la voit : en lumière, la part du noir est la transparence à la puissance 2,2
        p, m = neuf("ShaderNodeMath", "part", operation="POWER"), neuf("ShaderNodeVectorMath", "couleur", operation="SCALE")
        bas = neuf("ShaderNodeMath", "bas", operation="MAXIMUM")
        bas.inputs[1].default_value, p.inputs[1].default_value = .004, -2.2
        nt.links.new(node.outputs["Alpha"], bas.inputs[0])
        nt.links.new(bas.outputs[0], p.inputs[0])
        nt.links.new(node.outputs["Color"], m.inputs[0])
        nt.links.new(p.outputs[0], m.inputs["Scale"])
        sorties = {"Color": m.outputs[0]}
    else:
        a = neuf("ShaderNodeMath", "alpha", operation="MULTIPLY_ADD")
        a.inputs[1].default_value, a.inputs[2].default_value = (0, 1) if quoi == "SANS" else (-1, 1)
        nt.links.new(node.outputs["Alpha"], a.inputs[0])
        sorties = {"Alpha": a.outputs[0]}
    for s, prise in sorties.items():
        for q in lus[s]:
            nt.links.new(prise, q)


def pose(nt, node, img):
    """Remet les nœuds de ce média autour de son image"""
    _enleve(nt, node)
    if img.get(CLE, "DIRECTE") != "DIRECTE":
        _met(nt, node, img[CLE])
