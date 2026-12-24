"""L'aperçu en mémoire dans Animation 2D : il se remplit pinceau en main, retoucher un dessin ne refait que ses images, et l'image gardée est celle de la lecture. PARTIE=1/2 : dessins, 2/2 : vie"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import anim2d, units
N, PART = 24, os.environ.get("PARTIE") or "1/2"; F = list(range(0, N, 2)); D = lambda: C["o"]
def ligne(dr, y, c, r=.25):
    n = 12; dr.add_strokes([n]); s = dr.strokes[-1]
    for i, p in enumerate(s.points): p.position = (-6 + 12 * i / (n - 1), y, 0); p.radius = r; p.opacity = 1; p.vertex_color = (*c, 1)
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9; compo(n=N); ajoute("GRADIENT", "Fond", color=(.1, .2, .5))
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
def calque():
    with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
def poser():
    o = C["o"] = bpy.context.object; bpy.ops.object.mode_set(mode="OBJECT"); L = o.data.layers[0]
    for f in [q.frame_number for q in L.frames]: L.frames.remove(f)
    for f, y in ((0, 3), (8, 0), (16, -3)): ligne(L.frames.new(f).drawing, y, (1, .2 + f / 30, .1))
    o.data.update_tag(); S().ak_onion = True; S().frame_set(3); recadre()
def peint(): bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); anim2d.sync()
def pret():
    calme(); p = AG.plan(S()); ok("pinceau en main, la compo se garde", bool(p), bpy.context.mode)
    if not p: return
    ok("trois dessins, trois images à faire", len(set(p[1].values())) == 3, len(set(p[1].values()))); n = remplis(F=F); ok("rempli", n == N and bonnes(AG.plan(S())) == N, (n, len(AG.RESERVE)))
    C["brut"] = o_brut(); ok("on dessine toujours sur les traits bruts", C["brut"]); ok("les pelures restent visibles pendant le remplissage", AG.couverture() is None)
def o_brut(): m = D().modifiers.get("Encre"); return m is None or not m.show_viewport
def fr(f): return next(q for q in D().data.layers[0].frames if q.frame_number == f).drawing
def cas(q, f, garde):
    def va(): f(); D().data.update_tag(); AG.geste(); S().view_layers[0].update()
    def juge():
        b = verdict(q, F); ok("garde ce qui n'a pas changé, " + q, b is not None and garde[0] <= b <= garde[1], (b, garde)); remplis(F=F)
    return [va, rien, rien, calme, rien, juge]
def retouche():
    for p in fr(8).strokes[0].points: p.position.y += 1
def ajoute_trait(): ligne(fr(16), 1.5, (.1, 1, .3))
def decale(): L = D().data.layers[0]; L.frames.move(8, 12)
def pelure(): S().ak_onion = not S().ak_onion; anim2d.sync()
def choisit(): bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.grease_pencil.select_all(action="SELECT")
def bouge_calque(): D().location.x += .7
def opacite(): D().data.layers[0].opacity = .5
def deuxieme(): L = D().data.layers.new("Dessus"); ligne(L.frames.new(4).drawing, 4, (.2, .3, 1)); ligne(L.frames.new(20).drawing, -4, (.2, .3, 1))
def bute():
    m = D().modifiers.new("Heure", "GREASE_PENCIL_TIME"); m.mode = "FIX"; m.offset = 16
def revient(): D().modifiers.remove(D().modifiers["Heure"])
def onglet():
    bpy.ops.object.mode_set(mode="OBJECT")
def lit(): peint(); C["t"] = time.perf_counter(); AL.joue(bpy.context)
def lisait(): ok("Lire part du pinceau, par l'aperçu", AL.en_lecture() and bpy.context.mode == "PAINT_GREASE_PENCIL", bpy.context.mode)
def fini():
    d = AL.dernier; ok("la lecture tourne, puis rend le pinceau", not AL.en_lecture() and d["montrees"] > 5 and bpy.context.mode == "PAINT_GREASE_PENCIL" and o_brut(), d)
def seul(): AG.vide(); AG.REPOS = .3
def vus(): ok("se remplit seul, pinceau en main", len(AG.pretes(S())) == N, len(AG.pretes(S()))); AG.REPOS = 1e9
fin = [*[rien] * 2]
Q1 = [*cas("un dessin déplacé", retouche, (16, 16)), *cas("un trait ajouté", ajoute_trait, (16, 16)), *cas("un dessin commence plus tard", decale, (N, N)), *cas("pelure coupée", pelure, (N, N)), *cas("pelure remise", pelure, (N, N)), *cas("traits choisis en édition", choisit, (0, N)), *cas("retour au pinceau", peint, (N, N)), *cas("un second sous-calque", deuxieme, (0, 4))]
Q2 = [*cas("le calque se déplace", bouge_calque, (0, 0)), *cas("opacité du sous-calque", opacite, (0, 0)), *cas("effet qui choisit le dessin", bute, (0, 8)), *cas("un dessin caché par l'effet, retouché", retouche, (0, N)), *cas("effet ôté", revient, (0, N)), *cas("pinceau posé", onglet, (0, N)), *cas("pinceau repris", peint, (N, N)),
      lit, rien, rien, rien, lisait, *[rien] * 6, AL.arrete, rien, rien, rien, fini, seul, quand(lambda: len(AG.pretes(S())) == N, 1, 40 if not logiciel() else 200), vus, shot("rempli")]
lance([monte, *fin, calque, *fin, poser, *fin, peint, *fin, pret, shot("pret"), *(Q1 if PART[0] == "1" else Q2)], .15)
