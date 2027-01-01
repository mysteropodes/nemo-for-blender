"""Avec fenêtre : tirer la tête de lecture à la souris au-delà du début de la compo. Elle s'y arrête, puis repart dans l'autre sens ; avec Maj aussi ; la préférence de Blender lève la butée"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
att, V = (rien,) * 3, {}
E = bpy.context.preferences.edit
def cree():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
    E.use_negative_frames = False; S().frame_start = 10; S().frame_set(40); T.redraw()
def ou(f):
    """Cette image, sur la règle"""
    r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + r.view2d.view_to_region(f, 0, clip=False)[0], r.y + r.height - 10
def prend(f, **m): return lambda: (ev(*ou(f), **m), ev(*ou(f), "LEFTMOUSE", "PRESS", **m))
def va(f, **m): return lambda: ev(*ou(f), **m)
def lache(f, **m): return lambda: ev(*ou(f), "LEFTMOUSE", "RELEASE", **m)
def note(n): return lambda: V.__setitem__(n, S().frame_current)
def tirer(n, *F, **m): return [prend(40, **m), *att, *(x for f in F for x in (va(f, **m), *att, note(f"{n}{f}"))), lache(F[-1], **m), *att, note(n + "fin")]
lance([cree, *att, *tirer("a", 25, 4, -30), lambda: ok("dans la compo, la tête suit la souris", V["a25"] == 25, V), lambda: ok("avant le début, elle s'arrête au début", (V["a4"], V["a-30"], V["afin"]) == (10, 10, 10), V), shot("tete_debut"),
       *tirer("b", -30, 30), lambda: ok("elle repart quand la souris revient", (V["b-30"], V["b30"], V["bfin"]) == (10, 30, 30), V),
       *tirer("c", -30, shift=True), lambda: ok("avec Maj aussi", V["cfin"] == 10, V),
       lambda: setattr(E, "use_negative_frames", True), *tirer("d", 4), lambda: ok("images négatives permises : plus de butée", V["dfin"] == 4, V), lambda: setattr(E, "use_negative_frames", False)])
