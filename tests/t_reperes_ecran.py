"""Un repère au clic droit : son menu, le réglage, la couleur à l'écran ; tiré à la souris, il garde sa couleur et son pourcentage"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import reperes_compo as R, rulers
from bpy_extras.view3d_utils import location_3d_to_region_2d
def ecr(x, y):
    g, r = G("VIEW_3D", "WINDOW"), S().render; q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, ((x - r.resolution_x / 2) / 100, (r.resolution_y / 2 - y) / 100, 0)); return g.x + q.x, g.y + q.y
def pose(): R.garde(S(), [R.neuf("x", 480, 25, "FF3030"), R.neuf("y", 300)]); S().ak_show_guides = S().ak_rulers = True; A("VIEW_3D").tag_redraw()
def pixel(x, y):
    i = bpy.data.images.load(OUT + "/r1.png", check_existing=False); i.colorspace_settings.name = "Non-Color"; q = ecr(x, y); L = [tuple(i.pixels[((int(q[1]) + dy) * i.size[0] + int(q[0]) + dx) * 4:][:3]) for dx in range(-3, 4) for dy in (0,)]; return L
def voit(): L = pixel(480, 700); ok("rouge a l'ecran", any(p[0] > .6 and p[1] < .4 for p in L), [tuple(round(v, 2) for v in p) for p in L])
menu = lambda: clic(*ecr(480, 700), "RIGHTMOUSE")
from bl_ext.user_default.nemo_kit import reperes_ui
vus = []; vrai = reperes_ui.AK_MT_guide.draw
Q = [esc, lambda: S().get("ak_compo") or bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=1920, height=1080, fps=25, seconds=2, color=(0, 0, 0), mode="2D"), rien, rien, pose, lambda: bpy.ops.ed.undo_push(message="reperes"), rien, rien, shot("r1"), voit, menu, rien, rien, shot("menu"), lambda: ok("clic droit : ce repere-la", reperes_ui._pris[0] == 0), esc, rien, rien,
  geste(lambda: tire(*ecr(480, 700), ecr(960, 700)[0] - ecr(480, 700)[0], 0, True)), rien, rien, rien, lambda: ok("tire : reste rouge, et en pourcentage", (lambda q: q["couleur"] == "FF3030" and q["pc"] is not None and abs(q["pc"] - 50) < .3)(next(q for q in R.tous(S()) if q["axe"] == "x")), R.tous(S())),
  lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z le ramene a 25 %", any(q["pc"] == 25 for q in R.tous(S())), R.tous(S())), lambda: ev(*ecr(1500, 800)), lambda: opere(), rien, rien, rien, shot("dialogue"), esc, rien]
def opere():
    with bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW")): bpy.ops.nemo_kit.guide_edit("INVOKE_DEFAULT", index=0)
deroule(Q, .15)
