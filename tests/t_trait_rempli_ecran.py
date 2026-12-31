"""À la souris : allumer le Fond, dessiner une forme qui se remplit sous son contour, annuler, couper le Fond ou le Contour ; et l'infobulle de la barre flottante, au-dessus d'elle"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from flottante import *
from bl_ext.user_default.nemo_kit import brosses as br, paint, pastilles, peinture as pe, trait_rempli as tr
br.choix.name, br.choix.now, br.FILE = f"essai_brosses_{os.getpid()}.json", None, f"essai_mes_brosses_{os.getpid()}.json"
F_, L_, C, B0 = pe.FILL, pe.LINE, bpy.context, {}; _p = pastilles._pair
def note_(x, y, n, off, u, c): r = c.region; B0.update({F_: (r.x + x + n * .3, r.y + y - n * .3), L_: (r.x + x + off[0] + n * .8, r.y + y - off[1] - n * .8), "NONE": (r.x + x + off[0] / 2 - u, r.y + y - n - off[1] / 2 + u)}); _p(x, y, n, off, u, c)
pastilles._pair = note_; appuie = lambda k: geste(lambda: presse(*B0[k])); vu = lambda k: pe.read(C, k).color
rond = lambda x, y, r=120, fin=6.1: [(x + r * math.cos(t), y + r * math.sin(t)) for t in np.linspace(0, fin, 26)]
sorte = lambda: [s.material_index for s in dr().strokes] if dr() else []
def teinte(nom, x, y, c, tol=.12): p = pixel(nom, *ecr(x, y)); M["px"] = p; return max(abs(a - b) for a, b in zip(p, c)) < tol
def dans(k, cmd=False):
    """Une touche, la souris dans la vue : l'outil change comme à la main, avec son étape d'annulation"""
    def f(): x, y = ecr(960, 1000); (commande if cmd else clic)(x, y, k)
    return f
def bulle():
    t, k = fb.over["tip"], fb.over["open"]; Z = fb._zones[vr().as_pointer()]; haut = max(z[3] for z in Z); return bool(t and k and t[1] >= haut and t[3] <= vr().height)
Q = [debut, *PAUSE, calque, *PAUSE, outil("BRUSH"), *PAUSE, lambda: br.pick("Encre"), lambda: setattr(br.held(), "taille", 16), lambda: (pe.write(C, F_, (.9, .35, .05)), pe.write(C, L_, (.03, .03, .1)), pe.write(C, F_, None), pastilles.redraw()), *PAUSE,
     dit("au départ, le fond est barré", lambda: vu(F_) is None and vu(L_)), shot("barre_fond"), trace(rond(400, 400)), *PAUSE, dit("fond barré : un trait seul", lambda: sorte() == [paint.LINE], sorte),
     lambda: (pe.write(C, F_, (.9, .35, .05)), pastilles.redraw()), loin, *PAUSE, shot("carres"), trace(rond(800, 400)), *PAUSE, dit("fond allumé : une forme remplie et son contour, d'un geste", lambda: sorte() == [paint.LINE, paint.FILL, paint.LINE], sorte), loin, *PAUSE, shot("rempli"),
     annule, *PAUSE, dit("Cmd+Z retire les deux", lambda: sorte() == [paint.LINE], sorte), trace(rond(800, 400)), *PAUSE, lambda: br.pick("Crayon d'animation"), lambda: setattr(br.held(), "taille", 26), trace(rond(1150, 400)), *PAUSE,
     dit("au crayon aussi", lambda: sorte().count(paint.FILL) == 2, sorte), lambda: br.pick(br.PLAIN), trace(rond(1500, 400)), *PAUSE, dit("au pinceau simple aussi", lambda: sorte().count(paint.FILL) == 3, sorte),
     outil("G_BOX"), *PAUSE, g((300, 640), (560, 800)), *PAUSE, dit("un rectangle aussi", lambda: sorte().count(paint.FILL) == 4, sorte), outil("BRUSH"), *PAUSE,
     lambda: pe.write(C, L_, None), lambda: pastilles.redraw(), *PAUSE, note("n", lambda: len(sorte())), trace(rond(800, 740, 90)), *PAUSE, dit("contour barré : la forme sans trait", lambda: sorte()[M["n"]:] == [paint.FILL], sorte), lambda: pe.write(C, L_, (.03, .03, .1)), lambda: pastilles.redraw(), loin, *PAUSE,
     shot("tout"), dit("au rendu de la vue, le fond a sa couleur", lambda: teinte("tout", 800, 400, pixel("tout", *ecr(1150, 400)), .05) and max(M["px"]) - min(M["px"]) > .2, lambda: M.get("px")),
     dit("et le trait passe devant", lambda: teinte("tout", 920, 400, (0, 0, .1), .35), lambda: M.get("px")),
     outil("STROKES"), *PAUSE, note("avant", lambda: [tr.points(dr(), i).mean(0) for i in range(1, len(sorte()))]), g((680, 400), (700, 460)), *PAUSE, *PAUSE, note("pas", lambda: [tr.points(dr(), i + 1).mean(0) - p for i, p in enumerate(M["avant"])]), loin, *PAUSE, shot("deplace"),
     dit("déplacer le contour emmène son remplissage, et rien d'autre", lambda: len(M["pas"]) == len(sorte()) - 1 and min(np.abs(M["pas"][0]).max(), np.abs(M["pas"][1]).max()) > .05 and np.allclose(M["pas"][0], M["pas"][1], atol=1e-3) and np.allclose(M["pas"][2:], 0, atol=1e-4), lambda: M["pas"][:4]),
     note("n", lambda: len(sorte())), dans("DEL"), *PAUSE, dit("Suppr efface le contour et son remplissage, sans menu", lambda: len(sorte()) == M["n"] - 2, lambda: (M["n"], len(sorte()))), annule, *PAUSE, dit("Cmd+Z les remet", lambda: len(sorte()) == M["n"], lambda: (M["n"], len(sorte()))),
     dans("B", True), *PAUSE, trace(rond(1500, 740, 60)), *PAUSE, note("n2", lambda: len(sorte())), annule, *PAUSE, dit("après un déplacement, Cmd+Z retire la forme et garde le pinceau", lambda: M["n2"] == M["n"] + 2 and len(sorte()) == M["n"] and tools.current(C) == "BRUSH", lambda: (M["n"], M["n2"], len(sorte()), tools.current(C), C.mode)),
     trace(rond(1500, 740, 60)), *PAUSE, dit("et la suivante se dessine, remplie", lambda: len(sorte()) == M["n"] + 2, lambda: (M["n"], len(sorte()))), annule, *PAUSE,
     appuie("NONE"), *PAUSE, dit("la pastille barrée éteint le carré de devant", lambda: vu(F_) is None or vu(L_) is None, lambda: (vu(F_), vu(L_))), lambda: (pe.write(C, F_, (.9, .35, .05)), pe.write(C, L_, (.03, .03, .1))), *PAUSE,
     appuie(F_), *PAUSE, shot("choix"), lambda: ev(*ecr(960, 760), "ESC", "PRESS"), lambda: ev(*ecr(960, 760), "ESC", "RELEASE"), *PAUSE,
     survole("brush"), *PAUSE, *PAUSE, shot("bulle"), dit("l'infobulle est au-dessus de la barre et des réglages ouverts", bulle, lambda: (fb.over["tip"], fb.over["open"])), survole("persp"), *PAUSE, dit("une autre pour chaque bouton", bulle, lambda: fb.over["tip"]),
     geste(lambda: tire(*zone("grip"), 0, -3000)), *PAUSE, survole("brush"), *PAUSE, shot("bulle_bas"), dit("barre en bas de la vue : au-dessus des réglages", bulle, lambda: (fb.over["tip"], fb.over["open"])), loin, *PAUSE, dit("elle part avec la souris", lambda: not fb.over["tip"], lambda: fb.over["tip"]),
     lambda: bpy.ops.nemo_kit.flybar_do(do="PLACE"), lambda: br.pick(br.PLAIN)]
deroule(Q)
