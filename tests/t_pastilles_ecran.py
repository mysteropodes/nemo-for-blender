"""Pastilles Fond et Contour : cliquées pour de vrai dans la barre de gauche, de droite et d'en haut ; pipette ; un seul Cmd+Z par couleur"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import peinture as P, pastilles, docking, teintes, couleurs
F, L = P.FILL, P.LINE; C = bpy.context; B0 = {}
_p = pastilles._pair                                       # où les carrés ont été dessinés, dans la région du moment
def note(x, y, n, off, u, c): r = c.region; B0.update({F: (r.x + x + n * .3, r.y + y - n * .3), L: (r.x + x + off[0] + n * .8, r.y + y - off[1] - n * .8), "SWAP": (r.x + x + n + off[0] / 2, r.y + y - off[1] / 2), "NONE": (r.x + x + off[0] / 2, r.y + y - n - off[1] / 2), "PIP": (r.x + x + n * .8, r.y + y - n - off[1] - 18 * u)}); return _p(x, y, n, off, u, c)
pastilles._pair = note
def sur(k): return geste(lambda: presse(*B0[k]))
def pres(a, b, e=.006): return a is not None and b is not None and teintes.close(a, b, e)
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.05, .3, .9)); bpy.ops.nemo_kit.add_layer(kind="RECT", color=(.8, .1, .1)); o = C.object; o.name = "R"; o.scale = (.3, .3, 1); bpy.ops.ed.undo_push(message="depart")
def fond(n="R"): return P.color(O(n), F)
def trait(n="R"): return P.color(O(n), L)
def dans(dx, dy): 
    r = G("VIEW_3D", "WINDOW"); return r.x + r.width / 2 + dx, r.y + r.height / 2 + dy
def bleu():
    """Le solide est-il dessiné là où la pipette va lire ? Une machine sans carte graphique met plusieurs secondes la première fois"""
    q = OUT + "/px.png"; bpy.ops.screen.screenshot(filepath=q); im = bpy.data.images.load(q, check_existing=False); w, h = im.size
    x, y = dans(300, 200); k = (int(y * h / W().height) * w + int(x * w / W().width)) * 4; c = im.pixels[k:k + 3]; bpy.data.images.remove(im)
    return c[2] > .6 > c[0]
def annule(): touche("Z", oskey=True)
def loin(): clic(*dans(400, 200))                          # cliquer ailleurs referme le sélecteur, sans rien choisir d'autre
def seul(*N):
    for o in S().objects: o.select_set(o.name in N)
    if N: C.view_layer.objects.active = O(N[0])
def souris(k): return lambda: ev(*B0[k])
def garde(k, f): return lambda: R.__setitem__(k, f())
def anime():
    P.write(C, F, (1, 0, 0)); n = teintes.color_source(O("R")); n.id_data.keyframe_insert(n.outputs[0].path_from_id("default_value"), frame=1); S().frame_set(20); P.write(C, F, (0, 1, 0)); S().frame_set(1)
T2 = [rien, rien]
def roue():                                                # un vrai glissé dans la roue du sélecteur ouvert sous la souris
    x, y = R["roue"]; return tire(x, y, 24, 30)
Q = [devant, cree, *T2, sur(F), *T2, *T2, shot("1_choix"), garde("a", fond), garde("roue", lambda: (B0[F][0] - 6, B0[F][1] - 14)), geste(roue), *T2, shot("2_choisi"),
     lambda: ok("la roue change le fond", not pres(fond(), R["a"]), (R["a"], fond())), loin, *T2, *T2, lambda: ok("cliquer ailleurs referme, sans changer la sélection", O("R").select_get() and C.object == O("R"), C.object), annule, *T2, *T2, lambda: ok("un seul Cmd+Z le rend", pres(fond(), R["a"]), (fond(), len(S().objects))), *T2,
     sur("SWAP"), *T2, lambda: ok("double flèche : le fond part au contour", fond() is None and pres(trait(), (.8, .1, .1)), (fond(), trait())), annule, *T2, *T2, lambda: ok("Cmd+Z rend l'échange", pres(fond(), (.8, .1, .1)) and trait() is None, (fond(), trait())),
     sur("PIP"), *T2, lambda: ev(*dans(300, 200)), rien, lambda: clic(*dans(300, 200)), *T2, *T2, lambda: ok("pipette : la couleur exacte du solide", pres(fond(), (.05, .3, .9)), (couleurs.hexa(fond()), couleurs.hexa((.05, .3, .9)))), shot("3_pipette"), annule, *T2, *T2, lambda: ok("un seul Cmd+Z rend la pipette", pres(fond(), (.8, .1, .1)), fond()),
     sur("PIP"), *T2, lambda: ev(*dans(300, 200)), rien, esc, *T2, lambda: ok("pipette : Échap ne change rien", pres(fond(), (.8, .1, .1)), fond()),
     sur(L), *T2, *T2, shot("4_contour"), loin, *T2, *T2, *T2, lambda: ok("cliquer le contour le met devant", C.window_manager.ak_pastille == L), sur("PIP"), *T2, lambda: ev(*dans(300, 200)), rien, lambda: clic(*dans(300, 200)), *T2, *T2, lambda: ok("la pipette va au contour, qui s'allume", pres(trait(), (.05, .3, .9)), trait()), shot("5_contour"),
     sur("NONE"), *T2, lambda: ok("aucune : le contour s'éteint", trait() is None and fond() is not None)]
Q2 = [devant, cree, *T2, lambda: seul(), *T2, lambda: setattr(C.window_manager, "ak_pastille", F), rien, quand(bleu, 2, 40), sur("PIP"), *T2, lambda: ev(*dans(300, 200)), quand(bleu, 2, 40), lambda: clic(*dans(300, 200)), quand(lambda: pres(C.window_manager.ak_new_color, (.05, .3, .9)), 1, 20), lambda: ok("rien de choisi : les prochains calques", pres(C.window_manager.ak_new_color, (.05, .3, .9)) and pres(fond(), (.8, .1, .1)), tuple(C.window_manager.ak_new_color)), shot("6_rien"),
     lambda: docking._now.update(bar="RIGHT") or docking._bar(), *T2, *T2, lambda: seul("R"), *T2, *T2, sur("SWAP"), *T2, lambda: ok("à droite : la double flèche", fond() is None and trait() is not None, (fond(), trait())), shot("7_droite"),
     lambda: docking._now.update(bar="TOP") or docking._bar(), *T2, *T2, *T2, *T2, sur(L), *T2, *T2, shot("8_haut"), lambda: ok("en haut : clic sur le contour", C.window_manager.ak_pastille == L), loin, *T2, *T2, sur(F), *T2, *T2, lambda: ok("en haut : clic sur le fond", C.window_manager.ak_pastille == F), loin, *T2, *T2,
     lambda: docking._now.update(bar="LEFT") or docking._bar(), *T2, lambda: seul("R"), anime, *T2, *T2, lambda: R.__setitem__("n", pastilles._last[0][0].color), lambda: S().frame_set(20), *T2, *T2, lambda: ok("fond animé : le carré suit la tête de lecture", not pres(R["n"], pastilles._last[0][0].color), (R["n"], pastilles._last[0][0].color)), shot("9_anime")]
def verrouille():
    """Mac verrouillé : l'écran de verrouillage couvre tout, Blender croit la souris hors de sa fenêtre et attend un vrai clic de macOS, sans fin"""
    import subprocess
    return sys.platform == "darwin" and "CGSSessionScreenIsLocked" in subprocess.run(["ioreg", "-n", "Root", "-d1"], capture_output=True, text=True, errors="replace").stdout
if verrouille(): ok("écran du Mac déverrouillé : la pipette en a besoin", False, "à rejouer"); print("FIN", flush=True); os._exit(0)
deroule(Q2 if os.environ.get('PARTIE') == '2' else Q)
