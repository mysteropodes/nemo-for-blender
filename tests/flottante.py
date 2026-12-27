"""Barre flottante du dessin, à la souris : boutons, réglages, poignées, traits guidés, annulation"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import math, numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, flybar as fb, strokes2d as st, tools
C = bpy.context
F = lambda: S().ak_flot
vr = lambda: G("VIEW_3D", "WINDOW")
def ecr(x, y):
    """Pixels de la compo → fenêtre"""
    with vue(): at, _k = fb.place(bpy.context)
    a, b = at((x, y)); return vr().x + a, vr().y + b
def zone(*act):
    """Milieu d'une zone de la barre"""
    for z in fb._zones.get(vr().as_pointer(), ()):
        if z[4][:len(act)] == act: return vr().x + (z[0] + z[2]) / 2, vr().y + (z[1] + z[3]) / 2
    raise KeyError(act)
def reglage(sorte, cle, signe=None):
    for z in fb._zones[vr().as_pointer()]:
        a = z[4]
        if a[0] == sorte and a[1][1] == cle and (signe is None or a[2] == signe): return vr().x + (z[0] + z[2]) / 2, vr().y + (z[1] + z[3]) / 2
    raise KeyError(cle)
def survole(k): return lambda: (ev(*[v - 3 for v in zone("tile", k)]), ev(*zone("tile", k)))
def bouton(k): return lambda: clic(*zone("tile", k))
def sur(*act): return lambda: clic(*zone(*act))
def loin(): x, y = ecr(960, 760); ev(x, y); ev(x + 4, y)          # dans la vue : plus bas, l'étagère des brosses passe par-dessus
def lay(): return bpy.context.object.data.layers.active
def dr(): return bucket.shown(lay(), S().frame_current)
def px(i, d=None): d = d or dr(); return st.plane(bpy.context.object, S())[0](st.flat(d, i))
n = lambda: len(dr().strokes)
def g(a, b, **m):
    def calc(): (x, y), (u, v) = ecr(*a), ecr(*b); return tire(x, y, u - x, v - y, **m)
    return geste(calc)
def trace(pts):
    """Un geste qui passe par ces points de la compo"""
    def calc():
        P = [ecr(*q) for q in pts]
        return [lambda: (ev(P[0][0] - 9, P[0][1]), ev(*P[0])), lambda: ev(*P[0], "LEFTMOUSE", "PRESS"), *[(lambda q=q: ev(*q)) for q in P[1:]], lambda: ev(*P[-1], "LEFTMOUSE", "RELEASE"), rien]
    return geste(calc)
def debut():
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
def calque():
    with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
def outil(k):
    def f():
        with vue(): bpy.ops.nemo_kit.tool(tool=k)
    return f
def annule(): x, y = ecr(960, 1000); clic(x, y, "Z", oskey=True); ev(x, y, "OSKEY", "RELEASE")          # la main lâche Cmd, sinon le geste suivant la garde
def pixel(nom, x, y):
    """Couleur d'une capture à un point de la fenêtre"""
    i = bpy.data.images.load(OUT + "/" + nom + ".png", check_existing=False); w, h = i.size; k = w / W().width
    a = 4 * (int(y * k) * w + int(x * k)); c = tuple(i.pixels[a:a + 3]); bpy.data.images.remove(i); return c
gris = lambda c: max(c) - min(c) < .03
M = {}
def note(k, f): return lambda: M.__setitem__(k, f())
def dit(nom, f, i=lambda: ""): return lambda: ok(nom, f(), i())
PAUSE = [rien, rien]
