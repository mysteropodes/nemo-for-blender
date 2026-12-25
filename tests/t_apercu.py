"""L'aperçu en mémoire : il se remplit au repos, se lit à la vraie vitesse, et montre exactement la vue. PROJET=simple|lourd|formes"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
P, DEP = os.environ.get("PROJET") or os.environ.get("PARTIE") or "simple", int(os.environ.get("DEPART", 0))
LOG = logiciel(); NB = 12 if LOG else 100              # sans carte graphique : une petite zone de travail, et moins d'échantillons, pour la vue comme pour l'aperçu
def monte():
    for m, n in ((AG, "plan"), (AG, "suivante"), (AG, "_remplit"), (AG, "fait"), (AC, "en_attente"), (AI, "_fond"), (AI, "possible")): chrono(m, n, n)
    AG.reglages().apercu = False; SON.FORT[0] = 0.0; PROJETS[P](); S().frame_set(DEP); recadre()
    if LOG: s = S(); s.use_preview_range, s.frame_preview_start, s.frame_preview_end = True, 0, NB - 1; s.eevee.taa_samples = 4
def etat(q=""): print("INFO", P, q, "gardées", len(AG.pretes(S())), f"/ {NB}, images", len(AG.RESERVE), "Mo", round(AG.RESERVE.total / 1e6), "durées", {k: round(v * 1000) for k, v in AG._vie["duree"].items()}, "finesse", sorted({x[2] for x in AG.RESERVE.images.values()}), "image", S().frame_current, flush=True)
def nue(on): sp = A("VIEW_3D").spaces.active; sp.overlay.show_overlays = sp.show_gizmo = on; A("VIEW_3D").tag_redraw()
def neuve(): nue(False); A("VIEW_3D").spaces.active.region_3d.view_camera_zoom += 5; A("VIEW_3D").tag_redraw()
def fraiche(): dessine(30); peinte("fraiche"); nue(True); AG.reglages().apercu = True
LISSE = lambda: not fusion_vue._view or fusion_vue._view.get("fine") and not fusion_vue._view.get("stale")
def memes():
    """La vue d'avant tout aperçu, et l'image gardée pour elle"""
    C["montre"] = AG.RESERVE.prend(carte()[DEP]), AI.cadre(S(), AI.place(S())); A("VIEW_3D").tag_redraw(); dessine(2); photo("gardee"); C["montre"] = None; nue(True); ecart("fraiche", "gardee", f"vue fraîche {DEP}", bords=True)
def note(): C["t0"] = time.perf_counter()
def plein():
    ok("tout est gardé", len(AG.pretes(S())) == NB); etat("rempli")
def lance_lecture(): C["t"] = time.perf_counter(); AL.joue(bpy.context); 
def milieu(): C["f1"] = AL.image(), time.perf_counter()
def fin(): C["f2"] = AL.image(), time.perf_counter(); AL.arrete()
def bilan():
    d = AL.dernier; dt = C["f2"][1] - C["f1"][1]; n = (C["f2"][0] - C["f1"][0]) % NB; import gpu; print("DIAG", P, "carte", gpu.platform.renderer_get(), "| lecture", d, "images en", round(dt, 2), "s :", n, "attendu", round(dt * 25, 1) % NB)
    vite("à l'heure", abs((n - dt * 25 + NB / 2) % NB - NB / 2) < 3, (n, dt * 25)); vite("aucune image sautée", d["sautees"] <= 1, d); ok("la tête est restée sur l'image montrée", S().frame_current == d["f"] and not AL.en_lecture()); etat("fin")
att = [rien] * 4
fini = lambda: len(AG.pretes(S())) == NB and all(x[2] >= AG.pleine(S()) for x in AG.RESERVE.images.values())
lance([monte, *att, *att, *att, quand(LISSE, 3, 20), neuve, rien, rien, rien, recadre, rien, rien, quand(LISSE, 2, 20), rien, fraiche, note, quand(lambda: len(AG.pretes(S())) > 8, 1, 60 if not LOG else 400), shot("remplit"), quand(lambda: len(AG.pretes(S())) == NB, 1, 150 if not LOG else 500), lambda: etat(f"rempli en {time.perf_counter() - C['t0']:.1f} s"), chronos, quand(fini, 1, 200 if not LOG else 500), plein, shot("plein"),
       lance_lecture, *[rien] * 3, milieu, *[rien] * 6, fin, rien, rien, bilan, lance_lecture, rien, rien, rien, shot("lecture"), AL.arrete, rien, pause, lambda: S().frame_set(DEP), rien, lambda: nue(False), rien, rien, memes, reprend, *([g for f in ((0, 37, 73) if not LOG else (7,)) for g in comparaison(f)] if P != "lourd" else [])], .3)
