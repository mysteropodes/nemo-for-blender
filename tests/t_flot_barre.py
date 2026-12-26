"""Barre flottante : place, repli, réglages, poignées, perspective et symétrie à la souris"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from flottante import *
def ecart():
    P = px(-1 % n()); v = np.array(F().v1); a = P[0]; d = (v - a) / np.linalg.norm(v - a); return abs(float((P[-1] - a) @ (-d[1], d[0])))
def roule(v):
    """Tourne la vue. Blender ne le sait qu'à partir de la 5.3 : avant, la suite se vérifie dans une vue droite"""
    r3 = A("VIEW_3D").spaces.active.region_3d
    if hasattr(r3, "view_camera_roll"): r3.view_camera_roll = v
    elif v: print("A PART vue tournée | Blender 5.2 ne tourne pas la vue", flush=True)
Q = [debut, *PAUSE, calque, *PAUSE, outil("BRUSH"), *PAUSE, loin, *PAUSE,
     dit("la barre est là, avec les boutons du pinceau", lambda: [z[4][1] for z in fb._zones[vr().as_pointer()] if z[4][0] == "tile"] == [*fb.SETS["BRUSH"], *fb.ALWAYS]), shot("barre"),
     survole("brush"), *PAUSE, shot("pinceau"), note("t", lambda: fb.get(bpy.context, "size")), lambda: clic(*reglage("add", "size", 1)), *PAUSE,
     dit("+ grossit le pinceau, sans dessiner", lambda: fb.get(bpy.context, "size") == M["t"] + 1 and not lay().frames[0].drawing.strokes, lambda: (M["t"], fb.get(bpy.context, "size"))),
     geste(lambda: tire(*reglage("slide", "alpha"), -80)), *PAUSE, dit("glisser une valeur", lambda: fb.get(bpy.context, "alpha") < 95, lambda: fb.get(bpy.context, "alpha")), lambda: fb.put(bpy.context, "alpha", 100),
     loin, *PAUSE, dit("les réglages se ferment en partant", lambda: not fb.over["open"]),
     bouton("persp"), *PAUSE, dit("perspective allumée d'un clic", lambda: F().persp and F().done), sur("pick", "f.pmode", "1"), *PAUSE, shot("perspective"), loin, *PAUSE,
     g((400, 300), (760, 420)), *PAUSE, note("e", ecart), dit("le trait penche vers la fuite", lambda: n() == 1 and 5 < M["e"], lambda: (n(), M["e"], px(0)[-1])),
     lambda: setattr(F(), "force", 100), g((400, 300), (760, 420)), *PAUSE, dit("force 100 : droit sur la fuite", lambda: n() == 2 and ecart() < .5, lambda: (n(), ecart(), M["e"])),
     dit("force 55 : entre la main et la règle", lambda: M["e"] < 36), shot("traits_fuite"), annule, *PAUSE, dit("Cmd+Z retire le trait", lambda: n() == 1, n),
     note("v", lambda: tuple(F().v1)), g((960, 540), (1200, 400)), *PAUSE, dit("la fuite se déplace, sans dessiner", lambda: n() == 1 and np.allclose(tuple(F().v1), (1200, 400), atol=6), lambda: (n(), tuple(F().v1))), loin, *PAUSE, shot("fuite_bougee"),
     annule, *PAUSE, dit("Cmd+Z ramène la fuite", lambda: np.allclose(tuple(F().v1), M["v"], atol=.5), lambda: tuple(F().v1)),
     lambda: setattr(F(), "lock", True), g((960, 540), (1100, 440)), *PAUSE, dit("verrou : la fuite ne bouge plus, on dessine", lambda: np.allclose(tuple(F().v1), M["v"], atol=.5) and n() == 2, lambda: (n(), tuple(F().v1))),
     bouton("persp"), *PAUSE, dit("éteinte", lambda: not F().persp), annule, *PAUSE, annule, *PAUSE, lambda: setattr(F(), "persp", False),
     note("p", lambda: zone("grip")), geste(lambda: tire(*zone("grip"), -300, -220)), *PAUSE,
     dit("la barre se déplace", lambda: abs(zone("grip")[0] - M["p"][0] + 300) < 4 and abs(zone("grip")[1] - M["p"][1] + 220) < 4, lambda: (M["p"], zone("grip"))), shot("deplacee"),
     geste(lambda: tire(*zone("grip"), -3000, 3000)), *PAUSE, dit("elle reste dans la vue", lambda: 0 <= zone("grip")[0] - vr().x < 200, lambda: zone("grip")),
     sur("fold"), *PAUSE, dit("repliée", lambda: fb.bar["fold"] and not [z for z in fb._zones[vr().as_pointer()] if z[4][0] == "tile"]), shot("repliee"), sur("fold"), *PAUSE,
     lambda: bpy.ops.nemo_kit.flybar_do(do="PLACE"), *PAUSE, outil("BUCKET"), *PAUSE, survole("pot"), *PAUSE, dit("autre outil, autres boutons", lambda: zone("tile", "pot") and reglage("add", "pot.gap", 1)), shot("pot"),
     outil("ERASER"), *PAUSE, bouton("trim"), *PAUSE, dit("couper aux croisements : l'outil de Blender, et la barre reste celle de la gomme", lambda: fb.native(bpy.context) == "builtin.trim" and zone("tile", "trim")), bouton("trim"), *PAUSE, dit("retour à la gomme", lambda: tools.current(bpy.context) == "ERASER"),
     outil("STROKES"), *PAUSE, bouton("lasso"), *PAUSE, dit("lasso", lambda: fb.native(bpy.context) == "builtin.select_lasso"), bouton("lasso"), *PAUSE, dit("lasso rendu", lambda: fb.native(bpy.context) == "builtin.select", lambda: fb.native(bpy.context)),
     outil("BRUSH"), *PAUSE, lambda: roule(math.radians(30)), lambda: (setattr(F(), "persp", True), setattr(F(), "force", 100), setattr(F(), "lock", False)), loin, *PAUSE, g((500, 300), (760, 420)), *PAUSE,
     dit("vue tournée : droit sur la fuite", lambda: ecart() < .5, lambda: (n(), ecart())), survole("persp"), *PAUSE, shot("vue_tournee"), lambda: roule(0),
     lambda: bpy.ops.screen.animation_play(), *PAUSE, *PAUSE, dit("pendant la lecture : rien", lambda: not fb._zones), lambda: bpy.ops.screen.animation_play(), *PAUSE, *PAUSE, dit("elle revient", lambda: fb._zones),
     outil("SELECT"), *PAUSE, loin, *PAUSE, shot("selection"), dit("à cet endroit, la barre visible", lambda: max(abs(a - b) for a, b in zip(pixel("selection", *ecr(960, 25)), pixel("selection", *ecr(960, 900)))) > .012, lambda: (pixel("selection", *ecr(960, 25)), pixel("selection", *ecr(960, 900)), ecr(960, 25), ecr(960, 900), (vr().x, vr().y, vr().width, vr().height), bool(fb._zones), fb.visible(bpy.context))), lambda: bpy.ops.nemo_kit.flybar_do(do="SHOW"), *PAUSE, dit("masquée : plus rien", lambda: not fb._zones and not fb.visible(bpy.context)), note("ou", lambda: ecr(960, 25)), rien, shot("masquee"), rien, shot("masquee"), dit("masquée : le fond de la compo à sa place", lambda: max(abs(a - b) for a, b in zip(pixel("masquee", *M["ou"]), pixel("masquee", *ecr(960, 900)))) < .012, lambda: (pixel("masquee", *M["ou"]), pixel("masquee", *ecr(960, 900)), M["ou"], ecr(960, 25), ecr(960, 900), (vr().x, vr().y, vr().width, vr().height), (W().width, W().height))), lambda: bpy.ops.nemo_kit.flybar_do(do="SHOW")]
if __name__ == "__main__": deroule(Q)
