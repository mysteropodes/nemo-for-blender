"""Un dessin vu par une caméra inclinée : les traits et aplats gardent leur ordre, sans dents de scie"""
import sys, os, math; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import paint
C = bpy.context
compo(480, 270); o = paint.new_layer(C, "D"); dr = o.data.layers[0].frames[0].drawing
N = 30; dr.add_strokes([4] * N)
for i, s in enumerate(dr.strokes):
    s.cyclic, s.material_index, s.fill_id, s.fill_opacity, s.fill_color = True, paint.FILL, i + 1, 1, ((1, 0, 0, 1) if i < N - 1 else (0, 1, 0, 1))
    for p, q in zip(s.points, ((-3, -2), (3, -2), (3, 2), (-3, 2))): p.position = (*q, 0); p.radius = .01; p.opacity = 1
dr.tag_positions_changed(); bpy.ops.object.mode_set(mode="OBJECT"); o.data.update_tag()
c = sc.camera; c.constraints.clear() if c else None
def rouge(a, b, z):
    o.rotation_euler = (math.radians(a), math.radians(b), 0); o.location.z = z; C.view_layer.update(); r = rendu(f"etage{a}_{b}_{z}"); return sum(1 for x in range(140, 340, 4) for y in range(80, 190, 4) if r(x, y)[0] > 40)
for a, b, z in ((0, 0, 0), (25, 0, 0), (12, -30, 3), (3, 4, -6)): n = rouge(a, b, z); ok(f"incliné {a}° {b}° profondeur {z} : le dernier aplat couvre tout", n == 0, n)
