"""Dessiner la trajectoire à la souris, pour de vrai : appuyer, bouger, relâcher ; Échap ; annuler."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests"); LENT = float(os.environ.get("LENT", 1))
src = open(os.environ["R"] + "/tests/t_graphe.py").read().split("def cree()")[0]; exec(src)
import math
from bl_ext.user_default.nemo_kit import motion_path as mp, traj_cles, traj_main_ui as U
from bpy_extras.view3d_utils import location_3d_to_region_2d
o_ = lambda: O("Boite")
def ecr(x, y): r = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, A("VIEW_3D").spaces.active.region_3d, ((x - 960) / 100, (540 - y) / 100, 0)); return r.x + q.x, r.y + q.y
def cree():
    with vue():
        S().frame_start, S().frame_end = 1, 200 if LENT == 1 else 9000      # au ralenti, le geste dure plus que huit secondes
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.12, .13, .2)); bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = "Boite"; o.scale = (.4, .4, 1); o.location = (-6, -2, 0)
        S().frame_set(11); bpy.ops.ed.undo_push(message="pose")
rond = [(360 + 1200 * u, 740 - 420 * math.sin(u * math.pi * 1.5)) for u in [i / 24 for i in range(25)]]
F = lambda: sorted(round(k.co.x) for k in traj_cles.curves(o_())[0].keyframe_points) if traj_cles.curves(o_()) else []
pos = lambda f: (lambda v: (round(v.x * 100 + 960), round(540 - v.y * 100)))(mp.at(o_(), traj_cles.curves(o_()), f))
def evt(t, v, p): x, y = map(int, ecr(*p)); bpy.context.window.event_simulate(type=t, value=v, x=x, y=y)
trait = lambda fin=True: [lambda: evt("MOUSEMOVE", "NOTHING", rond[0]), lambda: evt("LEFTMOUSE", "PRESS", rond[0]), *[(lambda p=p: evt("MOUSEMOVE", "NOTHING", p)) for p in rond]] + ([lambda: evt("LEFTMOUSE", "RELEASE", rond[-1])] if fin else [])
trois = (rien,) * 3
class Main:
    """La main avance d'un dixième de seconde à chaque mouvement reçu. À l'heure de la machine, une machine lente faisait un geste saccadé, que le kit garde fidèlement : 5 clés à rythme égal, 20 et plus par à-coups"""
    perf_counter = staticmethod(lambda: .1 * len(U.live["way"]))
U.time = Main
def invoque():
    with vue(): bpy.ops.nemo_kit.traj_hand("INVOKE_DEFAULT", True)
pas(esc, esc, cree, *trois, lambda: invoque(), *trois, lambda: ok("en attente du geste", U.live["on"]), *trait(False)[:-8], shot("pendant"),
    lambda: ok("pendant : la compo joue, le calque suit la main", S().frame_current > 11 and abs(o_().location.x + 6) > 1 and not F(), (S().frame_current, tuple(o_().location))), *trait()[-9:], *trois,
    lambda: ok("relâché : des clés depuis l'image 11, et peu", not U.live["on"] and len(F()) >= 2 and F()[0] == 11 and len(F()) < 9, F()), lambda: ok("au rythme de la main", abs(F()[-1] - 11 - .1 * len(rond) * S().render.fps / S().render.fps_base) <= 12, (F(), S().render.fps)), lambda: ok("départ sous le calque, arrivée au bout du geste", abs(pos(F()[0])[0] - 360) < 4 and abs(pos(F()[-1])[0] - 1560) < 12, (pos(F()[0]), pos(F()[-1]))),
    lambda: ok("retour à l'image de départ", S().frame_current == 11, S().frame_current), rien, shot("fini"), lambda: R.update(k=F()),
    lambda: touche("Z", oskey=True), *trois, lambda: ok("un seul retour en arrière", not F() and abs(o_().location.x + 6) < .01, F()),
    lambda: invoque(), *trois, *trait(False), esc, *trois, lambda: ok("Échap : rien n'a changé", not U.live["on"] and not F() and abs(o_().location.x + 6) < .01 and S().frame_current == 11, (F(), tuple(o_().location))))
deroule(Q)
