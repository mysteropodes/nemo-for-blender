"""Avec fenêtre : travailler à plusieurs à la souris. On voit l'autre tirer un calque, ce qui arrive attend la fin du geste, Ctrl+Z ne défait que le sien, pendant l'édition et la lecture aussi. Deux Blender"""
import sys, os, subprocess; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from ecran import ok as _ok
from bpy_extras.view3d_utils import location_3d_to_region_2d
import porte
from bl_ext.user_default.nemo_kit import partage_colis as C, partage_empreinte as E, partage_session as PS, reperes
ANA = "INVITE" not in sys.argv; D = os.path.join(OUT, "partage_ecran_duo"); N = bpy.ops.nemo_kit; RIEN = {}; MORT = lambda: os.path.exists(os.path.join(D, "mort"))
def ok(n, c, i=""): _ok(("" if ANA else "chez l'invité : ") + n, c, i if not c else "")
def dit(n, f=lambda: 1):
    def g():
        p = os.path.join(D, n); q = open(p + ".part", "w", encoding="utf-8"); q.write(repr(f())); q.close(); os.replace(p + ".part", p)
    return g
def lu(n): return eval(open(os.path.join(D, n), encoding="utf-8").read())
def att(n): return quand(lambda: os.path.exists(os.path.join(D, n)) or MORT(), 1, 1500)
def pause(s):
    k = [0]
    def f(): k[0] = k[0] or time.time(); return None if time.time() - k[0] > s else ATTENDS
    return f
def c(n): return S().objects.get(n)
def x(n): return round(c(n).location.x, 3) if c(n) else None
def op(f):
    def g():
        with vue(): f()
    return g
