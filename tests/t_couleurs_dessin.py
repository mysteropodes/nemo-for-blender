"""En Animation 2D, les carrés Fond et Contour tiennent les couleurs du dessin : le contour est celle du pinceau, le fond celle du pot et des aplats"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import types, numpy as np
from bl_ext.user_default.nemo_kit import brosses as br, bucket, couleurs_dessin as cd, paint, pastilles, peinture as pe, pinceau_garde as pg, tools, traits_pose as tp
br.choix.name, br.choix.now, br.FILE = f"essai_brosses_{os.getpid()}.json", None, f"essai_mes_brosses_{os.getpid()}.json"      # un essai lancé à côté lit les vraies : il ne doit pas prendre notre brosse
C, F, L = bpy.context, cd.FILL, cd.LINE; pres = lambda a, b: a is not None and np.allclose(a, b, atol=.002); vu = lambda k: pe.read(C, k).color; w = C.window_manager
compo(480, 270, (1, 1, 1)); w.ak_new_fill, w.ak_new_color = True, (.3, .3, .3); ok("en Motion : les prochaines formes, comme avant", not cd.ici(C) and pres(vu(F), (.3, .3, .3)))
o = paint.new_layer(C); C.view_layer.objects.active = o; sc.ak_2d = True; ok("sur un dessin, les carrés sont là", cd.ici(C) and pastilles.shown(C))
bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); tools.set_brush("gp_draw", "Pen"); p = sc.tool_settings.gpencil_paint; ok("rien de choisi : du blanc, pas le vert de Blender", pres(vu(L), (1, 1, 1)) and pres(cd.read(C, F), (1, 1, 1)), (vu(L), cd.read(C, F))); ok("un geste ne se remplit pas sans qu'on le demande", vu(F) is None)
pe.write(C, L, (.9, .1, .1)); ok("le contour est la couleur du pinceau", pres(p.brush.color, (.9, .1, .1)) and pres(vu(L), (.9, .1, .1))); pe.write(C, F, (.1, .2, .8)); ok("le fond se choisit avant d'avoir pris le pot", pres(vu(F), (.1, .2, .8)) and pres(vu(L), (.9, .1, .1)), vu(F))
ok("la couleur des prochaines formes n'a pas bougé", pres(w.ak_new_color, (.3, .3, .3)))
tools.set_brush("gp_draw", "Fill"); b = p.brush; ok("le pot prend le fond", b.gpencil_brush_type == "FILL" and pres(b.color, (.1, .2, .8)), tuple(b.color)); ok("sa force et sa taille restent les siennes", b.strength > 0 and b.size > 1, (b.strength, b.size)); ok("pot en main, le contour reste celui du crayon", pres(vu(L), (.9, .1, .1)))
b.color = (0, 1, .5); ok("changée ailleurs, la couleur se voit dans le carré", pres(vu(F), (0, 1, .5))); pe.swap(C); ok("la double flèche échange", pres(vu(F), (.9, .1, .1)) and pres(vu(L), (0, 1, .5)), (vu(F), vu(L))); pe.write(C, L, None); ok("contour barré : sa couleur attend", vu(L) is None and pres(cd.read(C, L), (0, 1, .5))); sc.ak_flot.contour = True; ok("rallumé, il la retrouve", pres(vu(L), (0, 1, .5)))
tools.set_brush("gp_draw", "Eraser Hard"); ok("gomme en main, rien ne change", pres(vu(F), (.9, .1, .1)) and pres(vu(L), (0, 1, .5)), (vu(F), vu(L))); tools.set_brush("gp_draw", "Pen")
w.ak_peint_fond_hexa = "#3F95F3"; ok("six chiffres tapés", w.ak_peint_fond_hexa.upper() == "#3F95F3")
d, home = bucket.shown(o.data.layers[0], 1), tp.plane(o, sc)[1]; a = np.linspace(0, 6, 60); n = len(d.strokes)
g = types.SimpleNamespace(P=list(np.c_[240 + 80 * np.cos(a), 135 + 60 * np.sin(a)]), F=[1.0] * 60, H=list(a), r=6 / tp.PX, wide=tp.PX, home=home, kind="BRUSH", closed=False)
br.pick("Aplat"); br.start(p.brush).write(d, n, g, True); ok("un aplat est un fond", pres(tuple(d.strokes[n].fill_color)[:3], vu(F)), tuple(d.strokes[n].fill_color)); n = len(d.strokes)
br.pick("Encre"); br.start(p.brush).write(d, n, g, True); ok("un trait est un contour", pres(tuple(d.strokes[n].points[5].vertex_color)[:3], vu(L))); br.pick(br.PLAIN)
f = os.path.join(OUT, "couleurs.blend"); bpy.ops.wm.save_as_mainfile(filepath=f); pe.write(C, F, (0, 0, 0)); pe.write(C, L, (0, 0, 0)); bpy.ops.wm.open_mainfile(filepath=f); ok("le projet garde ses deux couleurs", pe.read(bpy.context, F).color[2] > .7 and pres(pe.read(bpy.context, L).color, (0, 1, .5)), (pe.read(bpy.context, F), pe.read(bpy.context, L)))
print("FIN")
