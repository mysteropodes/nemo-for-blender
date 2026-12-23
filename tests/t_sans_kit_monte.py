"""Étape 1 sur 3 de sans_kit_vue.sh : avec le kit et sa fenêtre, monte chaque cas, le rend et l'enregistre"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
D = os.environ["AK_SK"] + "/"; Q = []; veut = [n for n in os.environ.get("PARTIE", "").split(",") if n]
def prepare():
    global K
    with vue(): import sans_kit_cas as K
    for n in K.CAS:
        if not veut or n in veut: Q.append(n)
    Q0[:0] = [g for n in Q for g in (lambda n=n: monte(n), rien, lambda n=n: rend(n), rien, rien, lambda n=n: garde(n), rien)] + [lambda: print("CAS", " ".join(Q))]
def monte(n):
    with vue(): K.monte(n)
    A("VIEW_3D").spaces.active.region_3d.view_perspective = "CAMERA"
def rend(n):
    s = S()
    for f in K.F: s.frame_set(f); s.render.filepath = f"{D}{n}_kit_{f}.png"; bpy.ops.render.render(write_still=True)
    s.frame_set(K.F[0]); print("VUE", n, A("VIEW_3D").spaces.active.region_3d.view_perspective)
def vue_apres():
    t = time.time()
    with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
    return time.time() - t
def garde(n):
    t = time.time(); p = f"{D}{n}.blend"
    with bpy.context.temp_override(window=W()): bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    d = time.time() - t; print("POIDS", n, round(d, 2), "s", os.path.getsize(p) // 1024, "ko", "puis vue", round(vue_apres(), 2), "s", "avertissement" if bpy.app.autoexec_fail else "", flush=True)
Q0 = [prepare]
lance(Q0, .3)
