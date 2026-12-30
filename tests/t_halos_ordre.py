"""Plusieurs ombres et lueurs sur un même calque : chacune à sa profondeur, sinon Blender dessine l'une ou l'autre en dernier, au hasard d'un lancement à l'autre. De bas en haut : les ombres dans l'ordre de la liste, puis les lueurs"""
import bpy, os, sys, numpy as np; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import fx, fx_pile
C, W, H = bpy.context, 480, 270
def calque(kind, *E):
    compo(W, H); sc.frame_set(1); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind=kind, color=(0, 0, 0)); o = C.object
    if kind == "TEXT": o.data.body, o.data.size, o.data.align_x = "Bonjour", 1, "CENTER"
    else: o.scale = (.4, .4, 1)
    for k, c, P in E:
        i = fx.add(C, o, k); o[fx_pile.prop(i, "couleur")] = (*c, 1.0)
        for q, v in P.items(): o[fx_pile.prop(i, q)] = v
    fx.rebuild(o); C.view_layer.update(); return o
def plans(o):
    """La profondeur du plan où Blender range chaque halo, par matière"""
    out = {}
    for i in C.evaluated_depsgraph_get().object_instances:
        if i.is_instance and i.parent and i.parent.original == o and i.object.type == "MESH":
            m = [s.material.name for s in i.object.material_slots if s.material and s.material.name.startswith("AK ")]
            if m: out[m[-1].split(" v")[0]] = round(i.matrix_world.translation.z, 5)
    return out
rangs = lambda o: [m.node_group.name.split("(rang ")[1][:-1] if "(rang " in m.node_group.name else "" for m in o.modifiers if m.type == "NODES" and m.node_group and "Halo" in m.node_group.name]
ROUGE, BLEU, VERT = ("shadow", (1, 0, 0), {"opacite": 100.0, "distance": 60.0, "direction": 90.0, "lissage": 0.0}), ("shadow", (0, 0, 1), {"opacite": 100.0, "distance": 40.0, "direction": 90.0, "lissage": 0.0}), ("glow", (0, 1, 0), {"rayon": 60.0})
for kind in ("ELLIPSE", "TEXT"):
    for E in ((ROUGE,), (VERT,)): o = calque(kind, *E); ok(f"{kind} : seul, un halo garde son groupe et sa place", rangs(o) == [""] and list(plans(o).values()) == [round(o.matrix_world.translation.z - .003, 5)], (rangs(o), plans(o), o.matrix_world.translation.z))
    for nom, E in (("lueur posée en dernier", (ROUGE, BLEU, VERT)), ("lueur posée en premier", (VERT, ROUGE, BLEU))):
        o = calque(kind, *E); P = plans(o); Z = [P[k] for k in sorted(P, key=lambda k: ("Lueur" in k, int(k.split()[-1])))]
        ok(f"{kind}, {nom} : ombres dans l'ordre, puis la lueur", len(Z) == 3 and Z[0] < Z[1] < Z[2] < o.matrix_world.translation.z, P)
    o = calque(kind, ROUGE, BLEU); rendu("ombres", 8); i = bpy.data.images.load(sc.render.filepath, check_existing=False); a = np.empty(W * H * 4, np.float32); i.pixels.foreach_get(a); a = a.reshape(H, W, 4)
    r, b = (a[..., 0] > .5).sum(), (a[..., 2] > .5).sum(); ok(f"{kind} : la seconde ombre couvre la première", b > r * 1.5 and r > 50, (int(r), int(b)))
print("FIN")
