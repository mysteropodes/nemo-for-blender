# « D'un bloc » : ce qu'on voit est ce qu'on rend, pour l'opacité, le flou et les étages d'une compo posée
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, folders, fx, units
T = units.T(); K = {}
def fond():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=960, height=540, fps=25, seconds=2, color=(.05, .06, .08), mode="2D")
    S().eevee.taa_render_samples = S().eevee.taa_samples = 16; ajoute("SOLID", color=(.1, .15, .3)); K["A"] = S()
    s = bpy.data.scenes.new("Duo"); comp.setup(s, 480, 280, 25, 2, (0, 0, 0), "2D", 1); W().scene = s
def contenu():
    a = ajoute("RECT", color=(1, .3, 0)); a.ak_scale_free = True; a.scale = (.4, .4, 1); b = ajoute("ELLIPSE", color=(0, .5, 1)); b.ak_scale_free = True; b.scale = (.3, .3, 1); s = S(); layers.sync_stack(s); W().scene = K["A"]
def pose():
    with vue(): K["k"] = k = cl.place(bpy.context, bpy.data.scenes["Duo"], at=(-1.5, .5)); K["q"] = cl.place(bpy.context, bpy.data.scenes["Duo"], at=(1.5, -.5))
    T.ensure_opacity(k); T.ensure_opacity(K["q"]); cl.settle(S())
def regle(**v):
    def f():
        for n, x in v.items(): K[n]["ak_opacite"] = float(x); K[n].update_tag()
        cl.settle(S())
    return f
def floute():
    with vue(): fx.add(bpy.context, K["q"], "blur")
    K["q"].update_tag(); folders.settle(S())
def ote(): fx.save(K["q"], []); K["q"].update_tag(); precomp.rebuild(K["q"])
def penche(): K["k"].rotation_euler.z = .5; K["k"].update_tag(); W().view_layer.update()
E = []
for n, f in (("bloc_plein", regle(k=100)), ("bloc_50", regle(k=50)), ("bloc_deux", regle(q=30)), ("bloc_tourne", penche), ("bloc_flou", floute), ("bloc_flou_seul", regle(k=100, q=100)), ("bloc_fin", ote)): E += [f, rien, rien, lambda n=n: compare(n), shot(n + "_vu")]
lance([fond, rien, contenu, rien, cadre, pose, rien, rien, *E], .25)
