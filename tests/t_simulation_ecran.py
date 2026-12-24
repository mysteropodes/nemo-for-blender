"""Gravité, effecteur, corde et extrusion dans une vraie fenêtre : panneau, zone dessinée, annulation, réglage tiré."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx, fx_rope, fx_rope_suivi, fx_points, pen, shape_look
from mathutils import Vector
import numpy as np
act = lambda: bpy.context.view_layer.objects.active
def trait():
    with vue():
        bpy.ops.object.select_all(action="DESELECT"); o = pen.new_layer(bpy.context); pen.write(o.data, [{"closed": False, "pts": [[Vector((x, 1.5, 0))] * 3 + [False] for x in (-3, 3)]}]); shape_look.lay(o, True); o.ak_line_color = (1, .3, .05, 1); o.ak_line_width = 14; o.ak_fill_on = False; o.name = "Fil"
        T.pick(bpy.context, [o]); bpy.context.view_layer.objects.active = o; bpy.ops.ed.undo_push(message="trait")
def ajoute(k):
    def f():
        with vue(): bpy.ops.nemo_kit.fx_add("EXEC_DEFAULT", True, kind=k)
    return f
sortes = lambda n="Fil": [k for _i, k, _on in fx.stack(O(n))]
def bas(f=40):
    h = O("Fil")["ak_ficelle"].data; n = int(h.attributes["ak_n"].data[0].value); return min(h.vertices[f * n + j].co.y for j in range(n))
def regle(n, i, q, x):
    o = O(n); k = next(k for a, k, _ in fx.stack(o) if a == i); fx.set_param(o, i, next(p for p in fx.FX[k][3] if p[0] == q), x)
R = {}
def tire_mou():                                         # comme un curseur qui glisse : beaucoup de valeurs, un seul calcul à la fin
    R["n"] = 0; R["f"] = fx_rope.fill
    def compte(*a): R["n"] += 1; return R["f"](*a)
    fx_rope_suivi.fill = compte; fx_rope._cost["Fil"] = 1.0
    for x in range(120, 161, 2): regle("Fil", 2, "mou", x); bpy.context.view_layer.update()
def nul():
    with vue(): bpy.ops.object.select_all(action="DESELECT"); z = O("Zone"); z.select_set(True); bpy.context.view_layer.objects.active = z
def points():
    with vue(): bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="ELLIPSE", color=(1, .75, .1)); o = act(); o.name = "Points"; o.scale = (.12, .12, 1); o.location = (-3, -.5, 0); bpy.ops.nemo_kit.fx_add("EXEC_DEFAULT", True, kind="repeat"); regle("Points", 1, "n", 11.0); regle("Points", 1, "x", 500.0); regle("Points", 1, "rangs", 4.0); regle("Points", 1, "pas_y", 500.0); bpy.ops.ed.undo_push(message="points")
Q = [esc, trait, rien, ajoute("rope"), rien, rien, lambda: S().frame_set(41), rien, rien, rien, lambda: ok("la ficelle pend", sortes() == ["stroke", "rope"] and bas() < .9, bas()), lambda: panes.show(bpy.context, "Effets") if "panes" in globals() else None, rien, rien, shot("ficelle"),
  tire_mou, rien, *[rien] * 12, lambda: ok("curseur qui glisse : un seul calcul, au bon réglage", 1 <= R["n"] <= 2 and fx_rope._sig["Fil"] == fx_rope.sign(O("Fil"), S(), 2), R["n"]), lambda: setattr(fx_rope_suivi, "fill", R["f"]), rien, shot("ficelle160"),
  lambda: touche("Z", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z retire la gravité", sortes() == ["stroke"], sortes()), shot("annule"), lambda: touche("Z", oskey=True, shift=True), rien, rien, rien, lambda: ok("Cmd+Maj+Z la remet", sortes() == ["stroke", "rope"] and bas() < .9, sortes()),
  ajoute("tube"), rien, rien, rien, shot("corde"), lambda: ok("corde ajoutée", "tube" in sortes()),
  points, rien, ajoute("effector"), rien, rien, rien, lambda: ok("zone créée", O("Zone") is not None and act() == O("Points")), lambda: ok("zone à dessiner", len(fx_points.zones(bpy.context)) == 1) if 0 else None, shot("effecteur"), nul, rien, rien, rien, shot("zone"),
  lambda: touche("Z", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z retire l'effecteur et son nul", "Zone" not in S().objects and sortes("Points") == ["repeat"], (sortes("Points"), [o.name for o in S().objects]))]
deroule(Q)
