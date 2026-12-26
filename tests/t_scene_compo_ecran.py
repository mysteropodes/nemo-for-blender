"""Ouvrir une compo par la liste des scènes, sans quitter l'espace « Scène 3D » : la liste reste là, et le bouton « Scène 3D » ramène la scène et la barre de Blender"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import headers, reperes
class Note:
    """Une mise en page qui note ce qu'on y pose"""
    def __init__(self, L): self.L = L
    def __getattr__(self, n): return lambda *a, **k: self.L.append((n, a, k)) or Note(self.L)
class Droite: alignment = "RIGHT"
def liste():
    """La barre du haut, à droite, montre-t-elle la liste des scènes ?"""
    c, L = bpy.context, []
    class Faux: region, window, workspace, scene, preferences, window_manager = Droite, W(), W().workspace, W().scene, c.preferences, c.window_manager
    class Barre: layout = Note(L)
    if not headers.on(Faux): return "Blender"
    headers.topbar(Barre, Faux); return any(n == "template_ID" and a[1] == "scene" for n, a, _k in L)
def espace(n):
    def f():
        with vue(): bpy.ops.nemo_kit.open_space(name=n)
    return f
def scene(n): return lambda: setattr(W(), "scene", bpy.data.scenes[n])
compo = lambda: next(s.name for s in bpy.data.scenes if reperes.in_comp(s)); trois = lambda: next(s.name for s in bpy.data.scenes if not reperes.in_comp(s))
TROIS = reperes.space3d().name                         # « Layout », sauf en chinois
att = [rien] * 5; Q = [esc, esc, lambda: R.update(c=compo(), t=trois()), lambda: ok("dans l'espace Motion, pas de liste des scènes", liste() is False, liste()), espace(TROIS), *att, lambda: scene(R["t"])(), *att, lambda: ok("scène 3D : la barre est celle de Blender", liste() == "Blender" and W().workspace.name == TROIS, liste()), shot("scene_3d"),
     lambda: scene(R["c"])(), *att, lambda: ok("compo ouverte là par la liste : la liste reste", liste() is True and W().workspace.name == TROIS, (liste(), W().workspace.name)), shot("scene_compo"),
     espace(TROIS), *att, lambda: ok("« Scène 3D » ramène la scène, et la barre de Blender avec elle", W().scene.name == R["t"] and liste() == "Blender" and W().workspace.name == TROIS, (W().scene.name, liste())), shot("scene_revenue"),
     espace("Motion"), *att, lambda: ok("l'espace Motion retrouve sa compo", reperes.in_comp(W().scene), W().scene.name)]
deroule(Q)
