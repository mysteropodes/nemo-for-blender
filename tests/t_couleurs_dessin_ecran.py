"""Les carrés Fond et Contour en Animation 2D, cliqués pour de vrai dans la barre d'outils ; et un trait qu'on lâche : l'image ne change pas"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from flottante import *
from bl_ext.user_default.nemo_kit import brosses as br, couleurs_dessin as cd, pastilles, peinture as pe
br.choix.name, br.choix.now, br.FILE = f"essai_brosses_{os.getpid()}.json", None, f"essai_mes_brosses_{os.getpid()}.json"      # un essai lancé à côté lit les vraies : il ne doit pas prendre notre brosse
F, L, C, B0, V = pe.FILL, pe.LINE, bpy.context, {}, {}; _p = pastilles._pair
def note_(x, y, n, off, u, c): r = c.region; B0.update({F: (r.x + x + n * .3, r.y + y - n * .3), L: (r.x + x + off[0] + n * .8, r.y + y - off[1] - n * .8), "SWAP": (r.x + x + n + off[0] / 2, r.y + y - off[1] / 2)}); _p(x, y, n, off, u, c)
pastilles._pair = note_; vu = lambda k: tuple(round(v, 3) for v in pe.read(C, k).color); sur = lambda k: geste(lambda: presse(*B0[k]))
def met(f, l): pe.write(C, F, f); pe.write(C, L, l); pastilles.redraw()
def pixels(q):
    im = bpy.data.images.load(q, check_existing=False); w, h = im.size; p = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[..., :3]; bpy.data.images.remove(im); return p
def autres(): a, b = (pixels(f"{OUT}/{n}.png") for n in ("echange", "choix")); V["ouvert"] = float((np.abs(a - b).max(-1) > .1).mean()); return V["ouvert"] > .005
def pareil():
    a, b = (pixels(f"{OUT}/{n}.png") for n in ("trait_tenu", "trait_lache")); x0, y0 = ecr(340, 640); x1, y1 = ecr(1250, 340); k = a.shape[1] / W().width; z = tuple(slice(int(min(p, q) * k), int(max(p, q) * k)) for p, q in ((y0, y1), (x0, x1)))
    V["ecart"] = float((np.abs(a[z] - b[z]).max(-1) > .03).mean()), float(a[z].std()); return V["ecart"][0] < .0005 and V["ecart"][1] > .01
Q = [debut, *PAUSE, calque, *PAUSE, outil("BRUSH"), *PAUSE, lambda: met((.05, .3, .9), (.9, .1, .1)), *PAUSE, shot("carres"), dit("les deux carrés sont dans la barre", lambda: set(B0) == {F, L, "SWAP"}, lambda: B0),
     sur("SWAP"), *PAUSE, dit("la double flèche les échange", lambda: vu(F) == (.9, .1, .1) and vu(L) == (.05, .3, .9), lambda: (vu(F), vu(L))), dit("le dernier changé est devant", lambda: C.window_manager.ak_pastille == L), shot("echange"), sur(L), *PAUSE, shot("choix"), dit("cliquer un carré ouvre le choix des couleurs", autres, lambda: V.get("ouvert")), loin, *PAUSE, loin, *PAUSE,
     lambda: setattr(S().ak_flot, "rempli", False),      # ici, un trait à la fois : remplir en dessinant a son essai (t_trait_rempli_ecran)
     note("n", lambda: n() if dr() else 0), g((400, 200), (900, 240)), *PAUSE, dit("le premier trait après le choix n'est pas perdu", lambda: n() == M["n"] + 1, lambda: (M["n"], n())), sur(F), *PAUSE, shot("choix_fond"), loin, *PAUSE, loin, *PAUSE, note("n", n), g((400, 260), (900, 300)), *PAUSE, dit("après le fond non plus", lambda: n() == M["n"] + 1, lambda: (M["n"], n())), sur(F), *PAUSE, lambda: ev(*ecr(960, 760), "ESC", "PRESS"), lambda: ev(*ecr(960, 760), "ESC", "RELEASE"), *PAUSE, dit("fermer le choix au clavier ne dessine rien", lambda: n() == M["n"] + 1, lambda: (M["n"], n())),
     lambda: br.pick("Crayon d'animation"), lambda: setattr(br.held(), "taille", 24), g((300, 480), (1450, 540), fin=False), *PAUSE, shot("trait_tenu"), geste(lambda: [lambda: ev(*ecr(1450, 540), "LEFTMOUSE", "RELEASE")]), *PAUSE, shot("trait_lache"),
     dit("lâcher la souris ne redessine pas le trait", pareil, lambda: V.get("ecart")), dit("le trait a la couleur du contour", lambda: np.allclose(tuple(dr().strokes[n() - 1].points[3].vertex_color)[:3], (.05, .3, .9), atol=.01)),
     lambda: br.pick("Aplat"), trace([(960 + 200 * math.cos(t), 800 + 90 * math.sin(t)) for t in np.linspace(0, 6, 24)]), *PAUSE, dit("l'aplat a la couleur du fond", lambda: np.allclose(tuple(dr().strokes[n() - 1].fill_color)[:3], (.9, .1, .1), atol=.01)), loin, *PAUSE, shot("fini"), lambda: br.pick(br.PLAIN)]
deroule(Q)
