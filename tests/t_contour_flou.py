"""Un contour reste net par-dessus le flou du même calque, à chaque image : les deux ne sont plus à la même profondeur"""
import bpy, os, traceback
import numpy as np
OUT = os.environ["AK_OUT"]
def ok(n, c, d=""): print("RESULTAT", "ok   " if c else "ECHEC", n, d if not c else "")
from bl_ext.user_default.nemo_kit import comp_layer as cl, fx, fx_time, precomp
C, R, B = bpy.context, (1, 0, 0), (0, 0, 1)
def neuf(kind="RECT", nom="E"):
    bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=2, comp_name=nom, color=(0, 0, 0)); sc = C.scene
    sc.render.resolution_percentage = 20; sc.eevee.taa_render_samples = 8
    bpy.ops.nemo_kit.add_layer(kind=kind, color=(0, 0, 1)); return sc, C.object
def pose(o, kind, **v):
    i = fx.add(C, o, kind)
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    return i
def vue(sc, n="cf"):
    precomp.settle(sc); C.view_layer.update(); sc.render.filepath = f"{OUT}/{n}.png"; bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(sc.render.filepath); p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); w, h = i.size; bpy.data.images.remove(i); return p.reshape(h, w, 4)[..., :3]
def part(p, c): return int((np.abs(p - np.array(c)).max(-1) < .25).sum())
def fonds(o):
    """Hauteur de chaque flou et de chaque ombre de ce calque, comptée depuis le calque"""
    precomp.settle(C.scene); C.view_layer.update(); z = o.matrix_world.translation.z; d = C.evaluated_depsgraph_get()
    return sorted(round(q.matrix_world.translation.z - z, 6) for q in d.object_instances if q.is_instance and q.parent and q.parent.original == o and "ak_a" in q.object.data.attributes)
def groupes(o): return [m.node_group.name for m in o.modifiers if m.type == "NODES" and m.node_group and "Halo" in m.node_group.name]

def rendu():
    sc, o = neuf(); pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=40); seul = part(vue(sc, "seul"), R); pose(o, "blur", rayon=35); z = fonds(o)
    ok("le flou passe sous le contour", len(z) == 1 and -.0004 < z[0] < -1e-5, z)
    n = [part(vue(sc, f"flou{k}"), R) for k in range(4)]; ok("le contour est là à chaque image, entier", min(n) > .9 * seul > 100, (seul, n))
    pose(o, "shadow", lissage=35, distance=60, couleur=(0, 1, 0, 1)); z = fonds(o); ok("l'ombre reste sous le flou", len(z) == 2 and z[0] < z[1] - .001 < 0, z)
    n = part(vue(sc, "ombre"), R); ok("avec une ombre aussi", n > .9 * seul, (seul, n))

def seul():
    sc, o = neuf(); i = pose(o, "blur", rayon=35); ok("un flou sans contour garde son groupe et sa place", len(g := groupes(o)) == 1 and "contour" not in g[0] and fonds(o) == [0.0], (g, fonds(o)))
    s = pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=40); ok("un contour ajouté : le flou descend", "contour" in groupes(o)[0] and fonds(o)[0] < 0, groupes(o))
    fx.save(o, [q for q in fx.stack(o) if q[1] != "stroke"]); ok("contour retiré : comme avant", "contour" not in groupes(o)[0] and fonds(o) == [0.0], groupes(o))

def texte():
    sc, o = neuf("TEXT"); pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=20); a = part(vue(sc, "t0"), R); pose(o, "blur", rayon=20); b = part(vue(sc, "t1"), R)
    ok("sur un texte", b > .8 * a > 50 and max(fonds(o)) < 0, (a, b, fonds(o)))

def echo():
    sc, o = neuf(); pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=40); pose(o, "blur", rayon=20); pose(o, "echo", n=2, delai=3)
    o.keyframe_insert("location", frame=1); o.location.x += 3; o.keyframe_insert("location", frame=11); fx_time.settle(); sc.frame_set(8); C.view_layer.update()
    z, d = o.matrix_world.translation.z, C.evaluated_depsgraph_get(); q = [(round(x.matrix_world.translation.z - z, 6), "ak_a" in x.object.data.attributes) for x in d.object_instances if x.is_instance and x.parent and x.parent.original == o]
    flou, reste = sorted(a for a, b in q if b), sorted(a for a, b in q if not b)
    ok("chaque écho reste entier derrière le précédent", len(flou) == len(reste) == 3 and all(a < b for a, b in zip(flou, reste)) and all(reste[n] < flou[n + 1] for n in (0, 1)), q)

def posee():
    A, _o = neuf(nom="A"); B_, o = neuf(nom="B"); pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=60); pose(o, "blur", rayon=35)
    C.window.scene = A; bpy.data.objects.remove(_o); k = cl.place(C, B_); q = next(x for x in A.objects if x.get("ak_fx"))
    for e in (1.0, .685, .38):
        k.scale = (e,) * 3; A.frame_set(2); A.frame_set(1); z = fonds(q); n = part(vue(A, f"p{e}"), R); ok(f"dans une comp posée à {e:.0%}", z and max(z) < 0 and n > 1500 * e * e, (z, n))

for f in [globals()[n] for n in (os.environ.get("PARTIE") or "rendu,seul,texte,echo,posee").split(",")]:
    try: f()
    except Exception: print("RESULTAT ECHEC", f.__name__, traceback.format_exc())
