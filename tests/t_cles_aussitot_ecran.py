"""Un script pose un effet sur un objet de la scène 3D et l'anime dans le même instant : la vue suit les clés"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx, fx_pile

D, N, V = bpy.data, bpy.ops.nemo_kit, {}
EFFETS = {"Un": ("dissout", "fin"), "Deux": ("dissout", "bord"), "Trois": ("lisere", "force"), "Quatre": ("torsion", "angle")}


def monte():
    s = D.scenes.new("Plateau")
    for i, n in enumerate(EFFETS):
        me = D.meshes.new(n); me.from_pydata([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        me.materials.append(D.materials.new(n)); o = D.objects.new(n, me); o.location.x = i * 3 - 4.5; s.collection.objects.link(o)
    c = D.objects.new("Oeil", D.cameras.new("Oeil")); c.location, c.rotation_euler = (0, -16, 0), (1.5708, 0, 0); s.collection.objects.link(c); s.camera = c
    l = D.objects.new("Cle", D.lights.new("Cle", "SUN")); l.rotation_euler = (.9, .3, 0); s.collection.objects.link(l)
    with vue(): N.project_add(key="C:Plateau")


def anime():
    for n, (k, p) in EFFETS.items():
        o = O(n)
        with vue(): i = fx.add(bpy.context, o, k)
        for f, v in ((0, 0.0), (40, 100.0)):
            o[fx_pile.prop(i, p)] = v; o.keyframe_insert(f'["{fx_pile.prop(i, p)}"]', frame=f)


def vu(f):
    def g():
        dg = W().view_layer.depsgraph
        for n, (k, p) in EFFETS.items():
            o = O(n); q = fx_pile.prop(fx_pile.stack(o)[-1][0], p)
            L = [round(x.object.get(q, -1), 1) for x in dg.object_instances if x.object.original == o]
            ok(f"image {f} : {n} {k} suit ses clés dans la vue", L and all(abs(v - f * 2.5) < 3 for v in L), (L, o[q]))
        shot(f"i{f}")()
    return g


a = [rien] * 6
deroule([esc, monte, *a, *a, lambda: S().frame_set(0), rien, anime, *a, *a, lambda: S().frame_set(20), *a, vu(20), lambda: S().frame_set(40), *a, vu(40)])
