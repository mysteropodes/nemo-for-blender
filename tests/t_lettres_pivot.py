"""Animateurs Rotation et Échelle : chaque lettre tourne et grandit sur elle-même, à sa place, comme dans After"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import fx, text_range as tr, text_prets
C, A = bpy.context, bpy.ops.nemo_kit
compo(480, 270)
def cadres(o):
    C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); co = np.array([v.co[:2] for v in me.vertices]); w = np.zeros(len(me.vertices)); a = me.attributes["ak_l0"]
    d = np.zeros(len(a.data)); a.data.foreach_get("value", d)
    if a.domain == "FACE":
        for p in me.polygons:
            for v in p.vertices: w[v] = d[p.index]
    else: w = d
    r = [(co[w == i].min(0), co[w == i].max(0)) for i in sorted(set(w.astype(int)))]; e.to_mesh_clear(); return r
mil = lambda L: [(a + b) / 2 for a, b in L]
taille = lambda L: [b - a for a, b in L]
for cote in ("LEFT", "CENTER", "RIGHT"):
    A.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body, o.data.size, o.data.align_x = "HNOH\nXI", .4, cote
    i = fx.add(C, o, "texte"); text_prets.set_use(o, i, ["t_rot", "t_ech"])
    for k, v in (("t_debut", 0), ("t_fin", 100), ("t_forme", 0), ("t_rot", 0), ("t_ech", 100)):
        if k in tr.SPEC: fx.set_param(o, i, tr.SPEC[k], float(v))
    fx.rebuild(o); base = cadres(o)
    fx.set_param(o, i, tr.SPEC["t_rot"], 180.0); L = cadres(o); e = max(np.abs(a - b).max() for a, b in zip(mil(base), mil(L)))
    ok(f"{cote} : rotation 180, chaque lettre reste a sa place", len(L) == len(base) == 6 and e < .02, round(float(e), 4))
    fx.set_param(o, i, tr.SPEC["t_rot"], 90.0); L = cadres(o); ok(f"{cote} : rotation 90, largeur et hauteur echangees", max(np.abs(a - b[::-1]).max() for a, b in zip(taille(base), taille(L))) < .01)
    fx.set_param(o, i, tr.SPEC["t_rot"], 0.0); fx.set_param(o, i, tr.SPEC["t_ech"], 50.0); L = cadres(o); e = max(np.abs(a - b).max() for a, b in zip(mil(base), mil(L)))
    ok(f"{cote} : echelle 50, chaque lettre retrecit sur place", e < .02 and max(np.abs(a / 2 - b).max() for a, b in zip(taille(base), taille(L))) < .01, round(float(e), 4))
