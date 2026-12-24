"""Fond et contour en direct"""
import sys, os, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import fx, tools, units, cadres
W = bpy.context.window_manager; compo(400, 400); S = bpy.context.scene
bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); o = bpy.context.object
ok("au depart : fond, pas de contour", o.ak_fill_on and not o.ak_line_on)
o.ak_line_on = True; o.ak_line_color = (1, 0, 0, 1); o.ak_line_width = 20
p = rendu("c1"); B = [v * 100 for v in (cadres.box(o)[0].x, cadres.box(o)[-1].x)]; x0 = round(200 + min(c.x for c in cadres.box(o)) * 100)
ok("contour rouge autour, fond au milieu", p(200, 200)[0] > .5 and p(200, 200)[2] > .5 and any(p(x, 200)[0] > .7 and p(x, 200)[1] < .2 for x in range(1, 200)), (p(200, 200), x0))
o.ak_fill_on = False; p = rendu("c2"); ok("sans fond : le milieu est vide, le contour reste", max(p(200, 200)[:3]) < .1 and any(p(x, 200)[0] > .7 for x in range(1, 200)), p(200, 200))
o.ak_fill_on = True; o.ak_line_on = False; ok("contour eteint, reglages gardes", o.ak_fill_on and not o.ak_line_on and round(o.ak_line_width) == 20 and len(fx.stack(o)) == 1)
o.ak_line_on = True; ok("rallume", o.ak_line_on and len(fx.stack(o)) == 1)
S.frame_set(1); o.keyframe_insert(fx.path(1, "largeur"), frame=1); S.tool_settings.use_keyframe_insert_auto = True; S.frame_set(20); o.ak_line_width = 40; S.frame_set(1); a = o.ak_line_width; S.frame_set(20); ok("epaisseur animee", round(a) == 20 and round(o.ak_line_width) == 40, (a, o.ak_line_width))
W.ak_new_fill, W.ak_new_stroke, W.ak_new_line, W.ak_new_width = False, True, (0, 1, 0), 12
n = tools.new_shape(bpy.context, "ELLIPSE"); ok("nouvelle forme : contour seul, vert, 12 px", not n.ak_fill_on and n.ak_line_on and round(n.ak_line_width) == 12 and tuple(n.ak_line_color)[:3] == (0, 1, 0))
W.ak_new_fill, W.ak_new_stroke = True, False; ok("nouvelle forme simple : pas d'effet", not fx.stack(tools.new_shape(bpy.context, "STAR")))
bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="TEXT"); t = bpy.context.object; t.ak_line_on = True; ok("texte aussi", t.ak_line_on)
from bl_ext.user_default.nemo_kit import pivot
for x in (o, t):
    for y in S.objects: y.select_set(y == x)
    bpy.context.view_layer.objects.active = x; bpy.context.view_layer.update(); a = pivot.spot(x, "TL").copy(); x.ak_line_on = False; bpy.context.view_layer.update(); b = pivot.spot(x, "TL"); ok("la grille ignore le contour " + x.name, (a - b).length < 5e-3, (a, b))
# la largeur dessinée est la largeur réglée, même sur un côté droit entre deux angles vifs
compo(800, 800)
import numpy as np
def epais(p, x0, y0, dx, dy, n=120): return sum(p(int(x0 + dx * i), int(y0 + dy * i))[0] > .5 and p(int(x0 + dx * i), int(y0 + dy * i))[1] < .3 for i in range(n))
bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); o = bpy.context.object; o.ak_line_on = True; o.ak_fill_on = False; o.ak_line_color = (1, 0, 0, 1); o.ak_line_width = 40; bpy.context.view_layer.update()
b = [o.matrix_world @ c for c in cadres.box(o)]; from bl_ext.user_default.nemo_kit import comp
xs = sorted({round(c.x * 100) for c in b}); p = rendu("c3"); L = [x for x in range(800) if p(x, 400)[0] > .5 and p(x, 400)[1] < .3]; H = [y for y in range(800) if p(400, y)[0] > .5 and p(400, y)[1] < .3]
print("INFO", xs, len(L), len(H)); ok("rectangle : 40 px demandés, 40 px dessinés", abs(len(L) - 80) < 5 and abs(len(H) - 80) < 5, (len(L), len(H)))
print("FIN")
