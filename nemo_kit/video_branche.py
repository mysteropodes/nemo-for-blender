"""Brancher la vidéo d'un calque et ses copies sur le temps"""
import bpy
from .fx_noeuds import image_node
from .temps_video import adopt, wire


def own(o):
    """Un calque dupliqué ou scindé partage la vidéo de l'autre ; pour lire un autre moment, il lui faut la sienne"""
    for s in o.material_slots:
        if s.material and s.material.node_tree and any(n.type == "TEX_IMAGE" and n.image and not n.name.startswith("AK_cache") for n in s.material.node_tree.nodes):
            if s.material.users > 1:
                s.material = s.material.copy()
            n = next(n for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not n.name.startswith("AK_cache"))
            if any(m != s.material and m.node_tree and any(x.type == "TEX_IMAGE" and x.image == n.image and not x.name.startswith("AK_cache") for x in m.node_tree.nodes) for m in bpy.data.materials if m.users):
                n.image = n.image.copy()
            return


def bind(o, scene=None):
    """Branche la vidéo du calque, et ses copies dans les masques"""
    scene = scene or bpy.context.scene
    adopt(o, scene)
    o.update_tag()                                      # un calque caché derrière son masque ne serait pas relu
    own(o)
    wire(scene, o, image_node(o))
    main = image_node(o)
    for n in [n for n in main.id_data.nodes if n.name.startswith("AK_fx_cache_soi")]:      # un effet qui relit la vidéo, au même moment
        n.image = main.image
        wire(scene, o, n)
    from . import fx_shift
    fx_shift.wire(o, scene, main)
    for m in bpy.data.materials:
        nt = m.node_tree
        c, t = (nt.nodes.get("AK_cache_coord"), nt.nodes.get("AK_cache_image")) if nt else (None, None)
        if c and t and c.object == o:
            t.image = image_node(o).image
            wire(scene, o, t)
