"""Tirer la tête de lecture : les images gardées se montrent sans rien recalculer, celles qui manquent se calculent, et le geste finit comme celui de Blender"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
N = []
bpy.app.handlers.frame_change_post.append(lambda s, *_a: N.append(s.frame_current))
def monte(): SON.FORT[0] = 0.0; AG.reglages().apercu = True; AG.REPOS = 1e9; simple(50); S().frame_set(0); recadre(); sp = A("VIEW_3D").spaces.active; sp.overlay.show_overlays = sp.show_gizmo = False; bpy.ops.ed.undo_push(message="départ")
def ou(f): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + r.view2d.view_to_region(f, 0, clip=False)[0] + 1, r.y + r.height - T.px(8)
def va(f, **m): return lambda: ev(*ou(f), **m)
def prend(f): return lambda: ev(*ou(f), "LEFTMOUSE", "PRESS")
def lache(f): return lambda: ev(*ou(f), "LEFTMOUSE", "RELEASE")
def echap(f): return lambda: ev(*ou(f), "ESC", "PRESS")
def zero(): N.clear()
def montre(f, q=""): return lambda: ok(f"image {f} montrée sans calcul{q}", AL._lit.get("f") == f and AL._lit.get("tex") is not None and not N, (AL._lit.get("f"), S().frame_current, N))
def calcule(f): return lambda: ok(f"image {f} pas gardée : la compo y va", AL._lit.get("tex") is None and S().frame_current == f and f in N, (AL._lit.get("f"), S().frame_current, N))
def fini(f, q): return lambda: ok(q, S().frame_current == f and not AL._lit and not AG._vie["lit"] and not W().modal_operators, (S().frame_current, dict(AL._lit), [m.bl_idname for m in W().modal_operators]))
def fige(n): return lambda: (dessine(3), photo(n))
def pareil(): ecart("tiree", "vraie", "tirée 30", 1.0)
def heure(): from bl_ext.user_default.nemo_kit import headers; ok("le temps affiché suit", headers._tc_get(S()).endswith(headers.timecode(S(), 30)[-2:]) and headers.timecode(S(), 30) == headers._tc_get(S()), headers._tc_get(S()))
def pas_lecture(): ok("ce n'est pas une lecture", not AL.en_lecture() and AL.tete(S()) == 30)
def annule(): bpy.ops.ed.undo()
def trou():
    p = AG.plan(S()); AG.RESERVE.ote(p[1][20]); AI.rends(AG.RESERVE.partis); zero()
def vitesse():
    """Le coût d'un pas, sur une image gardée et par le calcul de Blender"""
    p = AG.plan(S()); s = S(); f0 = s.frame_current
    t = time.perf_counter(); [AG.plan(s, .02)[1][f] in AG.RESERVE for f in range(5, 45)]; a = (time.perf_counter() - t) / 40
    t = time.perf_counter(); [s.frame_set(f) for f in range(5, 45)]; b = (time.perf_counter() - t) / 40; s.frame_set(f0); print("INFO un pas, en ms : gardée", round(a * 1000, 2), "calculée", round(b * 1000, 2), flush=True)
def son(q): return lambda: setattr(S(), "use_audio_scrub", q)
def blender(): ok("avec le son en tirant, c'est le geste de Blender", not AL._lit and S().frame_current == 12, (dict(AL._lit), S().frame_current))
def vide_(): bpy.ops.nemo_kit.apercu_vide(); zero()
def sans(): ok("rien de gardé : le geste de Blender", not AL._lit and S().frame_current == 15, (dict(AL._lit), S().frame_current))
lance([monte, *[rien] * 5, remplis, rien, rien, zero, va(5), prend(5), rien, montre(5), va(12), rien, montre(12), va(30), rien, montre(30), heure, pas_lecture, fige("tiree"), lache(30), rien, rien, rien, fini(30, "lâchée, la compo est à l'image choisie"), fige("vraie"), pareil,
       annule, rien, rien, fini(0, "un seul Annuler pour le geste"), remplis, rien, zero, va(8), prend(8), rien, va(25), rien, montre(25), echap(25), rien, rien, fini(0, "Échap rend l'image d'avant"), lache(25), rien,
       trou, va(18), prend(18), rien, montre(18), va(20), rien, rien, calcule(20), zero, va(22), rien, montre(22, " après un trou"), echap(22), rien, rien, fini(0, "Échap après un calcul rend aussi l'image d'avant"), lache(22), rien, vitesse,
       son(True), va(12), prend(12), rien, blender, lache(12), rien, rien, fini(12, "relâchée"), son(False), vide_, va(15), prend(15), rien, sans, lache(15), rien, rien, fini(15, "relâchée, sans aperçu")], .1)