def ou(n): r = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, A("VIEW_3D").spaces.active.region_3d, c(n).matrix_world.translation); return r.x + q.x, r.y + q.y
P = [0, 0]
def prend(n): return [lambda: P.__setitem__(slice(None), ou(n)), lambda: ev(P[0] - 9, P[1]), lambda: ev(*P), rien, lambda: ev(*P, "LEFTMOUSE", "PRESS"), rien]
def mene(dx, dy=0): return [(lambda q=q: ev(P[0] + dx * q / 5, P[1] + dy * q / 5)) for q in range(1, 6)] + [lambda: P.__setitem__(slice(None), (P[0] + dx, P[1] + dy))]
def lache(): ev(*P, "LEFTMOUSE", "RELEASE")
def ctrl_z(**m): r = G("VIEW_3D", "WINDOW"); commande(r.x + r.width // 2, r.y + r.height // 2, "Z")
def met(n, v): return op(lambda: (setattr(c(n).location, "x", v), bpy.ops.ed.undo_push(message="pose")))
def vu(): return {u: (o.name, C.valeurs(o)["m"]["location"]) for u, o in sorted(E.suivis(S()).items())}
def debut():
    N.comp_settings(preset="CUSTOM", width=1280, height=720, fps=25, seconds=3, color=(.07, .08, .11), mode="2D")
    for k, n, v in (("RECT", "Carte", -2.5), ("ELLIPSE", "Soleil", 2.5), ("RECT", "Fond", 0)): N.add_layer(kind=k); q = bpy.context.object; q.name = n; q.location.x = v; q.data.extrude = 0
    bpy.ops.ed.undo_push(message="départ")
def main(): return next((q["p"] for n, q in PS.ouverte().ici.items() if n != PS.ouverte().moi), None)      # où l'on voit la souris de l'autre
def garde(k, f): return lambda: RIEN.__setitem__(k, f())
def fini(): ok("personne n'est sorti", PS.ouverte() is not None and len(PS.ouverte().gens) == 2, PS.dernier)
A_ = [esc, rien, op(debut), pause(1), lambda: PS.partage("Ana", box=False), pause(.5), lambda: dit("code", lambda: PS.ouverte().codes["modifier"])(), att("la"), pause(1),
      # il tire un calque : on le voit avant qu'il lâche
      dit("a1"), att("prise"), pause(.8), garde("main", lambda: main()), dit("a1b"), att("tient"), pause(.8), lambda: ok("sa souris suit pendant qu'il tire", None not in (RIEN["main"], main()) and main()[0] - RIEN["main"][0] > .01, (RIEN["main"], main())), lambda: ok("on voit le calque bouger pendant que l'autre le tient", x("Carte") != -2.5, x("Carte")), dit("a2"), att("b2"), pause(1.5), lambda: ok("il finit à la même place", abs(x("Carte") - lu("b2")) < .002, (x("Carte"), lu("b2"))),
      # je tiens un calque : ce qui arrive attend
      *prend("Soleil"), *mene(-60, 40), garde("geste", reperes.gesture), garde("tenu", lambda: x("Soleil")), dit("a3"), att("b3"), pause(1.5), lambda: ok("pendant mon geste, rien n'est posé dans ma main", RIEN["geste"] and c("Fond") is not None and c("Fond 2") is None, (RIEN["geste"], [o.name for o in S().objects])),
      *mene(-40), lache, pause(2), lambda: ok("le geste est allé au bout", x("Soleil") < RIEN["tenu"], (x("Soleil"), RIEN)), lambda: ok("puis le changement de l'autre arrive", c("Fond 2") is not None, [o.name for o in S().objects]),
      # Ctrl+Z
      ctrl_z, pause(1.5), lambda: ok("Ctrl+Z défait mon geste", x("Soleil") == 2.5, x("Soleil")), lambda: ok("et garde ceux de l'autre", c("Fond 2") is not None and abs(x("Carte") - lu("b2")) < .002, vu()),
      # pendant qu'on édite une forme
      op(lambda: (bpy.ops.object.select_all(action="DESELECT"), setattr(bpy.context.view_layer.objects, "active", c("Soleil")), c("Soleil").select_set(True), bpy.ops.object.mode_set("EXEC_DEFAULT", True, mode="EDIT"))), pause(.5), dit("a4"), att("b4"), pause(1),
      op(lambda: (bpy.ops.curve.select_all("EXEC_DEFAULT", True, action="SELECT"), bpy.ops.transform.resize("EXEC_DEFAULT", True, value=(1.5, 1.5, 1.5)))), ctrl_z, pause(.5), op(lambda: bpy.ops.object.mode_set("EXEC_DEFAULT", True, mode="OBJECT")), pause(1.5), lambda: ok("ce qui est arrivé pendant l'édition se pose à la sortie", x("Carte") == 1, x("Carte")), ctrl_z, pause(1), ctrl_z, pause(1), op(lambda: bpy.ops.object.mode_set(mode="OBJECT")), pause(1), lambda: ok("annuler après l'édition garde sa place", x("Carte") == 1, x("Carte")),
      *[ctrl_z] * 5, pause(1.5), op(lambda: bpy.ops.object.mode_set(mode="OBJECT")), pause(1), lambda: ok("annuler s'arrête au début du partage", x("Carte") == 1 and x("Soleil") == 2.5, (x("Carte"), x("Soleil"), PS.ouverte().dit)),
      # pendant la lecture
      met("Soleil", -1), pause(1), op(lambda: bpy.ops.screen.animation_play()), pause(.5), dit("a5"), att("b5"), pause(1), ctrl_z, pause(.5), op(lambda: bpy.ops.screen.animation_cancel(restore_frame=True)), pause(2), lambda: ok("annuler pendant la lecture : le mien défait, le sien gardé", x("Soleil") != -1 and x("Carte") == 2, (x("Soleil"), x("Carte"))),
      # une rafale
      met("Soleil", .5), met("Soleil", 1), dit("a6"), pause(.4), *[ctrl_z] * 6, pause(2), lambda: ok("six Ctrl+Z pendant que l'autre travaille : rien ne casse", c("Carte") is not None and c("Soleil") is not None), dit("a7"), att("b7"), pause(5), lambda: ok("les deux projets sont pareils", vu() == lu("b7"), (vu(), lu("b7"))), dit("fin"), fini, pause(1), lambda: PS.arrete()]
B_ = [esc, rien, att("code"), lambda: PS.entre("Ben", lu("code")), quand(lambda: PS.ouverte() is not None and PS.ouverte().etat is not None, 3, 1500), pause(1.5), dit("la"), att("a1"), *prend("Carte"), *mene(10), pause(.5), dit("prise"), att("a1b"), *mene(50, -30), dit("tient"), att("a2"), *mene(20), lache, pause(1.5), dit("b2", lambda: x("Carte")),
      lambda: ok("mon geste a bien eu lieu", x("Carte") != -2.5, x("Carte")), att("a3"), op(lambda: setattr(c("Fond"), "name", "Fond 2")), pause(1.5), dit("b3"), att("a4"), met("Carte", 1), pause(1.5), dit("b4"), att("a5"), met("Carte", 2), pause(1.5), dit("b5"),
      att("a6"), *[z for v in (1.1, 1.2, 1.3, 1.4) for z in (met("Carte", v), pause(.4))], att("a7"), pause(4), dit("b7", vu), att("fin"), fini]
if ANA:
    os.makedirs(D, exist_ok=True); [os.remove(os.path.join(D, f)) for f in os.listdir(D)]; i = sys.argv.index("--python"); subprocess.Popen([*sys.argv, "--", "INVITE"])
def secours():
    if MORT(): print("ECHEC l'autre s'est arrêté", flush=True); os._exit(1)
    return 1
bpy.app.timers.register(secours, persistent=True); deroule(A_ if ANA else B_)
