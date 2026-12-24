"""Maillage d'image façon Rive Mesh : contour, triangles, poids, pose et élargissement comparés au moteur de l'extension After (tests/ref_maille.json, douze cas)"""
import sys, os, json, time, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np, math
from bl_ext.user_default.nemo_kit import footage, maille, maille_calque as mc
C, ICI = bpy.context, os.path.dirname(os.path.abspath(__file__))
def pire(a, b): a, b = np.asarray(a, float), np.asarray(b, float); return float(np.abs(a - b).max()) if a.shape == b.shape else 1e9
def aire(V, F): a, b, c = (V[F[:, i]] for i in range(3)); return float(np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]).sum() / 2)
def cles(F): return {tuple(sorted(t)) for t in np.asarray(F).tolist()}
def autres(V, F, R):
    """Triangles différents, sauf quand un quatrième sommet est sur le même cercle : les deux diagonales s'y valent"""
    V, a, b, n = np.asarray(V, float), cles(F), cles(R), 0
    if len(a) != len(b): return 1000 + abs(len(a) - len(b))
    for t in a - b:
        p, q, r = V[list(t)]; M = 2 * np.array([q - p, r - p]); c = np.linalg.solve(M, [q @ q - p @ p, r @ r - p @ p]); d = np.abs(np.hypot(*(V - c).T) - math.dist(p, c)); d[list(t)] = 9; n += d.min() > .001
    return n
def coins(o):
    """Écart entre la place d'un sommet et l'endroit de l'image qu'il montre"""
    me, f = o.data, mc.Frame(o); T = np.array([d.uv[:] for d in me.uv_layers["UVMap"].data]); P = f.px([me.vertices[l.vertex_index].co[:2] for l in me.loops]); return pire(T, f.uv(P))
def plie(o): C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); P = mc.Frame(o).px([v.co[:2] for v in me.vertices]); e.to_mesh_clear(); return P
def poids(o, L):
    G = {g.index: k for k, b in enumerate(L) for g in o.vertex_groups if g.name == b.name}; W = np.zeros((len(o.data.vertices), len(L)))
    for v in o.data.vertices:
        for g in v.groups: W[v.index, G[g.group]] = g.weight
    return W
for q in json.load(open(ICI + "/ref_maille.json")):
    nom = f"{q['image']} {q['reglages']}"
    try:
        compo(640, 800); o = footage.add_image(C, f"{ICI}/maille/{q['image']}.png"); t = time.time(); mc.trace(o, *q["reglages"]); t = time.time() - t
        V, F, E = mc.read(o); R = q["trace"]; e = pire(V, R["v"]); ok(f"contour {nom}", e < .001, f"{len(V)} sommets, écart {e:.5f} px, {t * 1000:.0f} ms"); ok(f"triangles du contour {nom}", autres(V, F, R["t"]) == 0, (len(F), autres(V, F, R["t"])))
        S = aire(V, F); t = time.time()
        for _ in range(q["remplir"]): mc.fill(o)
        t = time.time() - t; V, F, E = mc.read(o); n = len(q["mesh"]["v"]); ok(f"remplir {nom}", abs(len(V) / n - 1) < .2 and abs(aire(V, F) / S - 1) < 1e-5, f"{len(V)} sommets, {n} dans After, {t * 1000:.0f} ms")
        R = q["mesh"]; V = np.array(R["v"]); mc.give(o, mc.dress(o, V, maille.border(np.array(R["t"])))); _v, F, E = mc.read(o); ok(f"triangles remplis {nom}", autres(V, F, R["t"]) == 0, (len(F), autres(V, F, R["t"])))
        L = mc.add_bones(C, o, [(p, (a, b), (c, d)) for p, a, b, c, d, r in q["os"]]); e = pire(poids(o, L), q["w"]); ok(f"poids {nom}", e < .001, f"écart {e:.6f}"); e = pire(plie(o), V); ok(f"au repos {nom}", e < .001, f"écart {e:.6f} px")
        for b, s in zip(L, q["os"]): b.rotation_euler.z = -math.radians(s[5])
        e = pire(plie(o), q["pose"]); ok(f"pose {nom}", e < .01, f"écart {e:.5f} px"); u = coins(o); ok(f"image en place {nom}", u < 1e-5, u)
        avant, W = mc.read(o), poids(o, L); mc.widen(o, q["marge"]); X, Y, _ = mc.read(o); R = q["expand"]; e = pire(X, R["v"]); ok(f"élargir {nom}", e < .01, f"{len(X)} sommets, écart {e:.5f} px"); ok(f"triangles élargis {nom}", autres(X, Y, R["t"]) == 0, autres(X, Y, R["t"]))
        u = coins(o); ok(f"image en place, élargi {nom}", u < 1e-5, u); mc.widen(o, 0); ok(f"retour exact {nom}", all(pire(a, b) == 0 for a, b in zip(avant[:2], mc.read(o)[:2])) and pire(poids(o, L), W) == 0); mc.undo(o); ok(f"rectangle rendu {nom}", len(o.data.vertices) == 4 and not o.modifiers and not [x for x in bpy.data.objects if x.type == "ARMATURE"])
    except Exception: traceback.print_exc(); ok(nom, False, "exception")
