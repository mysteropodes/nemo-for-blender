"""La liste des effets en vignettes : survoler, poser d'un clic, l'étoile des favoris, les familles, la recherche, la liste simple"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy
from bl_ext.user_default.nemo_kit import fx_choisis as K, fx_pile, fx_vitrine as X, panes, peek, vitrine_images as I
o = lambda: O("Rectangle"); w = lambda: bpy.context.window_manager; kinds = lambda: [q[1] for q in fx_pile.stack(o())]
def cree():
    K.forget(); K.choix.now = {k: list(v) if isinstance(v, list) else v for k, v in K.choix.start.items()}
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.ed.undo_push(message="départ")
    w().ak_fx_search = ""; w().ak_fx_vue = "FAV"; panes.show(bpy.context, "Propriétés", "R")
def pan(): return next(r for a in W().screen.areas if panes.side_of(a) == "R" for r in a.regions if r.type == "UI")
def ou(genre, k): r = pan(); q = next(z for z in X.shelf.zones[r.as_pointer()] if z[4:] == (genre, k)); return r.x + (q[0] + q[2]) / 2, r.y + (q[1] + q[3]) / 2
def monte():                                            # le volet est plus bas : l'amener sous les yeux
    r = pan(); q = peek.panel(r, "AK_PT_presets"); d = r.height - 40 - q[4]
    if d > 0:
        with bpy.context.temp_override(window=W(), area=next(a for a in W().screen.areas if panes.side_of(a) == "R"), region=r): bpy.ops.view2d.scroll_down(deltay=int(-d)) if False else [bpy.ops.view2d.scroll_down() for _ in range(int(d / 40))]
def clic(genre, k):
    def f(): x, y = ou("TILE", k); a, b = ou(genre, k) if genre == "TILE" else (x, y); return [lambda: ev(a - 3, b), lambda: ev(a, b), rien, rien, shot("survol"), *([lambda: Z.update(p=ou("STAR", k)), lambda: ev(*Z["p"]), rien, lambda: ev(*Z["p"], "LEFTMOUSE", "PRESS"), lambda: ev(*Z["p"], "LEFTMOUSE", "RELEASE")] if genre == "STAR" else [lambda: ev(a, b, "LEFTMOUSE", "PRESS"), lambda: ev(a, b, "LEFTMOUSE", "RELEASE")]), rien, rien]
    return f
Z, N = {}, {"n": 0}
def compte():                                           # combien de fois la liste se redessine toute seule
    f = X.shelf.paint
    def g(r): N["n"] += 1; f(r)
    X.shelf.paint = g
deroule([esc, cree, *[rien] * 8, monte, *[rien] * 4, quand(lambda: I.still["tex"] is not None, 3, 40), shot("favoris"), lambda: ok("les favoris du départ se montrent", {k for *_z, g, k in X.shelf.zones[pan().as_pointer()] if g == "TILE"} <= set(K.all_()["fav"]) and X.shelf.zones[pan().as_pointer()], X.shelf.zones[pan().as_pointer()]),
    geste(clic("TILE", "glow")), lambda: ok("un clic pose l'effet", kinds() == ["glow"], kinds()), lambda: ok("il passe dans les récents", K.all_()["rec"][:1] == ["glow"], K.all_()),
    geste(clic("STAR", "glow")), lambda: ok("l'étoile le retire des favoris, sans le poser", "glow" not in K.all_()["fav"] and kinds() == ["glow"], (K.all_()["fav"], kinds())), lambda: bpy.ops.ed.undo(), rien, rien, lambda: ok("Cmd+Z retire l'effet", kinds() == [], kinds()),
    lambda: setattr(w(), "ak_fx_vue", "K1"), *[rien] * 4, shot("famille"), lambda: setattr(w(), "ak_fx_vue", "ALL"), *[rien] * 4, shot("tous"), lambda: setattr(w(), "ak_fx_search", "flou"), X.redraw, *[rien] * 4, lambda: ok("la recherche ne garde que les flous", "blur" in [q[1] for q in X.shelf.need[pan().as_pointer()]] and "mosaic" not in [q[1] for q in X.shelf.need[pan().as_pointer()]]), shot("cherche"),
    lambda: setattr(w(), "ak_fx_search", ""), lambda: setattr(w(), "ak_fx_vue", "FAV"), lambda: setattr(w(), "ak_fx_aspect", "LISTE"), *[rien] * 4, shot("liste"), lambda: ok("en liste : un effet par ligne", (lambda L: len(L) == len(K.all_()["fav"]) and len({z[0] for z in L}) == 1)([z for z in X.shelf.zones[pan().as_pointer()] if z[4] == "TILE"])),
    lambda: setattr(w(), "ak_fx_aspect", "ANIM"), *[rien] * 4, quand(lambda: I._tex, 3, 40), *[rien] * 6, shot("animees"), lambda: ok("animées : les planches visibles sont lues", len(I._tex) >= 6, list(I._tex)), compte, *[rien] * 12, lambda: ok("les vignettes bougent sans toucher la souris", N["n"] >= 3, N),
    lambda: setattr(w(), "ak_fx_aspect", "VIGN"), lambda: setattr(w(), "ak_fx_vue", "FAV")])
