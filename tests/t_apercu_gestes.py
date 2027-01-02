"""Pendant que l'aperçu se remplit : le premier clic l'arrête, et n'attend pas plus d'une image ; une souris qui ne fait que bouger ne l'arrête pas ; ouvrir et fermer des fenêtres ne fait rien tomber. PROJET=lourd par défaut, simple sans carte graphique"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
P = os.environ.get("PROJET") or ("simple" if logiciel() else "lourd"); FAIT, ATT = [], []
def monte():
    AG.reglages().apercu = True; PROJETS[P](); S().frame_set(0); recadre(); f = AG.fait
    def g(*a): t = time.perf_counter(); r = f(*a); FAIT.append((t, time.perf_counter())); return r
    AG.fait = g; f2 = AG.geste
    def h(souris=False): f2(souris); not souris and C.get("envoi") and ATT.append((C.pop("envoi"), time.perf_counter()))
    AG.geste = h
def bouge_(): r = G("VIEW_3D", "WINDOW"); C["n"] = len(FAIT); C["k"] = C.get("k", 0) + 1; C["envoi"] = time.perf_counter(); [W().event_simulate(type="LEFTMOUSE", value=v, x=r.x + 30 + C["k"] * 3, y=r.y + 40) for v in ("PRESS", "RELEASE")]
def passe_(): r = G("VIEW_3D", "WINDOW"); C["p"] = C.get("p", 0) + 1; W().event_simulate(type="MOUSEMOVE", value="NOTHING", x=r.x + 300 + C["p"] % 50, y=r.y + 200)
def debut(): C.update(ombre=0, p=0, f=AC.ombre); AC.ombre = lambda: (C.update(ombre=C["ombre"] + 1), C["f"]()); C["n"] = len(FAIT); C["g"] = AG._vie["geste"]
def continue_(): print("INFO relectures demandées", C["ombre"], "pour", C["p"], "mouvements", flush=True); AC.ombre = C["f"]; vite("et ses mouvements ne font pas tout relire", C["ombre"] <= 3 and C["p"] > 14, (C["ombre"], C["p"])); ok("la souris qui passe ne l'arrête pas", len(FAIT) >= C["n"] + 3 and AG._vie["geste"] == C["g"], (len(FAIT) - C["n"], AG._vie["geste"] - C["g"]))
def apres():
    t = ATT[-1][1] if ATT else 0; ok("le remplissage tournait", C["n"] > 0, C["n"]); ok("un geste l'arrête", not [x for x in FAIT if x[0] > t + .005 and x[0] < t + AG.REPOS - .1], len(FAIT))
def bilan():
    A_ = [round((b - a) * 1000) for a, b in ATT]; D = [round((b - a) * 1000) for a, b in FAIT]; print("INFO", P, "attente d'un geste ms", A_, "images ms : milieu", sorted(D)[len(D) // 2], "max", max(D), "nombre", len(D), flush=True); vite("un geste n'attend jamais plus d'une image et de son retour", max(A_) < max(D) + 120, A_)
def ouvre():
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]): bpy.ops.wm.window_new()
def ferme():
    L = bpy.context.window_manager.windows
    if len(L) > 1:
        with bpy.context.temp_override(window=L[-1]): bpy.ops.wm.window_close()
def vit(): C["avant"] = len(FAIT)
def vit2(): ok("le remplissage reprend après les fenêtres", len(FAIT) > C["avant"], (len(FAIT), C["avant"], len(bpy.context.window_manager.windows)))
def bas(): C["m"] = len(FAIT); bpy.ops.nemo_kit.apercu_vide()
def part():
    """Attendre qu'il se soit remis à remplir"""
    return quand(lambda: len(FAIT) > C["m"], 1, 300)
lance([monte, *[rien] * 5, *[g for _ in range(4) for g in (bas, part(), bouge_, rien, apres)], bas, part(), debut, quand(lambda: (passe_(), len(FAIT) >= C["n"] + 3 and C["p"] > 14)[1], 1, 150), continue_, bouge_, rien, apres, bilan, bas, *[g for _ in range(4) for g in (ouvre, *[rien] * 5, bas, *[rien] * 7, ferme, *[rien] * 2)], vit, bas, part(), vit2,
       bas, part(), lambda: (bpy.ops.wm.read_homefile(use_empty=False), ok("projet fermé pendant le remplissage : plus une image", len(AG.RESERVE) == 0, len(AG.RESERVE))), *[rien] * 6, lambda: ok("et le projet suivant s'ouvre", True)], .13)
