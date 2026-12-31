"""L'effet Feu dans la fenêtre : il se calcule tout seul dès qu'on l'ajoute, le panneau le dit, on travaille pendant ce temps, Cmd Z l'enlève, Échap l'arrête sans rien laisser"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx_feu_pose as P, fx_feu_ui as U
act = lambda: bpy.context.view_layer.objects.active
dossiers = lambda: sorted(d for d in os.listdir(OUT) if " - feu" in d)


def attend(f, tours=400):
    k = [0]
    def g():
        k[0] += 1
        if not f() and k[0] < tours: return ATTENDS
        if k[0] >= tours: ok("trop long", False)
    return g


def commence():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=1, color=(.02, .02, .03), mode="2D")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "travail.blend"))
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT", color=(.3, .3, .35))
    o = R["o"] = act(); o.scale = (.12, .3, 1); o.location.y -= .8


def ajoute():
    with vue(): bpy.ops.nemo_kit.fx_add(kind="feu")
    o = R["o"]; R["i"] = P.feux(o)[-1]; ok("ajouté, pas encore calculé", P.garde(o, R["i"]) is None)


def pendant():
    ok("le calcul est parti tout seul", bool(U._route)); R["part"] = U._route["c"].part if U._route else 1
    R["o"].location.x += .5                             # on travaille : le calcul ne regarde plus la compo


def fini():
    o, i = R["o"], R["i"]; ok("le calque a son feu", P.garde(o, i) is not None); ok("bougé entre-temps : il le dit", P.a_refaire(o, i)); ok("un dossier d'images près du projet", len(dossiers()) == 1, dossiers())
    ok("chemin relatif au projet", P.garde(o, i)["image"].filepath.startswith("//"), P.garde(o, i)["image"].filepath); t = time.time(); [P.a_refaire(o, i) for _k in range(20)]; t = (time.time() - t) / 20 * 1000; vite("savoir s'il est à jour ne freine pas le panneau", t < 4, f"{t:.2f} ms")


def refait():
    with vue(): bpy.ops.nemo_kit.feu("INVOKE_DEFAULT", True)
def refait_fini(): ok("recalculé : à jour", not P.a_refaire(R["o"], R["i"])); S().frame_set(16)
def annule():
    with vue(): bpy.ops.ed.undo()
def annule_fini(): o = R["o"] = next(o for o in S().objects if P.feux(o)); ok("Cmd Z : le feu d'avant", P.garde(o, R["i"]) is not None and P.a_refaire(o, R["i"])); R["d"] = dossiers()
def commande_ecrite():
    with vue(): ok("une commande écrite passe devant", bpy.ops.nemo_kit.feu("EXEC_DEFAULT", True) == {"FINISHED"})
def echap(): ok("Échap arrête", not U._route); ok("et ne laisse aucun dossier", dossiers() == R["d"], (dossiers(), R["d"]))


deroule([commence, rien, ajoute, attend(lambda: U._route), pendant, shot("pendant"), attend(lambda: not U._route), rien, fini, refait, rien, attend(lambda: not U._route), rien, refait_fini, rien, rien, shot("fini"),
         annule, rien, annule_fini, refait, rien, lambda: touche("ESC"), attend(lambda: not U._route, 100), echap, rien, refait, commande_ecrite, rien, rien, lambda: ok("le calcul remplacé se tait", not U._route and P.garde(R["o"], R["i"]) is not None and not P.a_refaire(R["o"], R["i"])), rien], .15)
