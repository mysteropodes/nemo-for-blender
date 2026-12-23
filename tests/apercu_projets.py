"""Trois projets pour l'aperçu en mémoire : simple, 50 calques avec effets et modes de fusion, formes et texte lourds. Fabriqués ici, rien n'est lu sur le disque."""
from ecran import *
import math, random
from bl_ext.user_default.nemo_kit import fx, layers, exprs, folders, precomp, paint, source_text
def ajoute(kind, nom=None, x=0, y=0, s=1, **k):
    with vue(): bpy.ops.nemo_kit.add_layer(kind=kind, **k)
    o = bpy.context.object; o.name = nom or o.name; o.location.x, o.location.y = x, y; o.scale = (s, s, 1); return o
def bouge(o, p, *K):
    for f, v in K: setattr(o, p, v); o.keyframe_insert(p, frame=f)
def opa(o, *K):
    T.prepare_opacity(o)
    for f, v in K: o["ak_opacite"] = float(v); o.keyframe_insert('["ak_opacite"]', frame=f)
def plage(o, a, b): o.ak_entree, o.ak_sortie, o.ak_duree = a, b, True; return o
def effet(o, k, **v):
    with vue(): i = fx.add(bpy.context, o, k)
    for q in fx.FX[k][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    return i
def compo(w=1920, h=1080, fps=25, n=100, color=(.05, .06, .08), mode="2D"):
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=w, height=h, fps=fps, seconds=n / fps, color=color, mode=mode)
def simple(n=100):
    compo(n=n); ajoute("SOLID", "Fond", color=(.1, .12, .3))
    a = ajoute("RECT", "Carré", color=(.9, .3, .1), s=.4); bouge(a, "location", (0, (-5, 0, 0)), (40, (5, 1, 0)), (n - 1, (5, 1, 0)))
    b = ajoute("ELLIPSE", "Rond", color=(.1, .8, .5), s=.3); bouge(b, "rotation_euler", (0, (0, 0, 0)), (60, (0, 0, 3))); opa(b, (0, 0), (20, 100))
    t = ajoute("TEXT", "Titre", y=2); bouge(t, "location", (10, (0, 7, 0)), (30, (0, 2, 0)))
    c = ajoute("RECT", "Tard", color=(1, 1, 0), x=-6, y=-3, s=.2); plage(c, 80, n - 1)
def lourd(n=100, k=50):
    compo(n=n); random.seed(4); ajoute("GRADIENT", "Fond", color=(.1, .2, .6)); E = ("blur", "shadow", "glow", "tint", "hue", None, None); M = ("MULTIPLY", "SCREEN", "OVERLAY")
    for i in range(k - 2):
        o = ajoute(("RECT", "ELLIPSE", "TEXT")[i % 3], f"L{i}", color=(random.random(), random.random(), random.random()), s=.12 + .2 * random.random()); x, y = random.uniform(-8, 8), random.uniform(-4, 4)
        bouge(o, "location", (0, (x, y, 0)), (50, (-x, y * .5, 0)), (n - 1, (x, -y, 0))); bouge(o, "rotation_euler", (0, (0, 0, 0)), (n, (0, 0, random.uniform(-4, 4))))
        if E[i % 7]: effet(o, E[i % 7])
        if i % 12 == 5: o.active_material.ak_mode = M[(i // 12) % 3]
    effet(ajoute("ADJUST", "Réglage"), "vignette")
def formes(n=100):
    compo(n=n); ajoute("SOLID", "Fond", color=(.02, .02, .05)); random.seed(2)
    for i in range(12):
        t = ajoute("TEXT", f"Texte {i}", y=4 - i * .72, s=.35); t.data.body = "Nemo Kit fait bouger les lettres une par une " * 3; bouge(t, "location", (0, (-1, 4 - i * .72, 0)), (n - 1, (1, 4 - i * .72, 0)))
        j = effet(t, "texte"); q = fx.prop(j, "t_debut"); t[q] = 0.0; t.keyframe_insert(f'["{q}"]', frame=0); t[q] = 100.0; t.keyframe_insert(f'["{q}"]', frame=n - 1)
    for i in range(20):
        o = ajoute("ELLIPSE", f"Forme {i}", color=(1, i / 20, .2), s=.15); o.location = (random.uniform(-8, 8), random.uniform(-4, 4), 0); effet(o, "stroke"); j = effet(o, "trim"); q = fx.prop(j, "fin"); o[q] = 0.0; o.keyframe_insert(f'["{q}"]', frame=0); o[q] = 100.0; o.keyframe_insert(f'["{q}"]', frame=60); bouge(o, "rotation_euler", (0, (0, 0, 0)), (n, (0, 0, 2)))
PROJETS = {"simple": simple, "lourd": lourd, "formes": formes}
