"""Quitter Blender pendant que les bords d'un mode de fusion se lissent encore : rien de la carte graphique ne doit survivre au kit, sinon Blender tombe en se fermant. L'essai va jusqu'au bout si Blender sort sans erreur. PARTIE lecture : quitter pendant la première lecture"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import fusion_tranches, fusion_vue
PART = os.environ.get("PARTIE") or "bords"
def monte():
    fusion_vue.COUVERTE.clear()
    AG.reglages().apercu = PART == "lecture"; compo(640, 360, n=10); ajoute("GRADIENT", "Fond", color=(.1, .2, .6))
    for i in range(3): o = ajoute("ELLIPSE", f"L{i}", color=(.9, .3 * i, .2), x=i * 2 - 2, s=.4); o.active_material.ak_mode = "SCREEN"
    bouge(o, "location", (0, (-3, 0, 0)), (9, (3, 0, 0))); AG.REPOS = 1e9
    recadre()
COMPOSE = fusion_vue._compose
def un_pas(scene, at, n):
    """Une bonne carte finit de lisser avant que l'essai regarde : le lissage s'arrête ici à son premier pas, la vue est tenue pour couverte"""
    j = COMPOSE(scene, at, n)
    if n > 1: p = next(j, True); fusion_vue.COUVERTE[:] = [True]; yield p
    yield from j
fusion_vue._compose = un_pas
def suspendu():
    """Un lissage commencé, pas fini : ses toiles ne sont pas dans la réserve"""
    j = getattr(fusion_vue._view.get("job"), "gi_frame", None); j = j and j.f_locals.get("j")
    while getattr(j, "gi_yieldfrom", None): j = j.gi_yieldfrom      # la pile garde ses toiles au fond du calcul
    j = getattr(j, "gi_frame", None)
    if not fusion_vue.LIVE or j and j.f_locals.get("mine"): return True
    if fusion_vue.COUVERTE:                             # arrêté sans rien tenir : la vue a changé entre-temps, on recommence
        print("DIAG lissage à refaire", {k: fusion_vue._view.get(k) for k in ("stale", "fine", "job", "window")}, flush=True); fusion_vue.COUVERTE.clear(); fusion_vue.refresh(S())
    return False
def etat(): return {k: str(v)[:60] for k, v in fusion_vue._view.items() if k in ("stale", "fine", "job", "go", "cut", "prog")} | {"bords": S().eevee.taa_samples, "attendus": fusion_vue.wanted(S())}
def lit():
    with vue(): AL.joue(bpy.context)
    print("INFO lecture", AL.en_lecture(), flush=True)
def calcule(): return AL._lit.get("calculees", 0) >= 2
def quitte():
    if PART == "lecture": ok("la lecture calcule ses images", calcule() and "part" in AL._lit, {k: v for k, v in AL._lit.items() if k in ("calculees", "montrees", "f", "part")})
    else: ok("un lissage est en suspens", suspendu(), etat())
    fusion_vue.COUVERTE[:] = [True]; print("FIN", flush=True)
    sys.unraisablehook = lambda e: print("ECHEC", e.exc_value, flush=True); bpy.ops.wm.quit_blender()
lance([monte, rien, *([quand(carte, 1, 300), lit, quand(calcule, 1, 600)] if PART == "lecture" else [quand(suspendu, 1, 200)]), quitte, rien], .1)
